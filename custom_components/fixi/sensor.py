"""Fixi report sensors backed by the public Fixi website API."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from aiohttp import ClientError, ClientTimeout
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_COUNT, CONF_LATITUDE, CONF_LONGITUDE, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import API_BASE_URL, FixiApiError, decode_json_payload, get_headers
from .const import CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = ClientTimeout(total=15)
DETAIL_CONCURRENCY = 4


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Fixi report sensors from a config entry."""
    config = {
        CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
        **config_entry.data,
        **config_entry.options,
    }
    coordinator = FixiDataUpdateCoordinator(
        hass,
        config[CONF_LATITUDE],
        config[CONF_LONGITUDE],
        config[CONF_RADIUS],
        config[CONF_COUNT],
        config[CONF_UPDATE_INTERVAL],
    )
    entities: dict[str, FixiSensor] = {}

    def add_new_entities() -> None:
        reports = coordinator.data or {}
        for issue_id in entities.keys() - reports.keys():
            entity = entities.pop(issue_id)
            hass.async_create_task(entity.async_remove(force_remove=True))

        new_entities = [
            FixiSensor(coordinator, issue_id)
            for issue_id in reports
            if issue_id not in entities
        ]
        if new_entities:
            entities.update(
                (entity.issue_id, entity) for entity in new_entities
            )
            async_add_entities(new_entities)

    await coordinator.async_config_entry_first_refresh()
    registry = er.async_get(hass)
    live_unique_ids = {
        f"{DOMAIN}_{issue_id}" for issue_id in coordinator.data or {}
    }
    live_unique_ids.add(f"{DOMAIN}_last_updated")
    for registry_entry in er.async_entries_for_config_entry(
        registry, config_entry.entry_id
    ):
        if (
            registry_entry.platform == DOMAIN
            and registry_entry.unique_id not in live_unique_ids
        ):
            registry.async_remove(registry_entry.entity_id)

    async_add_entities([FixiLastUpdatedSensor(coordinator)])
    add_new_entities()
    remove_listener = coordinator.async_add_listener(add_new_entities)
    hass.data.setdefault(DOMAIN, {})[config_entry.entry_id] = (
        coordinator,
        remove_listener,
    )


class FixiDataUpdateCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Fetch nearby reports and their details on a shared update schedule."""

    def __init__(
        self,
        hass: HomeAssistant,
        latitude: float,
        longitude: float,
        radius: float,
        count: int,
        update_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=update_interval),
        )
        self._latitude = latitude
        self._longitude = longitude
        self._radius = radius
        self._count = count
        self._session = async_get_clientsession(hass)
        self._last_updated: datetime | None = None

    @property
    def last_updated(self) -> datetime | None:
        """Return the timestamp of the latest successful data update."""
        return self._last_updated

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Fetch the current nearby reports and their details."""
        try:
            headers = await get_headers(self._session)
            if not headers.get("authorization", "").startswith("Bearer "):
                raise FixiApiError("Fixi did not provide an access token")

            payload = await self._request_json(
                f"{API_BASE_URL}/publicissues/nearby",
                headers,
                params={
                    "latitude": self._latitude,
                    "longitude": self._longitude,
                    "radius": self._radius,
                    "sortOrder": "closestFirst",
                    "page": 1,
                    "count": self._count,
                    "doNotIntercept": "true",
                },
            )
            reports = payload.get("results") if isinstance(payload, dict) else None
            if not isinstance(reports, list):
                raise FixiApiError("Fixi nearby response did not contain a results list")

            semaphore = asyncio.Semaphore(DETAIL_CONCURRENCY)

            async def fetch_report(report: Any) -> tuple[str, dict[str, Any]] | None:
                if not isinstance(report, dict) or report.get("publicID") is None:
                    _LOGGER.warning("Skipping a Fixi report without a public ID")
                    return None

                issue_id = str(report["publicID"])
                async with semaphore:
                    try:
                        detail = await self._request_json(
                            f"{API_BASE_URL}/issues/lite/{issue_id}", headers
                        )
                    except (
                        FixiApiError,
                        ClientError,
                        asyncio.TimeoutError,
                        ValueError,
                    ) as err:
                        _LOGGER.warning(
                            "Could not fetch details for Fixi report %s: %s",
                            issue_id,
                            err,
                        )
                        detail = {}

                return issue_id, {**report, **detail}

            fetched = await asyncio.gather(
                *(fetch_report(report) for report in reports)
            )
            data = {
                issue_id: issue
                for result in fetched
                if result is not None
                for issue_id, issue in (result,)
            }
            self._last_updated = datetime.now(timezone.utc)
            return data
        except (
            FixiApiError,
            ClientError,
            asyncio.TimeoutError,
            ValueError,
        ) as err:
            raise UpdateFailed(f"Unable to update Fixi reports: {err}") from err

    async def _request_json(
        self,
        url: str,
        headers: dict[str, str],
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Request and normalize a Fixi JSON response."""
        async with self._session.get(
            url, headers=headers, params=params, timeout=REQUEST_TIMEOUT
        ) as response:
            if response.status != 200:
                raise FixiApiError(f"Fixi API returned HTTP {response.status}")
            payload = decode_json_payload(await response.json(content_type=None))
        if not isinstance(payload, dict):
            raise FixiApiError("Fixi API response was not a JSON object")
        return payload


class FixiLastUpdatedSensor(
    CoordinatorEntity[FixiDataUpdateCoordinator], SensorEntity
):
    """Expose the coordinator's last successful refresh time."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = False
    _attr_name = "Fixi Last Updated"

    def __init__(self, coordinator: FixiDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_last_updated"

    @property
    def native_value(self) -> datetime | None:
        """Return the last successful refresh time."""
        return self.coordinator.last_updated

    @property
    def available(self) -> bool:
        """Keep the last successful timestamp available during refresh failures."""
        return self.coordinator.last_updated is not None

    @property
    def extra_state_attributes(self) -> dict[str, bool]:
        """Mark this entity for the Fixi dashboard card."""
        return {"fixiLastUpdatedSensor": True}


class FixiSensor(CoordinatorEntity[FixiDataUpdateCoordinator], SensorEntity):
    """A single Fixi report."""

    _attr_has_entity_name = False

    def __init__(
        self, coordinator: FixiDataUpdateCoordinator, issue_id: str
    ) -> None:
        super().__init__(coordinator)
        self.issue_id = issue_id
        self._attr_unique_id = f"{DOMAIN}_{issue_id}"

    @property
    def _issue(self) -> dict[str, Any]:
        return self.coordinator.data.get(self.issue_id, {})

    @property
    def available(self) -> bool:
        return super().available and self.issue_id in self.coordinator.data

    @property
    def name(self) -> str:
        return (
            f"{self.issue_id} - "
            f"{self._issue.get('categoryName') or 'unknown'}"
        )

    @property
    def native_value(self) -> str:
        return str(self._issue.get("status") or "unknown")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        issue = self._issue
        attachments = issue.get("attachments") or []
        if isinstance(attachments, list):
            attachments = [
                attachment.get("uri")
                if isinstance(attachment, dict)
                else attachment
                for attachment in attachments
            ]
            attachments = [uri for uri in attachments if isinstance(uri, str)]
        else:
            attachments = []

        return {
            "publicID": self.issue_id,
            "categoryName": issue.get("categoryName", ""),
            "address": issue.get("address", ""),
            "addressDetails": issue.get("addressDetails", ""),
            "description": issue.get("description", ""),
            "created": issue.get("created", ""),
            "modified": issue.get("modified", ""),
            "closed": issue.get("closed", ""),
            "fetchDateTime": issue.get("fetchDateTime", ""),
            "location": issue.get("location", {}),
            "likeCount": issue.get("likeCount", 0),
            "hasComments": issue.get("hasComments", False),
            "visibility": issue.get("visibility", ""),
            "attachments": attachments,
        }

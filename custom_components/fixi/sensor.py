"""Fixi report sensors backed by the public Fixi website API."""

import asyncio
import logging
from datetime import timedelta
from typing import Any

import requests
import voluptuous as vol
from aiohttp import ClientError, ClientTimeout
from homeassistant.components.sensor import PLATFORM_SCHEMA, SensorEntity
from homeassistant.const import CONF_COUNT, CONF_LATITUDE, CONF_LONGITUDE, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from .api import API_BASE_URL, FixiApiError, decode_json_payload, get_headers

_LOGGER = logging.getLogger(__name__)

DOMAIN = "fixi"
MIN_TIME_BETWEEN_UPDATES = timedelta(minutes=30)
REQUEST_TIMEOUT = ClientTimeout(total=15)
DETAIL_CONCURRENCY = 4

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_LATITUDE): vol.All(
            vol.Coerce(float), vol.Range(min=-90, max=90)
        ),
        vol.Required(CONF_LONGITUDE): vol.All(
            vol.Coerce(float), vol.Range(min=-180, max=180)
        ),
        vol.Optional(CONF_RADIUS, default=1000): vol.All(
            vol.Coerce(float), vol.Range(min=0)
        ),
        vol.Optional(CONF_COUNT, default=50): vol.All(
            cv.positive_int, vol.Range(min=1)
        ),
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: dict[str, Any],
    async_add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    """Set up Fixi report sensors from YAML configuration."""
    coordinator = FixiDataUpdateCoordinator(
        hass,
        config[CONF_LATITUDE],
        config[CONF_LONGITUDE],
        config[CONF_RADIUS],
        config[CONF_COUNT],
    )
    known_ids: set[str] = set()

    def add_new_entities() -> None:
        new_entities = [
            FixiSensor(coordinator, issue_id)
            for issue_id in coordinator.data or {}
            if issue_id not in known_ids
        ]
        if new_entities:
            known_ids.update(entity.issue_id for entity in new_entities)
            async_add_entities(new_entities)

    coordinator.async_add_listener(add_new_entities)
    await coordinator.async_refresh()
    add_new_entities()


class FixiDataUpdateCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Fetch nearby reports and their details on a shared update schedule."""

    def __init__(
        self,
        hass: HomeAssistant,
        latitude: float,
        longitude: float,
        radius: float,
        count: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=MIN_TIME_BETWEEN_UPDATES,
        )
        self._latitude = latitude
        self._longitude = longitude
        self._radius = radius
        self._count = count
        self._session = async_get_clientsession(hass)

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Fetch the current nearby reports and their details."""
        try:
            headers = await self.hass.async_add_executor_job(get_headers)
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
                    except (FixiApiError, ClientError, asyncio.TimeoutError) as err:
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
            return {
                issue_id: issue
                for result in fetched
                if result is not None
                for issue_id, issue in (result,)
            }
        except (
            FixiApiError,
            ClientError,
            asyncio.TimeoutError,
            requests.RequestException,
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

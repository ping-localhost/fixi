"""Tests for Fixi report entity lifecycle."""

import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from custom_components.fixi import async_unload_entry, sensor
from custom_components.fixi.api import FixiApiError
from custom_components.fixi.const import DEFAULT_UPDATE_INTERVAL, DOMAIN


class FakeCoordinator:
    """Minimal coordinator fake for platform setup tests."""

    def __init__(self, data: dict[str, dict[str, object]]) -> None:
        self.data = data
        self.listeners = []

    async def async_config_entry_first_refresh(self) -> None:
        return None

    def async_add_listener(self, callback):
        self.listeners.append(callback)
        return lambda: self.listeners.remove(callback)


class FakeEntity:
    """Record entity removals requested by the integration."""

    def __init__(self, issue_id: str) -> None:
        self.issue_id = issue_id
        self.removal_force_values: list[bool] = []

    async def async_remove(self, *, force_remove: bool = False) -> None:
        self.removal_force_values.append(force_remove)


class FakeRegistry:
    """Track entity-registry removals during setup."""

    def __init__(self) -> None:
        self.removed: list[str] = []

    def async_remove(self, entity_id: str) -> None:
        self.removed.append(entity_id)


class FixiEntityLifecycleTests(unittest.IsolatedAsyncioTestCase):
    """Ensure reports removed upstream are deleted from Home Assistant."""

    def test_coordinator_uses_configured_refresh_interval(self) -> None:
        with (
            patch(
                "custom_components.fixi.sensor.DataUpdateCoordinator.__init__",
                return_value=None,
            ) as coordinator_init,
            patch(
                "custom_components.fixi.sensor.async_get_clientsession",
                return_value=object(),
            ),
        ):
            sensor.FixiDataUpdateCoordinator(
                Mock(), 52.1, 5.1, 1000, 50, 17  # type: ignore[arg-type]
            )

        self.assertEqual(
            coordinator_init.call_args.kwargs["update_interval"],
            timedelta(minutes=17),
        )

    async def test_detail_failure_keeps_nearby_report_and_updates_timestamp(
        self,
    ) -> None:
        coordinator = object.__new__(sensor.FixiDataUpdateCoordinator)
        coordinator._session = object()
        coordinator._latitude = 52.1
        coordinator._longitude = 5.1
        coordinator._radius = 1000
        coordinator._count = 50
        coordinator._last_updated = None

        with (
            patch(
                "custom_components.fixi.sensor.get_headers",
                new=AsyncMock(return_value={"authorization": "Bearer token"}),
            ),
            patch.object(
                coordinator,
                "_request_json",
                new=AsyncMock(
                    side_effect=[
                        {
                            "results": [
                                {"publicID": "report-1", "status": "reported"}
                            ]
                        },
                        FixiApiError("detail unavailable"),
                    ]
                ),
            ),
        ):
            data = await coordinator._async_update_data()

        self.assertEqual(
            data,
            {"report-1": {"publicID": "report-1", "status": "reported"}},
        )
        self.assertIsNotNone(coordinator.last_updated)

    def test_last_updated_sensor_retains_last_successful_time(self) -> None:
        listeners = []

        def add_listener(callback):
            listeners.append(callback)
            return lambda: listeners.remove(callback)

        coordinator = SimpleNamespace(
            last_updated=datetime(2026, 12, 1, tzinfo=timezone.utc),
            async_add_listener=add_listener,
        )
        entity = sensor.FixiLastUpdatedSensor(coordinator)  # type: ignore[arg-type]

        self.assertTrue(entity.available)
        self.assertEqual(entity.native_value, coordinator.last_updated)
        self.assertTrue(entity.extra_state_attributes["fixiLastUpdatedSensor"])

    async def test_removed_reports_are_cleaned_up_and_can_return(self) -> None:
        coordinator = FakeCoordinator({"report-1": {}})
        hass = SimpleNamespace(tasks=[], data={})

        def create_task(coroutine):
            task = asyncio.create_task(coroutine)
            hass.tasks.append(task)
            return task

        hass.async_create_task = create_task
        entry = SimpleNamespace(
            entry_id="config-entry",
            data={
                "latitude": 52.1,
                "longitude": 5.1,
                "radius": 1000,
                "count": 50,
            },
            options={},
        )
        registry = FakeRegistry()
        registry_entries = [
            SimpleNamespace(
                platform="fixi",
                unique_id="fixi_report-1",
                entity_id="sensor.report_1",
            ),
            SimpleNamespace(
                platform="fixi",
                unique_id="fixi_old-report",
                entity_id="sensor.old_report",
            ),
            SimpleNamespace(
                platform="another_integration",
                unique_id="old-report",
                entity_id="sensor.other_old_report",
            ),
        ]
        added_entities: list[list[FakeEntity]] = []
        coordinator_factory = Mock(return_value=coordinator)

        def create_last_updated_entity(fake_coordinator):
            self.assertIs(fake_coordinator, coordinator)
            return FakeEntity("last-updated")

        def create_report_entity(fake_coordinator, issue_id):
            self.assertIs(fake_coordinator, coordinator)
            return FakeEntity(issue_id)

        with (
            patch(
                "custom_components.fixi.sensor.er.async_get",
                return_value=registry,
            ),
            patch(
                "custom_components.fixi.sensor.er.async_entries_for_config_entry",
                return_value=registry_entries,
            ),
            patch(
                "custom_components.fixi.sensor.FixiDataUpdateCoordinator",
                coordinator_factory,
            ),
            patch(
                "custom_components.fixi.sensor.FixiLastUpdatedSensor",
                side_effect=create_last_updated_entity,
            ),
            patch(
                "custom_components.fixi.sensor.FixiSensor",
                side_effect=create_report_entity,
            ),
        ):
            await sensor.async_setup_entry(
                hass,  # type: ignore[arg-type]
                entry,  # type: ignore[arg-type]
                lambda entities: added_entities.append(entities),
            )

        coordinator_factory.assert_called_once_with(
            hass, 52.1, 5.1, 1000, 50, DEFAULT_UPDATE_INTERVAL
        )
        self.assertEqual(registry.removed, ["sensor.old_report"])
        first_report = added_entities[1][0]
        update_listener = coordinator.listeners[0]
        coordinator.data = {"report-2": {}}
        update_listener()
        await asyncio.gather(*hass.tasks)

        self.assertEqual(first_report.removal_force_values, [True])
        self.assertEqual(
            [item.issue_id for item in added_entities[2]], ["report-2"]
        )

        coordinator.data = {"report-1": {}, "report-2": {}}
        update_listener()
        self.assertEqual(
            [item.issue_id for item in added_entities[3]], ["report-1"]
        )

    async def test_unload_stops_coordinator_and_removes_listener(self) -> None:
        coordinator = SimpleNamespace(async_shutdown=AsyncMock())
        remove_listener = Mock()
        entry = SimpleNamespace(entry_id="config-entry")
        hass = SimpleNamespace(
            config_entries=SimpleNamespace(
                async_unload_platforms=AsyncMock(return_value=True)
            ),
            data={DOMAIN: {entry.entry_id: (coordinator, remove_listener)}},
        )

        self.assertTrue(await async_unload_entry(hass, entry))  # type: ignore[arg-type]

        remove_listener.assert_called_once_with()
        coordinator.async_shutdown.assert_awaited_once_with()
        self.assertNotIn(entry.entry_id, hass.data[DOMAIN])


if __name__ == "__main__":
    unittest.main()

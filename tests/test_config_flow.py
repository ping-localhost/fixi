"""Tests for Fixi configuration validation."""

import unittest

import voluptuous as vol

from custom_components.fixi.config_flow import _config_schema
from custom_components.fixi.const import (
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
)


class FixiConfigSchemaTests(unittest.TestCase):
    """Verify config values are converted and constrained."""

    def test_valid_config_coerces_coordinates_and_radius(self) -> None:
        config = _config_schema()(
            {
                "latitude": "52.1",
                "longitude": "5.1",
                "radius": "1000",
                "count": 50,
                CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
            }
        )

        self.assertEqual(config["latitude"], 52.1)
        self.assertEqual(config["longitude"], 5.1)
        self.assertEqual(config["radius"], 1000)
        self.assertEqual(config[CONF_UPDATE_INTERVAL], 30)

    def test_update_interval_accepts_both_limits(self) -> None:
        schema = _config_schema()
        config = {
            "latitude": 52.1,
            "longitude": 5.1,
            "radius": 1000,
            "count": 50,
            CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
        }

        for interval in (MIN_UPDATE_INTERVAL, MAX_UPDATE_INTERVAL):
            with self.subTest(interval=interval):
                self.assertEqual(
                    schema({**config, CONF_UPDATE_INTERVAL: interval})[
                        CONF_UPDATE_INTERVAL
                    ],
                    interval,
                )

    def test_invalid_config_values_are_rejected(self) -> None:
        schema = _config_schema()
        valid = {
            "latitude": 52.1,
            "longitude": 5.1,
            "radius": 1000,
            "count": 50,
            CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
        }
        for key, value in (
            ("latitude", 91),
            ("longitude", -181),
            ("radius", -1),
            ("count", 0),
            (CONF_UPDATE_INTERVAL, 4),
            (CONF_UPDATE_INTERVAL, 1441),
        ):
            with self.subTest(key=key, value=value):
                with self.assertRaises(vol.Invalid):
                    schema({**valid, key: value})


if __name__ == "__main__":
    unittest.main()

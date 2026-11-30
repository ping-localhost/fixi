"""Set up the Fixi integration."""

from pathlib import Path
from typing import Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

CARD_URL = "/fixi/fixi-reports-card.js"
PLATFORMS = [Platform.SENSOR]


async def async_setup(hass: HomeAssistant, _config: dict[str, Any]) -> bool:
    """Serve the Fixi dashboard card."""
    card_path = str(Path(__file__).parent / "www" / "fixi-reports-card.js")
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, card_path, cache_headers=False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Fixi from a config entry."""
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Fixi config entry platforms."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

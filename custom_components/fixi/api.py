"""Authentication helpers for the Fixi web API."""

import json
from typing import Any
from urllib.parse import urlencode

from aiohttp import ClientSession, ClientTimeout

API_BASE_URL = "https://www.fixi.nl/api"
APP_SETTINGS_URL = f"{API_BASE_URL}/utility/appSettings"
REQUEST_TIMEOUT = ClientTimeout(total=15)
WEB_HEADERS = {
    "accept": "application/json, text/plain, */*",
    "accept-language": "nl,en-US;q=0.9,en;q=0.8,de;q=0.7,und;q=0.6,fr;q=0.5",
    "referrer": "https://www.fixi.nl/",
}


class FixiApiError(Exception):
    """Raised when Fixi returns an unexpected response."""


def decode_json_payload(payload: Any) -> Any:
    """Decode JSON objects that Fixi sometimes wraps as JSON strings."""
    while isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            break
    return payload


async def get_app_settings(session: ClientSession) -> dict[str, Any]:
    """Fetch the current web-client settings needed for authentication."""
    async with session.get(APP_SETTINGS_URL, timeout=REQUEST_TIMEOUT) as response:
        if response.status != 200:
            raise FixiApiError(
                f"Fixi app settings returned HTTP {response.status}"
            )
        settings = decode_json_payload(await response.json(content_type=None))

    if not isinstance(settings, dict):
        raise FixiApiError("Fixi app settings response was not a JSON object")
    if not all(
        isinstance(settings.get(key), str) and settings[key]
        for key in ("apiKey", "apiSecret")
    ):
        raise FixiApiError("Fixi app settings did not contain API credentials")
    return settings


async def get_forgery_token(session: ClientSession) -> str:
    """Retrieve the anti-forgery token."""
    async with session.get(
        f"{API_BASE_URL}/utility/antiForgeryToken",
        headers={**WEB_HEADERS, "cache-control": "no-cache"},
        timeout=REQUEST_TIMEOUT,
    ) as response:
        if response.status != 200:
            raise FixiApiError(
                f"Fixi anti-forgery token returned HTTP {response.status}"
            )
        token = decode_json_payload(await response.json(content_type=None))

    if not isinstance(token, str) or not token:
        raise FixiApiError("Fixi anti-forgery response did not contain a token")
    return token


async def get_access_token(
    session: ClientSession, settings: dict[str, Any], forgery_token: str
) -> str:
    """Retrieve the access token for authentication."""
    headers = {
        **WEB_HEADERS,
        "antiforgerytoken": forgery_token,
        "content-type": "application/json;charset=UTF-8",
    }
    payload = {
        "SerializedObject": urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": settings["apiKey"],
                "client_secret": settings["apiSecret"],
            }
        )
    }

    async with session.post(
        f"{API_BASE_URL}/auth/getGrantTokens",
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT,
    ) as response:
        if response.status != 200:
            raise FixiApiError(
                f"Fixi grant request returned HTTP {response.status}"
            )
        data = decode_json_payload(await response.json(content_type=None))

    if (
        not isinstance(data, dict)
        or not isinstance(data.get("access_token"), str)
        or not data["access_token"]
    ):
        raise FixiApiError("Fixi grant response did not contain an access token")
    return data["access_token"]


async def get_headers(session: ClientSession) -> dict[str, str]:
    """Generate headers with authorization and anti-forgery token."""
    settings = await get_app_settings(session)
    forgery_token = await get_forgery_token(session)
    access_token = await get_access_token(session, settings, forgery_token)
    return {
        **WEB_HEADERS,
        "antiforgerytoken": forgery_token,
        "authorization": f"Bearer {access_token}",
        "content-type": "application/json;charset=UTF-8",
    }

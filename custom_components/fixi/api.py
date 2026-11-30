"""Authentication helpers for the Fixi web API."""

import json
from typing import Any
from urllib.parse import urlencode

import requests

API_BASE_URL = "https://www.fixi.nl/api"
APP_SETTINGS_URL = f"{API_BASE_URL}/utility/appSettings"
SYNC_REQUEST_TIMEOUT = 15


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


def get_app_settings() -> dict[str, Any]:
    """Fetch the current web-client settings needed for authentication."""
    response = requests.get(APP_SETTINGS_URL, timeout=SYNC_REQUEST_TIMEOUT)
    if response.status_code != 200:
        raise FixiApiError(
            f"Fixi app settings returned HTTP {response.status_code}"
        )

    settings = response.json()
    if not isinstance(settings, dict):
        raise FixiApiError("Fixi app settings response was not a JSON object")
    if not all(
        isinstance(settings.get(key), str) and settings[key]
        for key in ("apiKey", "apiSecret")
    ):
        raise FixiApiError("Fixi app settings did not contain API credentials")
    return settings


def get_forgery_token() -> str:
    """Retrieve the anti-forgery token."""
    response = requests.get(
        f"{API_BASE_URL}/utility/antiForgeryToken",
        headers={
            "accept": "application/json, text/plain, */*",
            "accept-language": "nl,en-US;q=0.9,en;q=0.8,de;q=0.7,und;q=0.6,fr;q=0.5",
            "cache-control": "no-cache",
            "referrer": "https://www.fixi.nl/",
        },
        timeout=SYNC_REQUEST_TIMEOUT,
    )
    if response.status_code != 200:
        raise FixiApiError(
            f"Fixi anti-forgery token returned HTTP {response.status_code}"
        )

    token = decode_json_payload(response.json())
    if not isinstance(token, str) or not token:
        raise FixiApiError("Fixi anti-forgery response did not contain a token")
    return token


def get_access_token(settings: dict[str, Any], forgery_token: str) -> str:
    """Retrieve the access token for authentication."""
    url = f"{API_BASE_URL}/auth/getGrantTokens"
    headers = {
        "accept": "application/json, text/plain, */*",
        "accept-language": "nl,en-US;q=0.9,en;q=0.8,de;q=0.7,und;q=0.6,fr;q=0.5",
        "antiforgerytoken": forgery_token,
        "content-type": "application/json;charset=UTF-8",
        "referrer": "https://www.fixi.nl/",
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

    response = requests.post(
        url=url,
        headers=headers,
        json=payload,
        timeout=SYNC_REQUEST_TIMEOUT,
    )
    if response.status_code != 200:
        raise FixiApiError(
            f"Fixi grant request returned HTTP {response.status_code}"
        )

    data = decode_json_payload(response.json())
    if not isinstance(data, dict) or not isinstance(data.get("access_token"), str):
        raise FixiApiError("Fixi grant response did not contain an access token")
    return data["access_token"]


def get_headers() -> dict[str, str]:
    """Generate headers with authorization and anti-forgery token."""
    settings = get_app_settings()
    forgery_token = get_forgery_token()
    access_token = get_access_token(settings, forgery_token)
    return {
        "accept": "application/json, text/plain, */*",
        "accept-language": "nl,en-US;q=0.9,en;q=0.8,de;q=0.7,und;q=0.6,fr;q=0.5",
        "antiforgerytoken": forgery_token,
        "authorization": f"Bearer {access_token}",
        "content-type": "application/json;charset=UTF-8",
        "referrer": "https://www.fixi.nl/",
    }

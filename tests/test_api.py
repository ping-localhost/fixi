"""Tests for the Fixi API helpers."""

import unittest
from typing import Any

from custom_components.fixi.api import FixiApiError, get_headers


class FakeResponse:
    """Minimal async response fake for authentication tests."""

    def __init__(self, payload: Any, status: int = 200) -> None:
        self.payload = payload
        self.status = status

    async def __aenter__(self) -> "FakeResponse":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def json(self, *, content_type: str | None = None) -> Any:
        if content_type is not None:
            raise AssertionError("Unexpected content-type argument")
        return self.payload


class FakeSession:
    """Return queued responses and retain request arguments."""

    def __init__(self, *responses: FakeResponse) -> None:
        self.responses = iter(responses)
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(("GET", url, kwargs))
        return next(self.responses)

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(("POST", url, kwargs))
        return next(self.responses)


class FixiApiTests(unittest.IsolatedAsyncioTestCase):
    """Verify authentication response validation and header construction."""

    async def test_get_headers_decodes_wrapped_payloads(self) -> None:
        session = FakeSession(
            FakeResponse('{"apiKey":"client","apiSecret":"secret"}'),
            FakeResponse('"csrf-token"'),
            FakeResponse('{"access_token":"access-token"}'),
        )

        headers = await get_headers(session)  # type: ignore[arg-type]

        self.assertEqual(headers["authorization"], "Bearer access-token")
        self.assertEqual(headers["antiforgerytoken"], "csrf-token")
        self.assertIn("client_secret=secret", session.calls[2][2]["json"]["SerializedObject"])

    async def test_get_headers_rejects_missing_api_credentials(self) -> None:
        session = FakeSession(FakeResponse({"apiKey": "client"}))

        with self.assertRaisesRegex(FixiApiError, "API credentials"):
            await get_headers(session)  # type: ignore[arg-type]

    async def test_get_headers_rejects_failed_http_response(self) -> None:
        session = FakeSession(FakeResponse({}, status=503))

        with self.assertRaisesRegex(FixiApiError, "HTTP 503"):
            await get_headers(session)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()

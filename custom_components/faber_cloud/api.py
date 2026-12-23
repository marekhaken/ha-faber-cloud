"""Client for the Faber Cloud API (Azure AD B2C login + Astarte IoT platform).

Has no Home Assistant imports, so tools/faber_test.py can use it on its own.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
from contextlib import suppress
import hashlib
import json
import re
import secrets
import time
from typing import Any
from urllib.parse import quote, unquote, urlencode

import aiohttp
from yarl import URL

REALM = "faber"
CLIENT_ID = "12af9176-4d94-4919-950b-c26a8cd655db"
POLICY = "B2C_1A_signup_signin_localonly_Faber"
REDIRECT_URI = "com.faberspa.mobile.smarthood://oauth/redirect"
LOGIN_HOST = "frankeid.b2clogin.com"
PAGE_SETTINGS = "var SETTINGS = "
OAUTH_BASE = f"https://{LOGIN_HOST}/frankeid.onmicrosoft.com/oauth2/v2.0"
ASSOCIATOR_BASE = "https://auth.cloud.faberspa.com/astarte-associator"
APPENGINE_BASE = "https://api-astarte.cloud.faberspa.com/appengine/v1"

IF_CONTROL = "com.faberspa.connectedhood.Control"
IF_STATUS = "com.faberspa.connectedhood.HoodStatus"
IF_FEATURES = "com.faberspa.connectedhood.Features"
IF_MOTOR = "com.faberspa.connectedhood.MotorProperties"
IF_DETAILS = "com.faberspa.DeviceDetails"

TIMEOUT = aiohttp.ClientTimeout(total=20)


class FaberError(Exception):
    """The cloud could not be reached or returned an error."""


class FaberInteractiveLoginError(FaberError):
    """Faber wants another step, such as a code, that only a browser can do."""


class FaberAuthError(FaberError):
    """The login is no longer valid; the user has to sign in again."""


def create_pkce() -> tuple[str, str]:
    """Return (verifier, challenge)."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def build_login_url(challenge: str, state: str) -> str:
    """Return the address of the Faber sign-in page."""
    return f"{OAUTH_BASE}/authorize?" + urlencode(
        {
            "p": POLICY,
            "client_id": CLIENT_ID,
            "response_type": "code",
            "redirect_uri": REDIRECT_URI,
            "scope": "openid offline_access",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "login",
        },
        quote_via=quote,
    )


def extract_code(text: str, state: str) -> str:
    """Find the authorization code in a pasted redirect address.

    Accepts a whole browser console line, not only the bare address.
    """
    code = re.search(r"[?&#]code=([^&\s'\"]+)", text)
    if not code:
        raise ValueError("no code")
    found_state = re.search(r"[?&#]state=([^&\s'\"]+)", text)
    if not found_state or unquote(found_state[1]) != state:
        raise ValueError("state mismatch")
    return unquote(code[1])


async def password_login(
    session: aiohttp.ClientSession, email: str, password: str
) -> tuple[str, str]:
    """Sign in on Faber's page with e-mail and password.

    Returns (authorization code, PKCE verifier). The session must be a separate
    one with its own cookie jar (create it with create_login_cookies()).
    """
    verifier, challenge = create_pkce()
    state = secrets.token_urlsafe(16)
    try:
        async with session.get(
            URL(build_login_url(challenge, state), encoded=True), timeout=TIMEOUT
        ) as response:
            page = await response.text()
        start = page.index(PAGE_SETTINGS) + len(PAGE_SETTINGS)
        settings = json.JSONDecoder().raw_decode(page, start)[0]
        csrf, transaction = settings["csrf"], settings["transId"]
        base = f"https://{LOGIN_HOST}{settings['hosts']['tenant']}"

        async with session.post(
            f"{base}/SelfAsserted",
            params={"tx": transaction, "p": POLICY},
            headers={"X-CSRF-TOKEN": csrf, "X-Requested-With": "XMLHttpRequest"},
            data={
                "request_type": "RESPONSE",
                "signInName": email,
                "password": password.strip(),  # the page trims it too
            },
            timeout=TIMEOUT,
        ) as response:
            answer = json.loads(await response.text())
        if str(answer.get("status")) != "200":
            raise FaberAuthError(answer.get("errorCode") or "login rejected")

        async with session.get(
            f"{base}/api/CombinedSigninAndSignup/confirmed",
            params={
                "rememberMe": "false",
                "csrf_token": csrf,
                "tx": transaction,
                "p": POLICY,
            },
            allow_redirects=False,
            timeout=TIMEOUT,
        ) as response:
            location = response.headers.get("Location", "")
    except (aiohttp.ClientError, TimeoutError) as err:
        raise FaberError(f"Connection failed: {err}") from err
    except (ValueError, KeyError, TypeError, AttributeError) as err:
        raise FaberInteractiveLoginError("The sign-in page has changed") from err
    if not location.startswith(REDIRECT_URI):
        raise FaberInteractiveLoginError("Another sign-in step is needed")
    try:
        return extract_code(location, state), verifier
    except ValueError as err:
        raise FaberInteractiveLoginError("The sign-in was not completed") from err


def create_login_cookies() -> aiohttp.CookieJar:
    """Return a cookie jar that sends Azure's cookies back unchanged."""
    return aiohttp.CookieJar(quote_cookie=False)


def decode_claims(token: str) -> dict[str, Any]:
    """Read JWT claims. The token comes straight from the issuer over TLS."""
    try:
        payload = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError) as err:
        raise FaberError("Unreadable token") from err


def seconds_left(claims: dict[str, Any]) -> int | None:
    """Return how long a token is still valid."""
    expires = claims.get("exp")
    return round(expires - time.time()) if isinstance(expires, (int, float)) else None


def unwrap(node: Any) -> Any:
    """Reduce Astarte samples ({value, timestamp} or lists of them) to values."""
    if isinstance(node, list):
        return unwrap(node[-1]) if node else None
    if isinstance(node, dict):
        if "value" in node and "timestamp" in node:
            return node["value"]
        return {key: unwrap(value) for key, value in node.items()}
    return node


class FaberClient:
    """Talks to the Faber cloud on behalf of one user."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        refresh_token: str | None = None,
        on_refresh_token: Callable[[str], None] | None = None,
    ) -> None:
        self._session = session
        self.refresh_token = refresh_token
        self._on_refresh_token = on_refresh_token
        self._id_token: str | None = None
        self._id_expires = 0.0
        self._astarte_token: str | None = None
        self._device_ids: list[str] = []
        self._lock = asyncio.Lock()
        self.user_id: str | None = None
        # Reported validity in seconds, None when the server does not say.
        self.token_lifetimes: dict[str, int | None] = {}

    async def _send(self, method: str, url: str, **kwargs: Any) -> tuple[int, Any]:
        try:
            async with self._session.request(
                method, url, timeout=TIMEOUT, **kwargs
            ) as response:
                text = await response.text()
                status = response.status
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FaberError(f"Connection failed: {err}") from err
        try:
            return status, json.loads(text) if text else None
        except ValueError:
            return status, None

    async def _token_request(self, data: dict[str, str]) -> None:
        status, body = await self._send(
            "POST",
            f"{OAUTH_BASE}/token?p={POLICY}",
            data={"client_id": CLIENT_ID, **data},
        )
        body = body if isinstance(body, dict) else {}
        if status in (400, 401):
            raise FaberAuthError(body.get("error", "login rejected"))
        if status != 200 or "id_token" not in body:
            raise FaberError(f"Token request failed (HTTP {status})")
        claims = decode_claims(body["id_token"])
        self._id_token = body["id_token"]
        self._id_expires = float(claims.get("exp", 0))
        self.user_id = claims["sub"]
        self.token_lifetimes["login"] = seconds_left(claims)
        lifetime = body.get("refresh_token_expires_in")
        self.token_lifetimes["refresh"] = int(lifetime) if lifetime else None
        new_refresh = body.get("refresh_token")
        if new_refresh and new_refresh != self.refresh_token:
            self.refresh_token = new_refresh
            if self._on_refresh_token:
                self._on_refresh_token(new_refresh)

    async def login_with_code(self, code: str, verifier: str) -> None:
        """Finish the browser sign-in."""
        await self._token_request(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verifier,
            }
        )

    async def _refresh_login(self) -> None:
        if not self.refresh_token:
            raise FaberAuthError("Not signed in")
        await self._token_request(
            {
                "grant_type": "refresh_token",
                "refresh_token": self.refresh_token,
                "redirect_uri": REDIRECT_URI,
            }
        )

    async def _associate(self) -> None:
        """Fetch the user's hoods and the token that controls them."""
        for attempt in range(2):
            if attempt or not self._id_token or self._id_expires < time.time() + 60:
                await self._refresh_login()
            status, body = await self._send(
                "GET",
                f"{ASSOCIATOR_BASE}/tokens/{REALM}/users/"
                f"{quote(self.user_id or '', safe='')}/devices",
                headers={"SSO-Token": self._id_token or ""},
            )
            if status not in (401, 403):
                break
        if status in (401, 403):
            raise FaberAuthError("The cloud rejected the login")
        if status != 200:
            raise FaberError(f"Device list failed (HTTP {status})")
        hoods = ((body or {}).get("data") or {}).get("hoods") or {}
        self._astarte_token = hoods.get("token") or None
        self.token_lifetimes["control"] = None
        if self._astarte_token:
            with suppress(FaberError):
                claims = decode_claims(self._astarte_token)
                self.token_lifetimes["control"] = seconds_left(claims)
        self._device_ids = [item["id"] for item in hoods.get("devices") or []]

    async def renew_login(self) -> None:
        """Replace all tokens now, so that the refresh token does not expire."""
        async with self._lock:
            self._id_token = None
            await self._associate()

    async def get_device_ids(self) -> list[str]:
        """Return the IDs of all hoods paired with the account."""
        async with self._lock:
            await self._associate()
        return self._device_ids

    async def _astarte(self, method: str, path: str, payload: Any = None) -> Any:
        for attempt in range(2):
            token = self._astarte_token
            if attempt or not token:
                async with self._lock:
                    # Another request may have renewed the token meanwhile.
                    if self._astarte_token == token or not self._astarte_token:
                        await self._associate()
                token = self._astarte_token
            if not token:
                raise FaberError("The account has no hood")
            kwargs: dict[str, Any] = {"headers": {"Authorization": f"Bearer {token}"}}
            if payload is not None:
                kwargs["json"] = {"data": payload}
            status, body = await self._send(
                method, f"{APPENGINE_BASE}/{REALM}/devices/{path}", **kwargs
            )
            if status in (401, 403):
                continue
            if status == 404 and method == "GET":
                return {}
            if status >= 300:
                raise FaberError(f"{method} {path} failed (HTTP {status})")
            return (body or {}).get("data")
        raise FaberError("The cloud denied access to the hood")

    async def get_device(self, device_id: str) -> dict[str, Any]:
        """Return general device info, including whether it is online."""
        return await self._astarte("GET", device_id) or {}

    async def get_interface(self, device_id: str, interface: str) -> dict[str, Any]:
        """Return the current values of one interface."""
        data = await self._astarte("GET", f"{device_id}/interfaces/{interface}")
        result = unwrap(data)
        return result if isinstance(result, dict) else {}

    async def set_control(self, device_id: str, path: str, value: Any) -> None:
        """Send one command to the hood."""
        await self._astarte(
            "POST", f"{device_id}/interfaces/{IF_CONTROL}{path}", value
        )

    async def set_fan_speed(self, device_id: str, speed: int) -> None:
        """Set the motor speed; 0 stops it."""
        await self.set_control(device_id, "/fan/speed", speed)

    async def set_mode(self, device_id: str, mode: str) -> None:
        """Set the operating mode."""
        await self.set_control(device_id, "/operatingStatus", mode)

    async def set_light(self, device_id: str, channel: str, level: int) -> None:
        """Set the light level (a step number, not a percentage)."""
        await self.set_control(
            device_id, f"/lights/channels/{channel}/intensity", level
        )

    async def reset_filter(self, device_id: str, filter_type: str) -> None:
        """Restart the filter replacement countdown."""
        await self.set_control(
            device_id, f"/filters/{filter_type}/resetCountdown", True
        )

"""Sign-in to Faber Cloud."""

from __future__ import annotations

from collections.abc import Mapping
import secrets
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import (
    async_create_clientsession,
    async_get_clientsession,
)
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    FaberAuthError,
    FaberClient,
    FaberError,
    FaberInteractiveLoginError,
    build_login_url,
    create_login_cookies,
    create_pkce,
    extract_code,
    password_login,
)
from .const import CONF_REFRESH_TOKEN, DOMAIN

CONF_REDIRECT = "redirect_url"

PASSWORD_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)


class FaberConfigFlow(ConfigFlow, domain=DOMAIN):
    """Only the login token is stored, never the password."""

    VERSION = 1

    def __init__(self) -> None:
        self._new_link()

    def _new_link(self) -> None:
        self._verifier, challenge = create_pkce()
        self._state = secrets.token_urlsafe(16)
        self._login_url = build_login_url(challenge, self._state)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose how to sign in."""
        return self.async_show_menu(
            step_id="user", menu_options=["password", "browser"]
        )

    async def async_step_password(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Sign in with e-mail and password."""
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_create_clientsession(
                self.hass, cookie_jar=create_login_cookies()
            )
            try:
                code, verifier = await password_login(
                    session, user_input[CONF_EMAIL].strip(), user_input[CONF_PASSWORD]
                )
                return await self._finish(code, verifier)
            except FaberAuthError:
                errors["base"] = "invalid_auth"
            except FaberInteractiveLoginError:
                errors["base"] = "browser_needed"
            except FaberError:
                errors["base"] = "cannot_connect"
            finally:
                session.detach()
        return self.async_show_form(
            step_id="password",
            data_schema=self.add_suggested_values_to_schema(
                PASSWORD_SCHEMA, {CONF_EMAIL: (user_input or {}).get(CONF_EMAIL)}
            ),
            errors=errors,
        )

    async def async_step_browser(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Sign in on Faber's page and paste the resulting address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                code = extract_code(user_input[CONF_REDIRECT], self._state)
                return await self._finish(code, self._verifier)
            except ValueError:
                errors["base"] = "invalid_url"
            except FaberAuthError:
                errors["base"] = "link_expired"
                self._new_link()
            except FaberError:
                errors["base"] = "cannot_connect"
                self._new_link()
        return self.async_show_form(
            step_id="browser",
            data_schema=vol.Schema({vol.Required(CONF_REDIRECT): str}),
            description_placeholders={"login_url": self._login_url},
            errors=errors,
        )

    async def _finish(self, code: str, verifier: str) -> ConfigFlowResult:
        client = FaberClient(async_get_clientsession(self.hass))
        await client.login_with_code(code, verifier)
        if not await client.get_device_ids():
            return self.async_abort(reason="no_devices")
        data = {CONF_REFRESH_TOKEN: client.refresh_token}
        await self.async_set_unique_id(client.user_id)
        if self.source == SOURCE_REAUTH:
            self._abort_if_unique_id_mismatch(reason="wrong_account")
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data_updates=data
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="Faber Cloud", data=data)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Sign in again after the login expired."""
        return await self.async_step_user()

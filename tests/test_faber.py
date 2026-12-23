"""End-to-end tests against a simulated Faber cloud."""

import base64
import json
import re
import time
from urllib.parse import parse_qs, urlparse

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.faber_cloud import api
from custom_components.faber_cloud.diagnostics import async_get_config_entry_diagnostics
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

DOMAIN = "faber_cloud"
DEVICE = "hood-id-1"


def sample(value):
    return {"value": value, "timestamp": "2026-12-23T12:00:00Z"}


def jwt(**claims):
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return f"h.{body}.s"


class Cloud:
    """Follows the request shapes found in the Android app."""

    def __init__(self):
        self.refresh, self.astarte = "r1", "a1"
        self.issued = 1
        self.posts, self.token_requests = [], []
        self.connected, self.fail_commands, self.reject_login = True, False, False
        self.login_down = False
        self.devices = [{"id": DEVICE, "timestamp": 1}]
        self.extra_step = False
        self.speed, self.mode = 0, "normal"
        self.levels = {"1": 0, "2": 0}
        self.max_levels, self.tunable = {"1": 2, "2": 0}, False

    async def handle(self, method, url, data):
        path = url.path
        if path.endswith("/oauth2/v2.0/authorize"):
            self.login_state = url.query["state"]
            settings = {
                "csrf": "c+/=",
                "transId": "StateProperties=t",
                "hosts": {"tenant": f"/frankeid.onmicrosoft.com/{api.POLICY}"},
            }
            text = f"<script>var SETTINGS = {json.dumps(settings)};</script>"
            return AiohttpClientMockResponse(method, url, text=text)
        if path.endswith("/SelfAsserted"):
            assert self.headers["X-CSRF-TOKEN"] == "c+/="
            assert url.query["tx"] == "StateProperties=t"
            good = data["signInName"] == "me@example.com" and data["password"] == "ok"
            body = {"status": "200" if good else "400"}
            return AiohttpClientMockResponse(method, url, text=json.dumps(body))
        if path.endswith("/api/CombinedSigninAndSignup/confirmed"):
            assert url.query["csrf_token"] == "c+/="
            if self.extra_step:
                return AiohttpClientMockResponse(method, url, text="enter code")
            target = f"{api.REDIRECT_URI}?state={self.login_state}&code=pw-code"
            return AiohttpClientMockResponse(
                method, url, status=302, headers={"Location": target}
            )
        reply = lambda status, body=None: AiohttpClientMockResponse(  # noqa: E731
            method, url, status=status, json=body
        )
        if path.endswith("/oauth2/v2.0/token"):
            self.token_requests.append(data)
            if self.login_down:
                return reply(503)
            if self.reject_login:
                return reply(400, {"error": "invalid_grant"})
            if data["grant_type"] == "refresh_token":
                assert data["refresh_token"] == self.refresh
            self.issued += 1
            self.refresh = f"r{self.issued}"
            token = jwt(sub="user-1", exp=time.time() + 3600)
            return reply(
                200,
                {
                    "id_token": token,
                    "refresh_token": self.refresh,
                    "refresh_token_expires_in": 1209600,
                },
            )
        if "/astarte-associator/" in path:
            assert path.endswith("/tokens/faber/users/user-1/devices")
            return reply(
                200, {"data": {"hoods": {"token": self.astarte, "devices": self.devices}}}
            )
        if self.headers.get("Authorization") != f"Bearer {self.astarte}":
            return reply(401)
        tail = path.split(f"/v1/faber/devices/{DEVICE}")[1]
        if method.upper() == "POST":
            if self.fail_commands:
                return reply(500)
            command = tail.split("connectedhood.Control")[1]
            self.posts.append((command, data["data"]))
            if command == "/fan/speed":
                self.speed = data["data"]
            elif command == "/operatingStatus":
                self.mode = data["data"]
            elif command.startswith("/lights/channels/"):
                self.levels[command.split("/")[3]] = data["data"]
            return reply(200, {"data": data["data"]})
        if tail == "":
            return reply(
                200, {"data": {"connected": self.connected, "aliases": {"name": "Kuchyň"}}}
            )
        interface = tail.rsplit(".", 1)[1]
        bodies = {
            "HoodStatus": {
                "fan": {"speed": sample(self.speed)},
                "operatingStatus": sample(self.mode),
                "lights": {
                    "channels": {
                        channel: {"intensity": sample(level)}
                        for channel, level in self.levels.items()
                    }
                },
                "filters": {"fg": {"hoursUntilReplacement": sample(80)}},
            },
            "Features": {
                "auxiliary": {"autoAQSSupport": False},
                "lights": {
                    "channels": {
                        channel: {"dimmerable": maximum > 0, "maxIntensity": maximum}
                        for channel, maximum in self.max_levels.items()
                    },
                    "tunableWhite": {"enabled": self.tunable},
                },
            },
            "MotorProperties": {
                "maxFanSpeed": 4,
                "intensive": {"1": {"speed": 4, "duration": 300}},
                "mode24h": {"duration": 600},
            },
        }
        if interface not in bodies:
            return reply(404)
        return reply(200, {"data": bodies[interface]})


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    pass


@pytest.fixture
def cloud(aioclient_mock):
    fake = Cloud()

    async def side_effect(method, url, data):
        fake.headers = aioclient_mock.mock_calls[-1][3] or {}
        return await fake.handle(method, url, data)

    for verb in ("get", "post"):
        getattr(aioclient_mock, verb)(
            re.compile(r"https://.*(faberspa\.com|b2clogin\.com)/.*"),
            side_effect=side_effect,
        )
    return fake


@pytest.fixture
async def entry(hass, cloud):
    config = MockConfigEntry(
        domain=DOMAIN, data={"refresh_token": "r1"}, unique_id="user-1"
    )
    config.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config.entry_id)
    await hass.async_block_till_done()
    return config


async def call(hass, domain, service, entity, **data):
    await hass.services.async_call(
        domain, service, {"entity_id": entity, **data}, blocking=True
    )


async def refresh(hass, entry):
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def only(hass, domain):
    states = hass.states.async_all(domain)
    assert len(states) == 1, states
    return states[0]


async def test_entities_and_token_rotation(hass, entry, cloud):
    fan = only(hass, "fan")
    assert fan.state == "off"
    assert fan.attributes["preset_modes"] == ["intensive1", "24h"]
    assert fan.name == "Kuchyň"
    assert only(hass, "light").state == "off"
    assert only(hass, "sensor").state == "80"
    assert only(hass, "binary_sensor").state == "on"
    assert entry.data["refresh_token"] == cloud.refresh != "r1"


async def test_fan(hass, entry, cloud):
    fan = only(hass, "fan").entity_id
    await call(hass, "fan", "turn_on", fan)
    await call(hass, "fan", "set_percentage", fan, percentage=100)
    assert cloud.posts == [("/fan/speed", 1), ("/fan/speed", 3)]
    assert hass.states.get(fan).attributes["percentage"] == 100
    await refresh(hass, entry)
    assert hass.states.get(fan).attributes["percentage"] == 100

    cloud.posts.clear()
    await call(hass, "fan", "set_preset_mode", fan, preset_mode="intensive1")
    cloud.speed = 4
    await refresh(hass, entry)
    assert hass.states.get(fan).attributes["preset_mode"] == "intensive1"
    await call(hass, "fan", "turn_off", fan)
    assert cloud.posts == [
        ("/operatingStatus", "intensive1"),
        ("/operatingStatus", "normal"),
        ("/fan/speed", 0),
    ]
    await refresh(hass, entry)
    assert hass.states.get(fan).state == "off"


CHANNEL1, CHANNEL2 = (f"/lights/channels/{n}/intensity" for n in (1, 2))


async def setup(hass):
    config = MockConfigEntry(
        domain=DOMAIN, data={"refresh_token": "r1"}, unique_id="user-1"
    )
    config.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "light", DOMAIN, f"{DEVICE}_light_2", config_entry=config
    )
    assert await hass.config_entries.async_setup(config.entry_id)
    await hass.async_block_till_done()
    return config


async def test_light_with_few_levels(hass, entry, cloud):
    light, level = only(hass, "light"), only(hass, "select")
    assert light.attributes["supported_color_modes"] == ["onoff"]
    assert level.attributes["options"] == ["off", "medium", "high"]
    await call(hass, "select", "select_option", level.entity_id, option="medium")
    assert only(hass, "light").state == "on"
    await call(hass, "light", "turn_off", light.entity_id)
    assert only(hass, "select").state == "off"
    await call(hass, "light", "turn_on", light.entity_id)
    await refresh(hass, entry)
    assert only(hass, "select").state == "medium"
    assert cloud.posts == [(CHANNEL1, 1), (CHANNEL1, 0), (CHANNEL1, 1)]


async def test_light_with_slider(hass, cloud):
    cloud.max_levels["1"] = 5
    await setup(hass)
    light = only(hass, "light").entity_id
    assert not hass.states.async_all("select")
    await call(hass, "light", "turn_on", light, brightness_pct=45)
    assert only(hass, "light").attributes["brightness"] == 102
    assert cloud.posts == [(CHANNEL1, 2)]


@pytest.mark.parametrize(
    ("maximum", "options"),
    [
        (1, ["cold", "warm"]),
        (4, ["very_cold", "cold", "neutral", "warm", "very_warm"]),
        (6, ["1", "2", "3", "4", "5", "6", "7"]),
    ],
)
async def test_tint_is_not_a_second_light(hass, cloud, maximum, options):
    cloud.tunable, cloud.max_levels["2"] = True, maximum
    config = await setup(hass)
    light = only(hass, "light").entity_id
    assert not er.async_get(hass).async_get_entity_id(
        "light", DOMAIN, f"{DEVICE}_light_2"
    )
    tint = er.async_get(hass).async_get_entity_id(
        "select", DOMAIN, f"{DEVICE}_light_tint"
    )
    assert hass.states.get(tint).state == "unavailable"
    await call(hass, "light", "turn_on", light)
    assert hass.states.get(tint).state == options[0]
    assert hass.states.get(tint).attributes["options"] == options
    await call(hass, "select", "select_option", tint, option=options[-1])
    await refresh(hass, config)
    assert hass.states.get(tint).state == options[-1]
    assert cloud.posts == [(CHANNEL1, 2), (CHANNEL2, maximum)]


async def test_two_real_lights_stay_separate(hass, cloud):
    cloud.max_levels["2"] = 2
    await setup(hass)
    assert len(hass.states.async_all("light")) == 2
    assert len(hass.states.async_all("select")) == 2


async def test_filter_reset(hass, entry, cloud):
    await call(hass, "button", "press", only(hass, "button").entity_id)
    assert cloud.posts == [("/filters/fg/resetCountdown", True)]


async def test_expired_hood_token_is_renewed(hass, entry, cloud):
    cloud.astarte = "a2"
    await call(hass, "light", "turn_on", only(hass, "light").entity_id)
    assert cloud.levels["1"] == 2


async def test_failed_command_is_reported(hass, entry, cloud):
    cloud.fail_commands = True
    light = only(hass, "light").entity_id
    with pytest.raises(HomeAssistantError):
        await call(hass, "light", "turn_on", light)
    assert hass.states.get(light).state == "off"


async def test_offline(hass, entry, cloud):
    cloud.connected = False
    await refresh(hass, entry)
    assert only(hass, "fan").state == "unavailable"
    assert only(hass, "binary_sensor").state == "off"


async def test_rejected_login_starts_reauth(hass, cloud):
    cloud.reject_login = True
    config = MockConfigEntry(
        domain=DOMAIN, data={"refresh_token": "r1"}, unique_id="user-1"
    )
    config.add_to_hass(hass)
    await hass.config_entries.async_setup(config.entry_id)
    await hass.async_block_till_done()
    assert config.state is ConfigEntryState.SETUP_ERROR
    flow = hass.config_entries.flow.async_progress()[0]
    assert flow["context"]["source"] == "reauth"
    cloud.reject_login = False
    result = await finish_login(hass, flow["flow_id"])
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert config.state is ConfigEntryState.LOADED


async def test_login_is_renewed_twice_a_day(hass, entry, cloud, monkeypatch):
    start = time.monotonic()
    now = lambda hours: monkeypatch.setattr(  # noqa: E731
        "custom_components.faber_cloud.coordinator.time.monotonic",
        lambda: start + hours * 3600,
    )
    now(11.9)
    await refresh(hass, entry)
    assert len(cloud.token_requests) == 1
    now(12.1)
    await refresh(hass, entry)
    await refresh(hass, entry)
    assert len(cloud.token_requests) == 2
    assert entry.data["refresh_token"] == cloud.refresh == "r3"

    # An outage is retried after 10 minutes and the hood keeps working.
    cloud.login_down = True
    now(24.2)
    await refresh(hass, entry)
    await refresh(hass, entry)
    assert len(cloud.token_requests) == 3
    assert only(hass, "fan").state == "off"
    cloud.login_down = False
    now(24.4)
    await refresh(hass, entry)
    assert entry.data["refresh_token"] == cloud.refresh == "r4"
    assert not hass.config_entries.flow.async_progress()

    # A rejected login asks for a new one while the hood still works.
    cloud.reject_login = True
    now(36.5)
    await refresh(hass, entry)
    flow = hass.config_entries.flow.async_progress()[0]
    assert flow["context"]["source"] == "reauth"
    assert only(hass, "fan").state == "off"


async def finish_login(hass, flow_id):
    await hass.config_entries.flow.async_configure(
        flow_id, {"next_step_id": "browser"}
    )
    form = next(
        f
        for f in hass.config_entries.flow.async_progress(include_uninitialized=True)
        if f["flow_id"] == flow_id
    )
    assert form["step_id"] == "browser"
    shown = await hass.config_entries.flow.async_configure(
        flow_id, {"redirect_url": "nonsense"}
    )
    assert shown["errors"] == {"base": "invalid_url"}
    login = shown["description_placeholders"]["login_url"]
    state = parse_qs(urlparse(login).query)["state"][0]
    line = f"Failed to launch '{api.REDIRECT_URI}?state={state}&code=abc%2B1' because"
    return await hass.config_entries.flow.async_configure(
        flow_id, {"redirect_url": line}
    )


async def test_config_flow(hass, cloud):
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await finish_login(hass, form["flow_id"])
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert result["data"] == {"refresh_token": "r2"}
    assert cloud.token_requests[0]["code"] == "abc+1"
    assert cloud.token_requests[0]["code_verifier"]


async def test_config_flow_without_hood(hass, cloud):
    cloud.devices = []
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await finish_login(hass, form["flow_id"])
    assert result["reason"] == "no_devices"


async def test_password_login(hass, cloud, caplog):
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    configure = hass.config_entries.flow.async_configure
    await configure(form["flow_id"], {"next_step_id": "password"})
    wrong = {"email": "me@example.com", "password": "secret-typo"}
    result = await configure(form["flow_id"], wrong)
    assert result["errors"] == {"base": "invalid_auth"}
    cloud.extra_step = True
    right = {"email": " me@example.com ", "password": "ok"}
    result = await configure(form["flow_id"], right)
    assert result["errors"] == {"base": "browser_needed"}
    cloud.extra_step = False
    result = await configure(form["flow_id"], right)
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert list(result["data"]) == ["refresh_token"]
    assert cloud.token_requests[0]["code"] == "pw-code"
    assert "secret-typo" not in caplog.text


async def test_diagnostics_hold_no_secrets(hass, entry, cloud):
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    lifetimes = json.loads(text)["token_lifetimes_seconds"]
    assert lifetimes["refresh"] == 1209600 and 3500 < lifetimes["login"] <= 3600
    assert DEVICE not in text and "user-1" not in text and cloud.refresh not in text

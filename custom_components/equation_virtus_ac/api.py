"""Small Enki cloud API client for Equation Virtus AC."""

from __future__ import annotations

import asyncio
import json
import time
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DEVICE_TYPE_AC,
    ENKI_BFF_API_KEY,
    ENKI_HOME_API_KEY,
    ENKI_NODE_API_KEY,
    ENKI_OIDC_URL,
    ENKI_REFERENTIEL_API_KEY,
    ENKI_EQUATION_AIRCO_URL,
    ENKI_EQUATION_AIRCO_API_KEY,
    ENKI_URL,
    LOGGER,
    MODEL_VIRTUS,
)

API_KEY_CANDIDATES: tuple[tuple[str, str], ...] = (
    ("equation_airco", ENKI_EQUATION_AIRCO_API_KEY),
    ("bff", ENKI_BFF_API_KEY),
    ("node", ENKI_NODE_API_KEY),
    ("referential", ENKI_REFERENTIEL_API_KEY),
    ("home", ENKI_HOME_API_KEY),
)


class EnkiApiError(Exception):
    """Base Enki API error."""


class EnkiAuthError(EnkiApiError):
    """Authentication error."""


@dataclass
class EnkiDevice:
    """Discovered Enki device."""

    home_id: str
    device_id: str
    node_id: str
    name: str
    data: dict[str, Any] = field(default_factory=dict)
    ac_state: dict[str, Any] = field(default_factory=dict)

    @property
    def unique_id(self) -> str:
        """Return a stable unique id."""
        return self.node_id


def device_display_name(data: dict[str, Any]) -> str:
    """Return a user-facing device name from Enki metadata."""
    model_number = data.get("modelNumber")
    if isinstance(model_number, str) and model_number:
        return model_number

    for key in ("commercialName", "modelName", "label", "deviceName"):
        value = data.get(key)
        if isinstance(value, str) and value:
            return value

    manufacturer = data.get("manufacturerId")
    if isinstance(manufacturer, str) and isinstance(model_number, str):
        return f"{manufacturer} {model_number}"

    return "Air conditioner"


def _redact(data: Any) -> Any:
    """Redact secrets before logging."""
    if isinstance(data, dict):
        return {
            key: "***"
            if key in {"access_token", "refresh_token", "password"}
            else _redact(value)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [_redact(item) for item in data]
    return data


def _merge(target: dict[str, Any], source: dict[str, Any]) -> None:
    """Merge source dict into target without overwriting id identity too eagerly."""
    for key, value in source.items():
        if key != "id":
            target[key] = value


def _find_first(data: Any, names: set[str]) -> Any:
    """Find the first value for one of the given keys in nested JSON."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key in names:
                return value
        for value in data.values():
            found = _find_first(value, names)
            if found is not None:
                return found
    elif isinstance(data, list):
        for value in data:
            found = _find_first(value, names)
            if found is not None:
                return found
    return None


class EnkiApi:
    """Minimal Enki API client."""

    def __init__(
        self,
        hass: HomeAssistant,
        username: str,
        password: str,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Initialize the API client."""
        self._hass = hass
        self._username = username
        self._password = password
        self._session = session or async_get_clientsession(hass)
        self._access_token: str | None = None
        self._token_type = "Bearer"
        self._expires_at = 0.0
        self._state_endpoint_by_node: dict[str, tuple[str, str]] = {}
        self._power_endpoint_by_node: dict[str, tuple[str, str]] = {}
        self._ac_endpoint_by_node: dict[str, tuple[str, str]] = {}
        self._failed_get_endpoints: set[tuple[str, str]] = set()

    async def connect(self) -> None:
        """Authenticate using the Enki password grant."""
        async with self._session.post(
            ENKI_OIDC_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "password",
                "client_id": "enki-front",
                "username": self._username,
                "password": self._password,
            },
        ) as resp:
            if resp.status != 200:
                LOGGER.warning("Enki auth failed with HTTP %s", resp.status)
                raise EnkiAuthError
            data = await resp.json()

        LOGGER.debug("Enki auth response: %s", _redact(data))
        self._access_token = data["access_token"]
        self._token_type = data.get("token_type", "Bearer")
        self._expires_at = time.time() + int(data.get("expires_in", 3600)) - 60

    async def _ensure_token(self) -> None:
        """Ensure there is a valid access token."""
        if not self._access_token or time.time() >= self._expires_at:
            await self.connect()

    def _headers(self, api_key: str, home_id: str | None = None) -> dict[str, str]:
        """Return common Enki headers."""
        headers = {
            "Authorization": f"{self._token_type} {self._access_token}",
            "X-Gateway-APIKey": api_key,
            "Accept": "application/json",
        }
        if home_id:
            headers["homeId"] = home_id
        return headers

    async def _get(
        self, path: str, api_key: str, home_id: str | None = None
    ) -> tuple[int, Any]:
        """GET an Enki path."""
        await self._ensure_token()
        async with self._session.get(
            f"{ENKI_URL}{path}",
            headers=self._headers(api_key, home_id),
        ) as resp:
            return resp.status, await self._read_response(resp)

    async def _get_url(
        self, url: str, api_key: str, home_id: str | None = None
    ) -> tuple[int, Any]:
        """GET a full Enki URL."""
        await self._ensure_token()
        async with self._session.get(
            url,
            headers=self._headers(api_key, home_id),
        ) as resp:
            return resp.status, await self._read_response(resp)

    async def _post(
        self,
        path: str,
        api_key: str,
        payload: Any,
        home_id: str | None = None,
    ) -> tuple[int, Any]:
        """POST an Enki path."""
        await self._ensure_token()
        async with self._session.post(
            f"{ENKI_URL}{path}",
            headers={
                **self._headers(api_key, home_id),
                "Content-Type": "application/json",
            },
            json=payload,
        ) as resp:
            return resp.status, await self._read_response(resp)

    async def _post_url(
        self,
        url: str,
        api_key: str,
        payload: Any,
        home_id: str | None = None,
    ) -> tuple[int, Any]:
        """POST a full Enki URL."""
        await self._ensure_token()
        async with self._session.post(
            url,
            headers={
                **self._headers(api_key, home_id),
                "Content-Type": "application/json",
            },
            json=payload,
        ) as resp:
            return resp.status, await self._read_response(resp)

    async def _read_response(self, resp: aiohttp.ClientResponse) -> Any:
        """Read JSON if available, otherwise text."""
        text = await resp.text()
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text[:500]

    async def get_homes(self) -> list[str]:
        """Return configured Enki home ids."""
        status, data = await self._get("/api-enki-home-prod/v1/homes", ENKI_HOME_API_KEY)
        if status != 200:
            LOGGER.warning("get_homes failed: HTTP %s %s", status, data)
            raise EnkiApiError
        LOGGER.debug("get_homes: %s", data)
        return [item["id"] for item in data.get("items", [])]

    async def get_node(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Return node details."""
        status, data = await self._get(
            f"/api-enki-node-agg-prod/v1/nodes/{node_id}",
            ENKI_NODE_API_KEY,
            home_id,
        )
        if status != 200:
            LOGGER.debug("get_node %s failed: HTTP %s %s", node_id, status, data)
            return {}
        return data

    async def get_device_reference(self, device_id: str) -> dict[str, Any]:
        """Return referential device details."""
        status, data = await self._get(
            f"/api-enki-referentiel-agg-prod/v1/devices/{device_id}?version=2.15.0",
            ENKI_REFERENTIEL_API_KEY,
        )
        if status != 200:
            LOGGER.debug("get_device_reference %s failed: HTTP %s %s", device_id, status, data)
            return {}
        return data

    async def get_air_conditioners(self) -> list[EnkiDevice]:
        """Discover Equation Virtus AC devices from the Enki dashboard."""
        devices: list[EnkiDevice] = []
        for home_id in await self.get_homes():
            status, data = await self._get(
                f"/api-enki-mobile-bff-prod/v1/dashboard/homes/{home_id}?hasGroups=true",
                ENKI_BFF_API_KEY,
            )
            if status != 200:
                LOGGER.warning("dashboard failed for home %s: HTTP %s %s", home_id, status, data)
                continue

            for section in data.get("sections", []):
                for item in section.get("items", []):
                    metadata = item.get("metadata") or {}
                    if metadata.get("deviceType") != DEVICE_TYPE_AC:
                        continue

                    raw = {
                        "homeId": home_id,
                        "deviceId": metadata.get("deviceId"),
                        "nodeId": metadata.get("nodeId"),
                        "deviceType": metadata.get("deviceType"),
                        "mainChangeCapabilityId": metadata.get("mainChangeCapabilityId"),
                        "mainCheckCapabilityId": metadata.get("mainCheckCapabilityId"),
                        "deviceName": (item.get("title") or {}).get("label"),
                        "state": item.get("state"),
                        "isEnabled": item.get("isEnabled"),
                        "description": item.get("description"),
                    }
                    _merge(raw, await self.get_node(home_id, raw["nodeId"]))
                    _merge(raw, await self.get_device_reference(raw["deviceId"]))

                    if raw.get("modelNumber") != MODEL_VIRTUS:
                        LOGGER.debug(
                            "Discovered non-Virtus AC candidate: %s", _redact(raw)
                        )

                    ac_state = await self.get_airconditioner_state(home_id, raw["nodeId"])
                    if ac_state:
                        raw["airconditionerState"] = ac_state

                    devices.append(
                        EnkiDevice(
                            home_id=home_id,
                            device_id=raw["deviceId"],
                            node_id=raw["nodeId"],
                            name=device_display_name(raw),
                            data=raw,
                            ac_state=ac_state,
                        )
                    )

        LOGGER.debug("Discovered %s Equation AC device(s)", len(devices))
        return devices

    async def get_airconditioner_state(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Try known/candidate AC state endpoints."""
        cached_endpoint = self._state_endpoint_by_node.get(node_id)
        probes = (
            [cached_endpoint]
            if cached_endpoint
            else [
                (path, api_key)
                for path in self._state_paths(node_id)
                for _, api_key in API_KEY_CANDIDATES
            ]
        )

        for path, api_key in probes:
            if (path, api_key) in self._failed_get_endpoints:
                continue
            if path.startswith("http"):
                status, data = await self._get_url(path, api_key, home_id)
            else:
                status, data = await self._get(path, api_key, home_id)
            LOGGER.debug(
                "AC state probe %s key=%s -> HTTP %s %s",
                path,
                self._key_label(api_key),
                status,
                _redact(data),
            )
            if status == 200 and isinstance(data, dict):
                self._state_endpoint_by_node[node_id] = (path, api_key)
                return data
            if status in {400, 401, 403, 404, 405}:
                self._failed_get_endpoints.add((path, api_key))
            await asyncio.sleep(0)
        return {}

    async def set_power(self, device: EnkiDevice, on: bool) -> None:
        """Set AC electrical power."""
        value = "ON" if on else "OFF"
        state = self._build_state_payload(device)
        state["power"] = value
        payloads = [
            state,
            {"lastReportedValue": state},
            {"value": value},
            {"lastReportedValue": value},
            {"power": value},
            {"capabilityId": "switch_electrical_power", "value": value},
            {"capabilityId": "change_airconditioner_state", "value": state},
            {"command": {"id": "switch_electrical_power", "value": value}},
        ]
        await self._send_command(
            device,
            self._power_endpoint_by_node.get(device.node_id),
            self._power_paths(device.node_id),
            payloads,
            "power",
        )

    async def set_temperature(self, device: EnkiDevice, temperature: float) -> None:
        """Set target temperature using candidate AC command endpoints."""
        value = int(temperature)
        state = self._build_state_payload(device)
        state["targetTemperature"] = value
        payloads = [
            state,
            {"lastReportedValue": state},
            {"targetTemperature": value},
            {"value": value},
            {"capabilityId": "change_airconditioner_state", "value": value},
            {"capabilityId": "change_airconditioner_state", "value": state},
        ]
        await self._send_ac_command(device, payloads, "temperature")

    async def set_operating_mode(self, device: EnkiDevice, operating_mode: str) -> None:
        """Set AC operating mode."""
        state = self._build_state_payload(device)
        state["operatingMode"] = operating_mode
        await self._send_state_payload(device, state, "operating_mode")

    async def set_fan_speed(self, device: EnkiDevice, fan_speed: str) -> None:
        """Set AC fan speed."""
        state = self._build_state_payload(device)
        state["fanSpeed"] = fan_speed
        await self._send_state_payload(device, state, "fan_speed")

    async def set_swing_orientation(
        self, device: EnkiDevice, axis: str, swing_mode: str
    ) -> None:
        """Set one AC swing orientation axis."""
        state = self._build_state_payload(device)
        orientation = state.get("swingOrientation")
        if not isinstance(orientation, dict):
            orientation = {"horizontal": None, "vertical": None}
        orientation[axis] = swing_mode
        state["swingOrientation"] = orientation
        await self._send_state_payload(device, state, f"{axis}_swing")

    async def set_horizontal_swing(self, device: EnkiDevice, swing_mode: str) -> None:
        """Set AC horizontal swing orientation."""
        await self.set_swing_orientation(device, "horizontal", swing_mode)

    async def set_vertical_swing(self, device: EnkiDevice, swing_mode: str) -> None:
        """Set AC vertical swing orientation."""
        await self.set_swing_orientation(device, "vertical", swing_mode)

    async def set_boolean_mode(self, device: EnkiDevice, field_name: str, on: bool) -> None:
        """Set one boolean AC mode flag."""
        state = self._build_state_payload(device)
        state[field_name] = on
        await self._send_state_payload(device, state, field_name)

    async def _send_state_payload(
        self, device: EnkiDevice, state: dict[str, Any], label: str
    ) -> None:
        """Send a full AC state update with fallback wrappers."""
        payloads = [
            state,
            {"lastReportedValue": state},
            {"capabilityId": "change_airconditioner_state", "value": state},
        ]
        await self._send_ac_command(device, payloads, label)

    async def _send_ac_command(
        self, device: EnkiDevice, payloads: list[Any], label: str
    ) -> None:
        """Send an AC-state command."""
        endpoint = await self._send_command(
            device,
            self._ac_endpoint_by_node.get(device.node_id),
            self._ac_paths(device.node_id),
            payloads,
            label,
        )
        self._ac_endpoint_by_node[device.node_id] = endpoint

    async def _send_command(
        self,
        device: EnkiDevice,
        cached_endpoint: tuple[str, str] | None,
        paths: list[str],
        payloads: list[Any],
        label: str,
    ) -> tuple[str, str]:
        """Try candidate command endpoints and payloads."""
        probes = (
            [cached_endpoint]
            if cached_endpoint
            else [
                (path, api_key)
                for path in paths
                for _, api_key in API_KEY_CANDIDATES
            ]
        )
        for path, api_key in [probe for probe in probes if probe]:
            path = path.format(home_id=device.home_id, node_id=device.node_id)
            for payload in payloads:
                if path.startswith("http"):
                    status, data = await self._post_url(
                        path,
                        api_key,
                        payload,
                        device.home_id,
                    )
                else:
                    status, data = await self._post(
                        path,
                        api_key,
                        payload,
                        device.home_id,
                    )
                LOGGER.debug(
                    "AC %s command probe %s key=%s payload=%s -> HTTP %s %s",
                    label,
                    path,
                    self._key_label(api_key),
                    _redact(payload),
                    status,
                    _redact(data),
                )
                if status in {200, 202, 204}:
                    LOGGER.info(
                        "Equation Virtus AC %s command accepted by %s key=%s",
                        label,
                        path,
                        self._key_label(api_key),
                    )
                    if label == "power":
                        self._power_endpoint_by_node[device.node_id] = (path, api_key)
                    return (path, api_key)
                await asyncio.sleep(0)
        raise EnkiApiError(f"No Enki endpoint accepted {label} command")

    def _key_label(self, api_key: str) -> str:
        """Return a non-secret label for an API key."""
        for label, candidate in API_KEY_CANDIDATES:
            if candidate == api_key:
                return label
        return "unknown"

    def _build_state_payload(self, device: EnkiDevice) -> dict[str, Any]:
        """Build a plausible state payload from current data."""
        source = deepcopy(device.ac_state or {})
        last_reported = source.get("lastReportedValue")
        if isinstance(last_reported, dict):
            return last_reported
        if source:
            return source
        return {
            "power": "ON",
            "operatingMode": "COOL",
            "targetTemperature": 24,
            "fanSpeed": "LOW",
            "selfCleanMode": False,
            "healthMode": False,
            "quietMode": False,
            "sleepMode": False,
            "frostProtectionMode": False,
            "defrostMode": False,
            "swingOrientation": {"horizontal": None, "vertical": None},
        }

    def _state_paths(self, node_id: str) -> list[str]:
        """Return candidate paths for AC state."""
        return [
            f"{ENKI_EQUATION_AIRCO_URL}/equation-airco/{node_id}/check-airconditioner-state",
            f"/api-enki-airconditioner-prod/v1/airconditioner/{node_id}/check-airconditioner-state",
            f"/api-enki-airconditioner-prod/v1/airconditioners/{node_id}/check-airconditioner-state",
            f"/api-enki-air-conditioner-prod/v1/air-conditioner/{node_id}/check-airconditioner-state",
            f"/api-enki-air-conditioning-prod/v1/airconditioner/{node_id}/check-airconditioner-state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/check-airconditioner-state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/check-air-conditioner-state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/capabilities/check_airconditioner_state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/capabilities/check-airconditioner-state",
        ]

    def _power_paths(self, node_id: str) -> list[str]:
        """Return candidate paths for power commands."""
        return [
            f"{ENKI_EQUATION_AIRCO_URL}/equation-airco/{node_id}/change-airconditioner-state",
            f"/api-enki-airconditioner-prod/v1/airconditioner/{node_id}/switch-electrical-power",
            f"/api-enki-airconditioner-prod/v1/airconditioners/{node_id}/switch-electrical-power",
            f"/api-enki-air-conditioner-prod/v1/air-conditioner/{node_id}/switch-electrical-power",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/switch-electrical-power",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/capabilities/switch_electrical_power",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/capabilities/switch-electrical-power",
            "/api-enki-mobile-bff-prod/v1/homes/{home_id}/nodes/{node_id}/capabilities/switch_electrical_power",
            "/api-enki-mobile-bff-prod/v1/homes/{home_id}/nodes/{node_id}/capabilities/switch-electrical-power",
            "/api-enki-mobile-bff-prod/v1/homes/{home_id}/nodes/{node_id}/commands",
            "/api-enki-mobile-bff-prod/v1/nodes/{node_id}/commands",
        ]

    def _ac_paths(self, node_id: str) -> list[str]:
        """Return candidate paths for AC-state commands."""
        return [
            f"{ENKI_EQUATION_AIRCO_URL}/equation-airco/{node_id}/change-airconditioner-state",
            f"/api-enki-airconditioner-prod/v1/airconditioner/{node_id}/change-airconditioner-state",
            f"/api-enki-airconditioner-prod/v1/airconditioners/{node_id}/change-airconditioner-state",
            f"/api-enki-air-conditioner-prod/v1/air-conditioner/{node_id}/change-airconditioner-state",
            f"/api-enki-air-conditioning-prod/v1/airconditioner/{node_id}/change-airconditioner-state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/change-airconditioner-state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/change-air-conditioner-state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/capabilities/change_airconditioner_state",
            f"/api-enki-mobile-bff-prod/v1/nodes/{node_id}/capabilities/change-airconditioner-state",
            "/api-enki-mobile-bff-prod/v1/homes/{home_id}/nodes/{node_id}/capabilities/change_airconditioner_state",
            "/api-enki-mobile-bff-prod/v1/homes/{home_id}/nodes/{node_id}/capabilities/change-airconditioner-state",
            "/api-enki-mobile-bff-prod/v1/homes/{home_id}/nodes/{node_id}/commands",
            "/api-enki-mobile-bff-prod/v1/nodes/{node_id}/commands",
        ]


def parse_power(device: EnkiDevice) -> bool | None:
    """Parse power from discovered state."""
    value = _find_first(device.ac_state, {"electricalPower", "power", "state"})
    if value is None:
        value = device.data.get("electricalPower")
    if value is None:
        description = device.data.get("description")
        if isinstance(description, dict):
            i18n = description.get("i18n")
            if i18n == "common.powered_on":
                return True
            if i18n == "common.powered_off":
                return False
    if isinstance(value, str):
        upper = value.upper()
        if upper == "ON":
            return True
        if upper == "OFF":
            return False
    if isinstance(value, bool):
        return value
    return None


def parse_temperature(device: EnkiDevice) -> float | None:
    """Parse current temperature from discovered state."""
    value = _find_first(
        device.ac_state,
        {"currentTemperature", "current_temperature", "temperature"},
    )
    if value is None:
        value = device.data.get("currentTemperature")
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_target_temperature(device: EnkiDevice) -> float | None:
    """Parse target temperature from discovered state."""
    value = _find_first(
        device.ac_state,
        {"targetTemperature", "target_temperature", "setpoint", "temperatureSetting"},
    )
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_operating_mode(device: EnkiDevice) -> str | None:
    """Parse AC operating mode from discovered state."""
    value = _find_first(device.ac_state, {"operatingMode", "operating_mode"})
    return value.upper() if isinstance(value, str) else None


def parse_fan_speed(device: EnkiDevice) -> str | None:
    """Parse AC fan speed from discovered state."""
    value = _find_first(device.ac_state, {"fanSpeed", "fan_speed"})
    return value.upper() if isinstance(value, str) else None


def parse_horizontal_swing(device: EnkiDevice) -> str | None:
    """Parse AC horizontal swing from discovered state."""
    value = _find_first(device.ac_state, {"swingOrientation", "swing_orientation"})
    if isinstance(value, dict):
        horizontal = value.get("horizontal")
        return horizontal.upper() if isinstance(horizontal, str) else None
    return None


def parse_vertical_swing(device: EnkiDevice) -> str | None:
    """Parse AC vertical swing from discovered state."""
    value = _find_first(device.ac_state, {"swingOrientation", "swing_orientation"})
    if isinstance(value, dict):
        vertical = value.get("vertical")
        return vertical.upper() if isinstance(vertical, str) else None
    return None


def parse_boolean_mode(device: EnkiDevice, field_name: str) -> bool | None:
    """Parse a boolean AC mode flag from discovered state."""
    value = _find_first(device.ac_state, {field_name})
    return value if isinstance(value, bool) else None

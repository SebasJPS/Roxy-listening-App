"""Einrichtung der Roxy Espresso: automatische Bluetooth-Erkennung oder Auswahl aus der Liste."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_MIN_SHOT_SECONDS,
    CONF_PAUSE_MINUTES,
    CONF_READY_DELTA,
    DEFAULT_MIN_SHOT_SECONDS,
    DEFAULT_PAUSE_MINUTES,
    DEFAULT_READY_DELTA,
    DEVICE_NAME,
    DOMAIN,
    SERVICE_UUID,
)

TITLE = "Roxy Espresso"


def _is_roxy(info: BluetoothServiceInfoBleak) -> bool:
    return info.name == DEVICE_NAME or SERVICE_UUID in info.service_uuids


class RoxyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config-Flow für die Roxy."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._candidates: dict[str, str] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Von HA per Bluetooth gefunden."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._discovery = discovery_info
        self.context["title_placeholders"] = {"name": TITLE}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Gefundene Maschine bestätigen."""
        assert self._discovery is not None
        if user_input is not None:
            return self.async_create_entry(
                title=TITLE, data={CONF_ADDRESS: self._discovery.address}
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"address": self._discovery.address},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manuell hinzufügen: aus den gefundenen Geräten wählen."""
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=TITLE, data={CONF_ADDRESS: address})

        configured = self._async_current_ids(include_ignore=False)
        for info in async_discovered_service_info(self.hass, connectable=True):
            if info.address in configured or not _is_roxy(info):
                continue
            self._candidates[info.address] = f"{info.name or TITLE} ({info.address})"

        if not self._candidates:
            return self.async_abort(reason="no_devices_found")

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_ADDRESS): vol.In(self._candidates)}
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> RoxyOptionsFlow:
        return RoxyOptionsFlow()


class RoxyOptionsFlow(OptionsFlow):
    """Einstellungen: Pausendauer, Mindestdauer eines Bezugs, Bereit-Schwelle."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PAUSE_MINUTES,
                    default=opts.get(CONF_PAUSE_MINUTES, DEFAULT_PAUSE_MINUTES),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1, max=120, step=1, unit_of_measurement="min",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_MIN_SHOT_SECONDS,
                    default=opts.get(CONF_MIN_SHOT_SECONDS, DEFAULT_MIN_SHOT_SECONDS),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=60, step=1, unit_of_measurement="s",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_READY_DELTA,
                    default=opts.get(CONF_READY_DELTA, DEFAULT_READY_DELTA),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=10, step=0.5, unit_of_measurement="°C",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

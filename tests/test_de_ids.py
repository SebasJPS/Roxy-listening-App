"""Entitäts-IDs bei deutscher Sprache (für die README)."""

from homeassistant.core import HomeAssistant

from .common import setup_integration


async def test_german_ids(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    entry, clients, patches = await setup_integration(hass)
    try:
        ids = sorted(s.entity_id for s in hass.states.async_all() if "roxy" in s.entity_id)
        print("\n".join(ids))
        for eid in ["sensor.roxy_espresso_druck", "sensor.roxy_espresso_bruhtemperatur",
                    "binary_sensor.roxy_espresso_bezug_lauft", "event.roxy_espresso_bezug",
                    "switch.roxy_espresso_fur_roxy_app_freigeben", "sensor.roxy_espresso_bezuge",
                    "sensor.roxy_espresso_letzter_bezug_max_druck", "binary_sensor.roxy_espresso_bereit",
                    "binary_sensor.roxy_espresso_anzeige",
                    "sensor.roxy_espresso_empfehlung", "select.roxy_espresso_geschmack",
                    "select.roxy_espresso_rostung", "number.roxy_espresso_mahlgrad",
                    "button.roxy_espresso_neue_bohnen", "select.roxy_espresso_bohnen",
                    "text.roxy_espresso_name_der_bohnen", "select.roxy_espresso_muhle",
                    "select.roxy_espresso_bruhprofil",
                    "sensor.roxy_espresso_verbindungsstatus"]:
            assert eid in ids, eid
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        for p in patches:
            p.stop()

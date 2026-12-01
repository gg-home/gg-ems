# EMS 0.2.1 — native entity naming upgrade

Upgrade from a fully native EMS 0.2.0 installation. This is not a YAML ownership
migration. Make a full Home Assistant backup, including Recorder and .storage.
Test on a restored backup with inverter control isolated first. Do not remove
the existing EMS config entry or rename entities manually.

The version 1-to-2 config entry migration runs after Home Assistant has started
and Recorder is ready. Initial setup may temporarily report retry while waiting
for Recorder. It validates all 34 registry identities, existing meter restore
payloads, and destination state/statistics metadata. It renames the existing
registry entries (including unique IDs) without changing their UUIDs. HA's
registry events migrate the Recorder metadata; EMS waits for the queued work
and verifies the same metadata IDs before loading sensors and reconstructing
rolling statistics. An interrupted migration can resume if identities remain
unambiguous. No SQL writes or entity deletions by EMS.

Existing custom display names on renamed entities are cleared so the integration's
standard names take effect. Labels, areas, other entity settings and unchanged
entity names remain as before.

## Renamed sensor IDs

| Old entity ID | New entity ID | New display name |
| --- | --- | --- |
| `sensor.ems_pv_energy_production_daily` | `sensor.ems_pv_energy_daily` | EMS PV Energy Daily |
| `sensor.ems_daily_grid_energy_cost` | `sensor.ems_grid_cost_daily` | EMS Grid Cost Daily |
| `sensor.ems_battery_night_charge_today` | `sensor.ems_battery_night_charge_target_soc` | EMS Battery Night Charge Target SOC |
| `sensor.ems_required_night_energy` | `sensor.ems_battery_night_charge_required_energy` | EMS Battery Night Charge Required Energy |
| `sensor.ems_required_charge_hours` | `sensor.ems_battery_night_charge_required_hours` | EMS Battery Night Charge Required Hours |
| `sensor.ems_essential_energy_remaining_pv_peek` | `sensor.ems_essential_energy_remaining_pv_peak` | EMS Essential Energy Remaining PV Peak |
| `sensor.ems_load_energy_daily_pv_peek` | `sensor.ems_load_energy_daily_pv_peak` | EMS Load Energy Daily PV Peak |
| `sensor.ems_load_energy_daily_pv_offpeek` | `sensor.ems_load_energy_daily_pv_offpeak` | EMS Load Energy Daily PV Offpeak |
| `sensor.ems_load_energy_daily_non_pv_peek` | `sensor.ems_load_energy_daily_non_pv_peak` | EMS Load Energy Daily Non-PV Peak |
| `sensor.ems_load_energy_daily_non_pv_peek_pre_pv` | `sensor.ems_load_energy_daily_non_pv_peak_pre_pv` | EMS Load Energy Daily Non-PV Peak Pre-PV |
| `sensor.ems_load_energy_daily_non_pv_offpeek` | `sensor.ems_load_energy_daily_non_pv_offpeak` | EMS Load Energy Daily Non-PV Offpeak |
| `sensor.ems_essential_load_energy_daily_pv_peek` | `sensor.ems_essential_load_energy_daily_pv_peak` | EMS Essential Load Energy Daily PV Peak |
| `sensor.ems_essential_load_energy_daily_pv_offpeek` | `sensor.ems_essential_load_energy_daily_pv_offpeak` | EMS Essential Load Energy Daily PV Offpeak |
| `sensor.ems_essential_load_energy_daily_non_pv_peek` | `sensor.ems_essential_load_energy_daily_non_pv_peak` | EMS Essential Load Energy Daily Non-PV Peak |
| `sensor.ems_essential_load_energy_daily_non_pv_peek_pre_pv` | `sensor.ems_essential_load_energy_daily_non_pv_peak_pre_pv` | EMS Essential Load Energy Daily Non-PV Peak Pre-PV |
| `sensor.ems_essential_load_energy_daily_non_pv_offpeek` | `sensor.ems_essential_load_energy_daily_non_pv_offpeak` | EMS Essential Load Energy Daily Non-PV Offpeak |
| `sensor.ems_non_essential_load_energy_daily_pv_peek` | `sensor.ems_non_essential_load_energy_daily_pv_peak` | EMS Non-Essential Load Energy Daily PV Peak |
| `sensor.ems_non_essential_load_energy_daily_pv_offpeek` | `sensor.ems_non_essential_load_energy_daily_pv_offpeak` | EMS Non-Essential Load Energy Daily PV Offpeak |
| `sensor.ems_non_essential_load_energy_daily_non_pv_peek` | `sensor.ems_non_essential_load_energy_daily_non_pv_peak` | EMS Non-Essential Load Energy Daily Non-PV Peak |
| `sensor.ems_non_essential_load_energy_daily_non_pv_peek_pre_pv` | `sensor.ems_non_essential_load_energy_daily_non_pv_peak_pre_pv` | EMS Non-Essential Load Energy Daily Non-PV Peak Pre-PV |
| `sensor.ems_non_essential_load_energy_daily_non_pv_offpeek` | `sensor.ems_non_essential_load_energy_daily_non_pv_offpeak` | EMS Non-Essential Load Energy Daily Non-PV Offpeak |
| `sensor.ems_load_energy_yesterday_non_pv_offpeek` | `sensor.ems_load_energy_yesterday_non_pv_offpeak` | EMS Load Energy Yesterday Non-PV Offpeak |
| `sensor.ems_load_energy_yesterday_non_pv_peek` | `sensor.ems_load_energy_yesterday_non_pv_peak` | EMS Load Energy Yesterday Non-PV Peak |
| `sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv` | `sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv` | EMS Load Energy Yesterday Non-PV Peak Pre-PV |
| `sensor.ems_load_energy_yesterday_pv_peek` | `sensor.ems_load_energy_yesterday_pv_peak` | EMS Load Energy Yesterday PV Peak |
| `sensor.ems_essential_load_energy_yesterday_pv_peek` | `sensor.ems_essential_load_energy_yesterday_pv_peak` | EMS Essential Load Energy Yesterday PV Peak |
| `sensor.ems_load_energy_non_pv_peek_pre_pv_7d_max` | `sensor.ems_load_energy_non_pv_peak_pre_pv_7d_max` | EMS Load Energy Non-PV Peak Pre-PV 7d Max |
| `sensor.ems_load_energy_non_pv_peek_pre_pv_7d_mean` | `sensor.ems_load_energy_non_pv_peak_pre_pv_7d_mean` | EMS Load Energy Non-PV Peak Pre-PV 7d Mean |
| `sensor.ems_essential_load_energy_pv_peek_7d_max` | `sensor.ems_essential_load_energy_pv_peak_7d_max` | EMS Essential Load Energy PV Peak 7d Max |
| `sensor.ems_essential_load_energy_pv_peek_7d_mean` | `sensor.ems_essential_load_energy_pv_peak_7d_mean` | EMS Essential Load Energy PV Peak 7d Mean |
| `sensor.ems_load_energy_non_pv_peek_pre_pv_3d_max` | `sensor.ems_load_energy_non_pv_peak_pre_pv_3d_max` | EMS Load Energy Non-PV Peak Pre-PV 3d Max |
| `sensor.ems_load_energy_pv_peek_3d_mean` | `sensor.ems_load_energy_pv_peak_3d_mean` | EMS Load Energy PV Peak 3d Mean |
| `sensor.ems_load_energy_non_pv_peek_pre_pv_7d_p90` | `sensor.ems_load_energy_non_pv_peak_pre_pv_7d_p90` | EMS Load Energy Non-PV Peak Pre-PV 7d P90 |
| `sensor.ems_essential_load_energy_pv_peek_7d_p90` | `sensor.ems_essential_load_energy_pv_peak_7d_p90` | EMS Essential Load Energy PV Peak 7d P90 |

## PV tariff option spelling

The three native selector entity IDs are unchanged. The five options become
`pv_peak`, `pv_offpeak`, `non_pv_peak`, `non_pv_peak_pre_pv`,
`non_pv_offpeak`. Their saved active option is converted before the selectors
publish their state. The external EVN options `peak` and `offpeak` are unchanged.

If additional external selectors are targeted by the `has_pv_tariffs` label
(including labels on devices or areas), ensure they support the corrected
options before upgrading. EMS checks directly labeled enabled select entities;
it does not rewrite external definitions or their histories. Check the
complete label target yourself, including indirect targets. Update references
in dashboards, automations, templates, scripts, Recorder filters and the
Energy dashboard as necessary. Do not rename external sensors for this upgrade.

## Verify

Record current and previous-period meter values, active tariff, lifetime
financial and energy integrators and historical graphs before updating.
Merge, install 0.2.1 and restart outside charging or tariff transitions.
Do not change the remaining local YAML package. EMS control is not operational
while the config entry is awaiting migration. Verify EMS Activity is Ready,
all 34 new IDs, current and last_period meter values, restored tariff,
historical state graphs, long-term statistics and rolling values. Normal
energy during downtime is not reconstructed. If migration reports a collision,
do not delete registry entries or statistics; investigate or restore the full
pre-upgrade backup. Do not downgrade only the integration files after renaming.

Fresh installations use the new names and entry version 2 without migration.

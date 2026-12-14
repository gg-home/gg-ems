# EMS configuration

Select EMS's configurable external entity inputs during setup, grouped by Grid Measurements, Electricity Tariffs, Battery and Inverter, Solar and Forecast, and Load. Change them later
from the integration's **Configure** menu. EMS-owned sensors and daily tariff
selectors are created by the integration; do not define them in YAML.

## Battery settings

Enter total battery capacity (kWh) and empty reserve (%) directly in the
Battery and Inverter configuration. These are stored EMS settings, not entity
selectors or external helpers. The numeric ranges are 1–100 kWh (0.01 step)
and 0–50% (1 step), matching the previously documented helper settings.

On upgrade EMS copies the actual values of the previously selected helpers,
including selections stored in options. If those values are unavailable at
startup, setup retries without assuming replacement values. Restore the
helpers or enter the numbers manually in the Battery and Inverter configuration.
Once migrated, the old helpers are no longer required by EMS. Existing helpers
are not deleted; other automations may still use them.

## External entities

| Configuration section | Entity types to select |
| --- | --- |
| Grid measurements | Grid power sensor, cumulative grid import energy sensor |
| Electricity tariffs | Numeric price entity per tariff, local-time schedules |
| Battery and Inverter | Battery SOC and power sensors, grid charge switch, charge mode selector, charge target number |
| Solar and Forecast | PV power and daily energy sensors, forecast for today and remaining forecast sensors |
| Load | Total load power, non-essential load power, and total load energy sensors |

The inverter charge mode selector must provide `Allow Grid` and
`No Grid or Gen`. The selected price entities must have numeric values in €/kWh.
Select a cumulative **import-only** energy sensor in kWh (not grid power,
net import/export or daily tariff energy). EMS creates a daily meter for every configured tariff and controls their tariff selector. Existing peak/offpeak meter and cost entity IDs are unchanged. Additional compatible EMS PV
tariff selectors may carry the `has_pv_tariffs` label. Forecast updates remain
externally managed. Changing selections reloads EMS without a Home Assistant restart.

## Electricity tariffs (stage 2)

Open **Configure → Electricity tariffs → Choose tariff model**. Choose Single
(one all-day price), Peak / offpeak (two tariffs), or Custom (add, edit, retire
or restore any number of tariffs). Edit each active tariff to select an existing
numeric price entity in €/kWh and its hours. The dual preset retains the original
Bulgarian schedule: peak 06:00–22:00 standard time, 07:00–23:00 daylight-saving
time; offpeak covers the remaining hours. Use comma-separated local
`HH:MM-HH:MM` ranges for split periods, overnight ranges for cross-midnight
windows, and `00:00-00:00` for 24 hours. An empty daylight-saving schedule uses
the standard schedule. Both schedules must cover every minute exactly once.
Validate and return, then save the overall EMS configuration.

Existing version-7 installations migrate to the dual model using their own
selected price entities; no meter, history or statistics are renamed or reset.
Every tariff has a permanent internal ID. Editing a name or schedule preserves
its meter. Retiring a tariff keeps its meter and historical data, but removes
it from future collection; today's previously collected energy is still included
in the daily cost. The single preset uses `flat`; dual uses `peak` and `offpeak`.
The original cost calculation values all of today's recorded tariff energy
at the corresponding currently selected price. Intraday price changes therefore
revalue today's meter balance (as before); use a stable price per tariff and
prefer changing configuration away from boundaries.

`select.ems_grid_energy_daily` follows the schedule automatically and rejects
manual selection of a different tariff. Grid current tariff, current price, next
tariff and next tariff time are exposed as EMS Grid sensors; a single tariff has
no next transition. The existing grid and reference cost rates use the current
price. Meter source and statistics are not reset.

**Stage 3.1 — Grid charging permission:** edit any active tariff and set
**Allow battery charging from grid**. EMS controls the configured inverter grid
charging permission switch from the active tariff, independently of tariff
name or model. The new `binary_sensor.ems_grid_charge_allowed` reports this
permission, not actual charging. Missing, unknown, unavailable and retired
tariffs prohibit charging. EMS reapplies permission at startup, configuration
reload, tariff changes and the existing 00:05 safeguard.

Existing dual plans migrate with Peak disabled and Offpeak enabled (regardless
of their display names). Existing single/custom plans migrate with permission
disabled for every tariff, preserving their previous behavior. Newly created
custom and single tariffs default to disabled; the new dual preset defaults
to Offpeak enabled. Editing or retiring and restoring a tariff retains its
configured permission and meter identity.

Permission alone does not set the inverter mode or SOC target. The legacy
midnight–06:00 smart charging algorithm remains dual-only until stage 3.2;
non-dual users may explicitly allow the inverter permission switch, but EMS
does not run that smart charging algorithm. Actual charging depends on the
inverter mode and target. PV consumption classification and all forecasts
remain unchanged until stage 3.3.

## Upgrade: external grid utility meter

Make a full Home Assistant backup, including Recorder, before upgrading. Perform
the procedure separately on each installation and avoid tariff or midnight
boundaries. Do not delete the previous helper, clear Recorder statistics, or
reset its meters.

1. Install the upgrade with the original helper and its selected entities still
   enabled. EMS discovers the actual cumulative source and original registry
   identities and checks Recorder destination collisions before disabling the
   original UI-created Utility Meter helper automatically, without deleting it.
   Its source reset and availability settings are retained. For YAML only,
   remove the meter definition and restart after EMS logs that capture succeeded.
2. EMS transfers the original registry identities to its own platform, renames
   the corresponding Recorder metadata, and verifies the metadata IDs before
   starting its new meters. Original restore data is required. Existing
   destination history, inconsistent configuration, and missing restore data
   stop migration rather than overwrite data. Do not re-enable or delete the
   old helper after transfer. If setup fails, inspect the EMS logs; restore the
   full backup rather than attempting to downgrade code alone.
3. Verify the current meter counters, last-period values, historical charts and
   long-term statistics for the two native sensors. Update dashboards and
   automations that referenced the old IDs; keep the old helper disabled.
   A disabled helper is not deleted automatically.

| Old configured role (instance-specific) | New EMS entity |
| --- | --- |
| Grid peak energy | `sensor.ems_grid_energy_daily_peak` |
| Grid off-peak energy | `sensor.ems_grid_energy_daily_offpeak` |
| Grid tariff selector | `select.ems_grid_energy_daily` |

This migration supports the standard daily cumulative utility meter with a
midnight reset, peak/offpeak tariffs, and kWh source. Different reset modes,
missing registry identities or incompatible meter options require review before
migration; no guessed source is used during upgrade. Energy imported during the brief unloaded interval may not be attributed by the
native meter; perform the first upgrade when grid import is stable or zero,
and away from tariff or midnight boundaries.

The excluded previous-day cooling and pool energy sensors remain optional fixed
inputs. If they are absent or unavailable, EMS treats them as zero. The PV window
also uses Home Assistant's standard `sun.sun` entity.

## Recorder and local configuration

Keep Recorder enabled and retain at least seven days of source sensor
history for rolling statistics. Recorder retention and commit interval
are global Home Assistant settings, not EMS settings. Existing installations
should preserve their current retention and filters.

If external pool definitions or Recorder settings
are currently grouped in a local YAML package, leave that package enabled
until those definitions are relocated. Removing a repository file does not
remove or replace the configuration on a running Home Assistant installation.
Do not load duplicate definitions or delete existing entities.

## Operation

The native season selector is `select.ems_season_mode`. It restores the
last chosen season and does not currently control any calculations.
See [operating parameters](deferred-configuration.md) for current defaults.

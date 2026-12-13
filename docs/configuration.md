# EMS configuration

Select EMS's configurable external entity inputs during setup, grouped by Grid
and Tariffs, Battery and Inverter, Solar and Forecast, and Load. Change them later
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
| Grid and Tariffs | Numeric price entities, grid power sensor, cumulative grid import energy sensor |
| Battery and Inverter | Battery SOC and power sensors, grid charge switch, charge mode selector, charge target number |
| Solar and Forecast | PV power and daily energy sensors, forecast for today and remaining forecast sensors |
| Load | Total load power, non-essential load power, and total load energy sensors |

The inverter charge mode selector must provide `Allow Grid` and
`No Grid or Gen`. The selected price entities must have numeric values in €/kWh.
Select a cumulative **import-only** energy sensor in kWh (not grid power,
net import/export or daily tariff energy). EMS creates the grid daily peak and
offpeak meters and controls their tariff selector. The existing price schedule,
battery control and cost entity IDs are unchanged. Additional compatible EMS PV
tariff selectors may carry the `has_pv_tariffs` label. Forecast updates remain
externally managed. Changing selections reloads EMS without a Home Assistant restart.

## Upgrade: external grid utility meter

Make a full Home Assistant backup, including Recorder, before upgrading. Perform
the procedure separately on each installation and avoid tariff or midnight
boundaries. Do not delete the previous helper, clear Recorder statistics, or
reset its meters.

1. Install the upgrade with the original helper and its selected entities still
   loaded. EMS discovers the actual cumulative source from that helper and
   saves the original registry identities and source in the EMS config entry.
   The setup retry message will say when this capture is complete.
2. Only after capture succeeds, disable the old UI-created Utility Meter config
   entry without deleting it. For YAML, remove only that meter definition and
   restart Home Assistant. All three original entities must already have registry
   identities; YAML utility meters without unique IDs need preparation before
   migration. If any identity or restore data is missing, stop and retain the
   original configuration/backup. Do not create empty replacement meters.
3. EMS retries setup, transfers the original registry identities to its own
   platform, renames the corresponding Recorder metadata, and verifies the
   metadata IDs before starting its new meters. The original sensor restore data
   is required. Existing destination history, inconsistent configuration, and
   missing restore data cause migration to stop rather than overwrite data.
4. Verify the current meter counters, last-period values, historical charts and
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
migration; no guessed source is used during upgrade. A gap across a tariff or
daily boundary while the old meter is unloaded cannot be reconstructed exactly
from a cumulative source alone.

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

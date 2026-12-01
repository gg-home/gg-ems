# EMS 0.1.5 — Daily utility meter cutover

Scope: PV production and the three daily load meter groups (16 sensors and
three tariff selectors). No pool or external EVN meter changes, including their
existing names, definitions and history. The previously migrated energy
integrators remain unchanged.

## Before the cutover

1. Verify EMS 0.1.4 is working, and make a full backup including Recorder and
   .storage. Test on a restored backup with inverter control isolated.
2. Record all 16 daily values, last_period, last_reset, last_valid_state,
   active tariffs and label assignments. Verify kWh states and history.
3. Before renaming the meters, temporarily add an availability condition to
   the five legacy yesterday-load templates (four total-load, one essential
   load). For each existing state_attr expression, use its existing daily
   sensor ID in the condition. Example:

   ```yaml
   availability: "{{ state_attr('sensor.load_energy_daily_pv_peek', 'last_period') is not none }}"
   ```

   Reload Template entities. This avoids recording an artificial zero when an
   old daily entity ID disappears during renaming. The final compatibility
   YAML already includes the conditions using the new IDs.
4. Choose a short maintenance interval away from midnight, PV/offpeak tariff
   changes and charging transitions. Rename the sensor entity IDs in the UI;
   rename the three selectors last, then complete the restart promptly. Do
   not leave the old YAML running with renamed selectors for a prolonged time.
   Keep the tariff option strings and original YAML unique IDs unchanged.

## Entity IDs to rename in Home Assistant

Change both entity ID and display name (prefix EMS). Do not delete entries.

| Existing | New |
| --- | --- |
| `sensor.pv_energy_production_daily` | `sensor.ems_pv_energy_production_daily` |
| `sensor.load_energy_daily_pv_peek` | `sensor.ems_load_energy_daily_pv_peek` |
| `sensor.load_energy_daily_pv_offpeek` | `sensor.ems_load_energy_daily_pv_offpeek` |
| `sensor.load_energy_daily_non_pv_peek` | `sensor.ems_load_energy_daily_non_pv_peek` |
| `sensor.load_energy_daily_non_pv_peek_pre_pv` | `sensor.ems_load_energy_daily_non_pv_peek_pre_pv` |
| `sensor.load_energy_daily_non_pv_offpeek` | `sensor.ems_load_energy_daily_non_pv_offpeek` |
| `select.load_energy_daily` | `select.ems_load_energy_daily` |
| `sensor.essential_load_energy_daily_pv_peek` | `sensor.ems_essential_load_energy_daily_pv_peek` |
| `sensor.essential_load_energy_daily_pv_offpeek` | `sensor.ems_essential_load_energy_daily_pv_offpeek` |
| `sensor.essential_load_energy_daily_non_pv_peek` | `sensor.ems_essential_load_energy_daily_non_pv_peek` |
| `sensor.essential_load_energy_daily_non_pv_peek_pre_pv` | `sensor.ems_essential_load_energy_daily_non_pv_peek_pre_pv` |
| `sensor.essential_load_energy_daily_non_pv_offpeek` | `sensor.ems_essential_load_energy_daily_non_pv_offpeek` |
| `select.essential_load_energy_daily` | `select.ems_essential_load_energy_daily` |
| `sensor.non_essential_load_energy_daily_pv_peek` | `sensor.ems_non_essential_load_energy_daily_pv_peek` |
| `sensor.non_essential_load_energy_daily_pv_offpeek` | `sensor.ems_non_essential_load_energy_daily_pv_offpeek` |
| `sensor.non_essential_load_energy_daily_non_pv_peek` | `sensor.ems_non_essential_load_energy_daily_non_pv_peek` |
| `sensor.non_essential_load_energy_daily_non_pv_peek_pre_pv` | `sensor.ems_non_essential_load_energy_daily_non_pv_peek_pre_pv` |
| `sensor.non_essential_load_energy_daily_non_pv_offpeek` | `sensor.ems_non_essential_load_energy_daily_non_pv_offpeek` |
| `select.non_essential_load_energy_daily` | `select.ems_non_essential_load_energy_daily` |

## Coordinated cutover

1. Install the 0.1.5 integration files without restarting.
2. Remove only the four YAML meter groups with keys
   `pv_energy_production_daily`, `load_energy_daily`,
   `essential_load_energy_daily`, `non_essential_load_energy_daily`.
   Use the new compatibility file if it matches your local configuration.
   Preserve both pool meter definitions exactly.
3. Update the five yesterday-load template references (and their availability
   conditions) and the existing 3-day PV mean statistics source to the new
   daily sensor IDs. The new compatibility file already does this. Do not
   rename the dependent template or statistics entities yet.
4. Update any external dashboards or automations using the renamed IDs.
   Preserve the `has_pv_tariffs` label assignments.
5. Check configuration and restart once. Leave the EMS config entry and all
   19 legacy registry entries in place. Do not delete statistics.

EMS verifies the complete legacy registry identity set and each restore
payload, rejects loaded legacy entities and remaining YAML definitions, then
uses the core registry platform-transfer API to preserve the entries. It
creates native UtilityMeterSensor and TariffSelect instances with the same
daily cycle, zero offset, tariff options, source counters and YAML default
options. Parent groups are registered in the core utility meter data structure.
The controller retains external label-based tariff targets and explicitly
includes the three EMS selectors. The former external daily-meter startup
prerequisite is now an internally created sensor.

## Verify

- Check all 19 entity IDs, EMS ownership and no suffixes.
- Confirm all daily totals, previous periods, historical graphs, statistics
  and selected tariff. Allow for a short observation gap during the restart;
  core tariff tracking resumes after startup. Observe normal accumulation,
  a tariff change, a midnight reset and another restart.
- Confirm the five previous-day templates and the existing statistics update
  normally; check EMS forecasts, battery charging and activity.
- Confirm the pool meters and EVN meter remain external and unchanged.
- `utility_meter.reset` continues to use the core reset dispatcher. For
  calibration of EMS-owned meters use `ems.calibrate` instead of
  `utility_meter.calibrate`, which is scoped to the original platform.
  External utility meter calibration is unchanged.

If a preflight reports missing or invalid restore data, do not delete the
entries to bypass it. Restore the pre-cutover backup if ownership has already
transferred. A full backup is the safe rollback after registry handover.
The HA core implementation APIs are reused; live HA behavior and continuity
must be tested against the installed version and Recorder database.

# Initial migration and historical-data exceptions

## Strategy

Do not create replacement counters with new entity IDs. Retain the Home Assistant implementations of utility_meter, integration and statistics, along with their input dependencies, names, unique IDs, cycles, state classes, tariffs, reset behavior and integration methods. The compatibility YAML is an explicit temporary exception to the EMS naming rule. From EMS 0.1.4, the two load energy integrators are native EMS entities; see [their separate cutover instructions](energy-integrator-migration.md) before upgrading. The remaining entities are derived from the legacy package. The three cost-rate source IDs are unchanged. Recorder retention and the two existing capacity input helpers remain in the package for now.

No direct database edits are performed. The two load integrators have a narrowly scoped, in-place registry ownership transfer in 0.1.4; no other registry entries are automatically changed. The recorder history for renamed instantaneous calculation entities (as opposed to the retained counters and statistical inputs) is not automatically migrated. Keeping the same existing registry entries and statistic IDs is intended to preserve data, but restoration and historical continuity have not been tested against the production database. Do not rename or delete the entities below.

From EMS 0.1.5, the four PV/load daily utility meter groups also use in-place registry ownership transfer. Follow [the utility meter cutover instructions](utility-meter-migration.md). Pool meters and their yesterday sensors are external to EMS and remain unchanged here until the operator moves them to a separate package.

From EMS 0.1.7, the five yesterday-load templates are native sensors; see [the yesterday sensor cutover](yesterday-sensor-migration.md). Their original registry UUIDs and renamed source histories are retained by the in-place transfer. No pool or EVN entity is included.

From EMS 0.1.8, the six rolling statistics sensors are native and use the core Recorder-backed Statistics implementation. Follow [the statistics cutover](statistics-migration.md). The two P90 estimates read the renamed statistics.

From EMS 0.1.9, the two P90-named weighted estimates are also native. Follow [the weighted estimate cutover](weighted-estimates-migration.md). Their formulas and numeric fallbacks are unchanged.

From EMS 0.1.10, the daily monetary template and all three lifetime monetary counters are native. Follow [the financial cutover](financial-sensors-migration.md). The external EVN meter and price helpers are unchanged.

### Exception register

Each item/group is deferred until an explicit migration plan is approved.

| Existing entity IDs / group | Reason |
| --- | --- |
| `sensor.yard0_pool_heatpump_energy_daily`, `sensor.yard1_pool_pump_energy_daily` | Daily pool meters |
| `sensor.yard0_pool_heatpump_energy_yesterday`, `sensor.yard1_pool_pump_energy_yesterday` | Excluded-energy inputs; retain registry mapping (the legacy name of the latter says Yard0) |
| `select.daily_energy_evn`, `sensor.daily_energy_evn_peak`, `sensor.daily_energy_evn_offpeak` | External EVN meter, definition not in legacy repo; retain unchanged |
| `input_number.ems_battery_total_capacity_kwh`, `input_number.ems_battery_empty_percentage` | Existing capacity configuration; retained unchanged and already EMS-prefixed |

Entity IDs above are the expected names from the legacy file, not an exported entity registry. Verify actual IDs, unique IDs and statistics IDs before cutover. The legacy 3-day PV mean unique ID contains an extra "daily"; do not change it. Keep all actual `has_pv_tariffs` label assignments intact.

## Cutover checklist (test on a restored backup first)

1. Make a full backup of Home Assistant including recorder DB. Record all meter states, last_period attributes, lifetime totals, statistics IDs, tariff labels and current inverter settings. Export or record all legacy entity IDs. Confirm the external EVN meter, prices, Solcast, MQTT, nonessential power and cooling/pool source entities are present.
2. Install the custom component files. Do not add the integration yet.
3. Disable the existing **EVN tariff switch**, **Battery smart charge**, **PV tariff selector** and **Battery Grid Charge only during offpeek** automations. Keep forecast updates external. If using the existing **Solcast Forecast Manual Updates (Offpeak + PV)** automation, keep it enabled (or re-enable it after updating EMS to 0.1.3 or later); replace its old window IDs with `binary_sensor.ems_grid_offpeak_window` and `binary_sensor.ems_pv_hours_window` once the native entities are available. Users may choose any forecast update schedule instead. Leave the actual EVN outage notification running. The trailing FTC thermostat fragment is not part of EMS. Do not import the malformed automation export.
4. Replace only the original battery smart charge YAML package with [ems_history_compatibility.yaml](../migration/ems_history_compatibility.yaml), not both. Retain any other existing dependencies and recorder settings. Run HA configuration check, then restart. During the interval before native setup, retained integrators' new or replaced sources may temporarily be unavailable. Perform this outside charging transitions and monitor the inverter.
5. If any stale template registry entries occupy native EMS entity IDs, resolve only the obsolete *calculation* entities after backup and review. Never remove, rename or recreate the history exceptions. The integration refuses to set up if the intended native IDs are occupied by other platforms, except for the explicitly supported unloaded load integrator handover. EMS reports all occupied native IDs in one setup error. See the complete reservation list below. Do not rename these IDs yet because native dependencies and the compatibility package refer to them.
6. Add EMS in Devices & services and confirm the migration checklist. Verify no suffixes such as _2 were assigned. Check the two windows, tariff selectors, target SOC and all source readings before leaving the system unattended.
7. Update external dashboards/automations referencing migrated legacy calculation IDs. The historical exceptions and external source IDs stay unchanged. Confirm the lifetime totals and previous-day data retain their values after a restart. Verify actual charging permission and program 1 commands during off-peak and peak periods, and confirm forecast inputs are updated by the chosen external mechanism.
8. Roll back if any result differs unexpectedly: disable/remove the EMS entry first, restore the original package and four legacy control automations, restore legacy window IDs in any external forecast automation, restart and verify inverter settings. Use the backup if any historical data was changed.

## Native entity ID cleanup

After replacing the old YAML package and restarting Home Assistant, open **Settings > Devices & services > Entities** and review all IDs in the EMS setup error together. Remove only obsolete legacy registry entries. If an entity is still being provided by another integration or YAML definition, resolve that source first; do not delete a working entity. If the error lists a renamed native EMS entity, restore its expected ID instead of deleting it.

The following original 17 calculation/window IDs are reserved by native EMS. The activity entity and two new load integrators are also reserved; never delete the legacy registry entries for the load integrators. This is a reference list, not an instruction to delete all of them. IDs already owned by EMS and unoccupied IDs need no cleanup. Never delete any historical exception listed above.

```text
binary_sensor.ems_grid_offpeak_window
binary_sensor.ems_pv_hours_window
sensor.ems_excluded_energy_yesterday
sensor.ems_battery_usable_capacity
sensor.ems_battery_night_charge_today
sensor.ems_grid_cost_rate
sensor.ems_grid_reference_cost_rate
sensor.ems_instant_savings_rate
sensor.ems_required_night_energy
sensor.ems_required_charge_hours
sensor.ems_house_power
sensor.ems_battery_energy_needed_today
sensor.ems_essential_load_power
sensor.ems_pv_surplus_power
sensor.ems_pv_available_load_power
sensor.ems_essential_energy_remaining_pv_peek
sensor.ems_pv_discretionary_energy_remaining
```

## Load energy integrator migration (0.1.4)

Follow [the phase-specific procedure](energy-integrator-migration.md) for the two accumulated load energy sensors. The daily meters retain their identity and configuration; only their source references change. On an installation already using EMS 0.1.3, the phase-specific procedure replaces the initial cutover checklist above.

## Utility meter migration (0.1.5)

The 16 daily energy sensors and three tariff selectors are now native EMS. See [the phase-specific procedure](utility-meter-migration.md); it supersedes the earlier checklists for this upgrade. No pool or EVN entity is included in this handover.

## Yesterday load sensor migration (0.1.7)

Follow [the phase-specific procedure](yesterday-sensor-migration.md) before upgrading. Existing statistics helpers stay in YAML, with their two renamed yesterday-energy inputs updated. The new manual season selector is independent of all EMS control decisions.

## Statistics migration (0.1.8)

Follow [the phase-specific procedure](statistics-migration.md). Core Statistics reconstructs each buffer from Recorder history of the same source entity; no manual buffer seed or database edits. Verify actual source history and statistics continuity before moving on.

## Weighted estimate migration (0.1.9)

Follow [the phase-specific procedure](weighted-estimates-migration.md). Only two derived templates transfer ownership; the rolling statistics sources and charging formulas are unchanged.

## Financial sensor migration (0.1.10)

Follow [the phase-specific procedure](financial-sensors-migration.md). The three lifetime totals retain their existing entity IDs and their core IntegrationSensor restore payloads; the daily cost template requires one UI rename.

## Validation still required

Run Home Assistant startup, config flow, unload/reload, restoration, midnight reset, DST, external forecast input changes, missing/unavailable external state and inverter service-call tests on a non-production instance first. Confirm no double writes or history resets. A first install cannot restore an old PV window if the old entity is already removed: it seeds from current conditions; later restarts restore the native PV state. Pending trigger timers restart after a restart. The offpeak icon now follows its own state rather than the legacy mismatched icon reference. The native house-power unit is W rather than the legacy lowercase w, and discretionary forecast energy retains a measurement state class without the incompatible energy device class. All actual charge timing and formulas are otherwise retained as specified; exact runtime equivalence is not yet established.

# EMS 0.1.9 — P90 weighted estimate cutover

Scope: the two existing seven-day P90-named templates. The legacy formula
is `round(mean * 0.7 + maximum * 0.3, 2)`, in kWh. This is a weighted
heuristic, not a true 90th percentile. Both source fallbacks remain zero
when a source is absent or not numeric, as in the original templates.
No changes to the rolling statistics, daily meters, pool or EVN entities,
financial totals, season mode, charging schedules or forecast updates.

## Cutover

1. Confirm EMS 0.1.8 statistics are loaded and have valid history. Make a
   full backup including Recorder and .storage. Record both estimates,
   their four source values and the battery target. Test on a restored
   backup with inverter control isolated.
2. Rename the two existing template entities in Settings > Devices &
   services > Entities, adding EMS to the display names and ems_ to the
   object IDs. Do not delete the entries or modify their YAML unique IDs.

| Current entity ID | Native entity ID |
| --- | --- |
| `sensor.load_energy_non_pv_peek_pre_pv_7d_p90` | `sensor.ems_load_energy_non_pv_peek_pre_pv_7d_p90` |
| `sensor.essential_load_energy_pv_peek_7d_p90` | `sensor.ems_essential_load_energy_pv_peek_7d_p90` |

3. Install 0.1.9 without restarting. Remove only those two template
   definitions from the local compatibility YAML. The new compatibility
   file already includes the removal. Preserve unrelated local changes.
4. Update external dashboards or automations using the old IDs. Check
   configuration and restart once, outside tariff or charging transitions.
   Leave the existing EMS config entry and both legacy registry entries.
5. EMS verifies the unloaded YAML registry entries and transfers them
   in place. The estimates are computed from the four native statistics
   sources; no counter seed is necessary. Internal battery target and
   essential energy remaining references are updated in the integration.

## Verify

Compare the two estimates to the original formula with live mean and
maximum values; verify historical graphs and that no _2 entities exist.
Check battery target, essential energy remaining and discretionary PV
energy. Values can change temporarily during startup while inputs load
because the original zero fallbacks are unchanged. A full pre-cutover
backup is the safe rollback after ownership transfer. No database edits.

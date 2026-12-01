# EMS 0.1.8 — Rolling statistics sensor cutover

Scope: six existing 3-day and 7-day statistics sensors. The native implementation
uses Home Assistant's StatisticsSensor, with the same source entity IDs,
characteristics, age windows, unlimited sample count, precision 2,
keep_last_sample false and percentile default 50 (unused by mean and max).
The two P90 weighted estimates remain YAML templates with unchanged formulas.
No change to daily meters, pool or EVN entities, financial totals, season mode,
charging logic or forecast updates.

## Before upgrading

1. Confirm EMS 0.1.7 yesterday sensors have correct last_period values and
   their earlier histories remain visible. Confirm Recorder includes the
   three source entities and retains at least seven days of history.
2. Make a full backup including Recorder and .storage. Record all six
   current statistics values, age_coverage_ratio attributes and both P90
   estimates; test on a restored backup with inverter control isolated.
3. Rename the six existing Statistics entities in Settings > Devices &
   services > Entities. Add EMS to the display names and ems_ to object IDs.
   Do not delete the entries or modify their original YAML unique IDs.

| Current entity ID | New entity ID | Window / characteristic |
| --- | --- | --- |
| `sensor.load_energy_non_pv_peek_pre_pv_7d_max` | `sensor.ems_load_energy_non_pv_peek_pre_pv_7d_max` | 7 days / value_max |
| `sensor.load_energy_non_pv_peek_pre_pv_7d_mean` | `sensor.ems_load_energy_non_pv_peek_pre_pv_7d_mean` | 7 days / mean |
| `sensor.essential_load_energy_pv_peek_7d_max` | `sensor.ems_essential_load_energy_pv_peek_7d_max` | 7 days / value_max |
| `sensor.essential_load_energy_pv_peek_7d_mean` | `sensor.ems_essential_load_energy_pv_peek_7d_mean` | 7 days / mean |
| `sensor.load_energy_non_pv_peek_pre_pv_3d_max` | `sensor.ems_load_energy_non_pv_peek_pre_pv_3d_max` | 3 days / value_max |
| `sensor.load_energy_pv_peek_3d_mean` | `sensor.ems_load_energy_pv_peek_3d_mean` | 3 days / mean |

The 3-day PV mean sensor has the legacy unique ID
`load_energy_daily_pv_peek_3d_mean`, distinct from its usual entity ID.
Keep this unique ID in the old YAML until removing the definition; the native
handover explicitly recognizes it. If the actual entity ID differs from the
table, locate it by name/unique ID and rename that existing entity.

## Coordinated cutover

1. Install the 0.1.8 files without restarting.
2. Remove only the six `platform: statistics` definitions listed above.
3. Update the four source references in the two remaining P90 YAML templates
   to the corresponding new EMS statistics sensor IDs. Do not rename the
   P90 templates or change their 70% mean / 30% maximum formulas.
   The new compatibility YAML already contains these edits. Retain all other
   local configuration and external pool definitions.
4. Update external dashboards/automations referencing the six old sensor IDs.
   Complete renames and YAML replacement within a single maintenance interval,
   away from tariff or battery charging transitions. P90 templates may report
   transient partial or zero estimates during the interval and startup because
   their existing numeric fallbacks are unchanged.
5. Check configuration and restart once. Leave the existing EMS config entry
   and all six statistics registry entries in place.

## Verify

EMS checks the registry identities and YAML removal before the in-place
ownership transfer. Core Statistics queries the source entity's Recorder
history during startup and resumes listening for source updates.
The statistical outputs themselves do not need a restored counter value.
Historical continuity therefore depends on the earlier source ID renames
having preserved Recorder data, the Recorder filters, and retention.
Verify the actual historical graphs and source histories, then compare the
six values, age coverage and both P90 estimates with the pre-cutover values.
Rolling values may naturally change as samples expire or new ones arrive.
Do not reset or delete statistics. If the registry transfer has completed,
restore the full pre-cutover backup for rollback.

All six sensors remain separate, including the two 3-day sensors that the
current native calculations do not consume.

# EMS 0.1.7 — Yesterday load sensors and season mode

Scope: five previous-day load sensors. Daily meter behavior, statistics formulas
and windows, financial totals, pool and EVN meters, battery charging and
forecast updates remain unchanged.

## Before upgrading

1. Confirm the native daily meters are available and their last_period values
   are correct. Verify a tariff transition and midnight reset where possible.
2. Make a full Home Assistant backup, including Recorder and .storage.
   Test the cutover on a restored backup with inverter control isolated.
   Record the five previous-day states and six rolling statistics.
3. Rename the five existing template entities through Settings > Devices &
   services > Entities, changing their entity IDs and names (prefix EMS).
   Keep the YAML unique IDs unchanged; do not delete registry entries.

| Existing | Native EMS |
| --- | --- |
| `sensor.load_energy_yesterday_non_pv_offpeek` | `sensor.ems_load_energy_yesterday_non_pv_offpeek` |
| `sensor.load_energy_yesterday_non_pv_peek` | `sensor.ems_load_energy_yesterday_non_pv_peek` |
| `sensor.load_energy_yesterday_non_pv_peek_pre_pv` | `sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv` |
| `sensor.load_energy_yesterday_pv_peek` | `sensor.ems_load_energy_yesterday_pv_peek` |
| `sensor.essential_load_energy_yesterday_pv_peek` | `sensor.ems_essential_load_energy_yesterday_pv_peek` |

## Coordinated cutover

1. Install the 0.1.7 component files without restarting.
2. Remove only the five original yesterday-load template definitions from the
   local compatibility YAML. Do not remove the two pool yesterday templates.
   Use the new compatibility file if it matches your local configuration.
3. Change the source entity_id in the pre-PV 7d max, 7d mean and 3d max
   statistics definitions to `sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv`.
   Change the essential PV 7d max and mean source to
   `sensor.ems_essential_load_energy_yesterday_pv_peek`.
   Keep all statistics names, unique IDs, characteristics and max ages.
   The 3d PV mean already references the native daily meter and is unchanged.
4. Check configuration and restart once, outside tariff or charging transitions.
   Do not remove the existing EMS config entry or the renamed template registry
   entries. If using a dashboard or external automation, update its references.
5. The EMS setup checks that the legacy templates are unloaded and absent from
   merged YAML, then moves their registry entries to EMS in place. Unlike
   accumulated energy counters, these sensors derive their values directly from
   the current utility meter last_period attribute; no restore seed is needed.
   Missing or invalid source data is unavailable, not an artificial zero.

## Validate

Check all five new sensor states against their meter last_period attributes,
that no entity IDs have an _2 suffix, and that their earlier history is
available under the new entity IDs. Verify the rolling statistics still use
their historical samples and compare the resulting estimates. A restart can
introduce a sampling gap or a repeat of a valid value. Do not delete old
statistics or reset counters to resolve a conflict. After a successful
ownership transfer, a full pre-cutover backup is the safe rollback.

## Season mode

EMS exposes `select.ems_season_mode` (EMS Season Mode) with the choices
`Winter` and `Summer`, and the icon `mdi:home-thermometer`.
It defaults to Winter on first use (the first requested option) and restores
the last selected option on restart. Set the desired mode through the UI or
the `select.select_option` action. It has no effect on existing EMS logic.

If an external `input_select.ems_season_mode` already exists, record its
selection and manually select the same option on the native selector.
The domains are different; EMS does not delete the old helper or migrate its
history. Update external references and actions before removing that helper.

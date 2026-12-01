# EMS 0.1.10 — Financial sensor cutover

Migrate one daily monetary template and three lifetime monetary integrators.
The daily formula is unchanged: peak kWh × peak price + offpeak kWh ×
offpeak price, rounded to two decimals, with existing numeric zero fallbacks.
Its unit (€), monetary device class and total state class are unchanged.
Lifetime sensors reuse core IntegrationSensor, left method, precision 2,
hours, no unit prefix and no max sub-interval, deriving € from €/h.
No change to the external EVN meter, price helpers, tariff or charging logic.

## Before upgrading

1. Confirm EMS 0.1.9 is running. Make a full backup including Recorder and
   .storage, and test the upgrade on a restored backup with inverter control
   isolated. Record all four current values, units and history/statistic IDs.
2. Rename only `sensor.daily_grid_energy_cost` to
   `sensor.ems_daily_grid_energy_cost` (display name EMS Daily Grid Energy Cost).
   Do not delete the original template registry entry or change its YAML unique ID.
3. The lifetime sensors already have the desired entity IDs. Do not rename or
   delete them; do not correct the legacy savings unique-ID typo in YAML.

| Entity ID (unchanged) | Original YAML unique ID |
| --- | --- |
| sensor.ems_energy_savings_lifetime | ems_energy_savings_liefetime |
| sensor.ems_grid_cost_lifetime | ems_grid_cost_lifetime |
| sensor.ems_grid_reference_cost_lifetime | ems_grid_reference_cost_lifetime |

## Coordinated cutover

1. Install EMS 0.1.10 without restarting.
2. Replace the compatibility YAML with the new file, retaining any unrelated
   local changes. Only the daily cost template and three lifetime integrators
   are removed. Recorder, capacity helpers and pool definitions remain.
3. Update external references to the renamed daily cost sensor.
4. Check configuration and restart once outside charging/tariff transitions.
   Leave the existing EMS config entry and original four registry entries.
5. The migration verifies the exact legacy identities, YAML removal and
   finite monetary restore values, source entity and € unit for all three
   lifetime counters before changing ownership. It does not initialize a
   partially missing set. Core restores its stored totals unchanged; the
   daily template recalculates from EVN meter values and prices.

## Verify

Compare the three lifetime totals with their values before the restart,
allowing for subsequent normal integration. Check that their units are €
and the earlier histories remain visible. Check daily cost against the
formula and verify its original history under the renamed entity ID.
Do not reset or calibrate counters to fix a migration error. If setup
rejects saved state, inspect the stored data before any registry changes.
A full pre-cutover backup is the safe rollback after ownership transfer.

The original numeric zero fallbacks are retained. The daily cost may
temporarily differ during startup if external meter readings are not yet
available; integration across downtime is not reconstructed. Actual
Home Assistant runtime restoration and Recorder continuity must be verified.

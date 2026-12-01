# EMS 0.1.4 — Load energy integrator cutover

Scope: two accumulated load-energy sensors. All utility meters, statistics,
financial integrators, controller actions, and external EVN meter remain unchanged.

## Before installing 0.1.4 (existing installation)

1. Back up the entire Home Assistant installation, including Recorder and
   .storage. Test on a restored backup with inverter control isolated.
2. While the YAML integrators still run, rename their entity IDs and names
   in Settings > Devices & services > Entities:
   - `sensor.essential_load_energy` → `sensor.ems_essential_load_energy`
     (EMS Essential Load Energy).
   - `sensor.non_essential_load_energy` → `sensor.ems_non_essential_load_energy`
     (EMS Non-Essential Load Energy).
   Keep the YAML unique IDs `essential_load_energy` and
   `non_essential_load_energy` unchanged. The entity registry entries must
   remain intact. Check history and Developer tools > Statistics for the
   renamed IDs.
3. Update the source references of the corresponding essential and non-essential
   daily utility meters to the new IDs; restart and verify accumulation.
4. Record the two cumulative kWh values, all ten dependent daily tariff meter
   values, their last_period attributes, and active tariff selectors. Check
   that the integrators have valid kWh states. Avoid midnight, tariff changes
   and charging transitions during the cutover.

## Cutover

1. Install the 0.1.4 component files but do not restart yet.
2. Remove only the two old `platform: integration` definitions for
   `essential_load_energy` and `non_essential_load_energy` from the local
   compatibility YAML (or use the revised repository file if there are no
   local changes). Keep the source references from step 3. Do not delete or
   rename the entities in the registry. Do not delete Recorder statistics.
3. Run Home Assistant's configuration check and restart once, cleanly.
   Leave the existing EMS config entry in place.
4. EMS verifies the expected legacy platform/unique IDs, that the entities
   are unloaded and not configured in merged YAML, that the new EMS identities
   are free, and that both core restore payloads contain valid kWh totals.
   It then uses Home Assistant's registry platform migration API to move the
   existing entries to EMS. The entity IDs and registry UUIDs remain unchanged.
   Core IntegrationSensor restores the existing totals and uses the same
   trapezoidal integration, three decimal places, kW-to-kWh scaling from W,
   and one-minute max sub-interval. New installations without legacy entries
   use the ordinary core integrator initialization. Do not treat a deleted
   legacy registry entry as a new installation.

## Validation

- Confirm both entities are owned by EMS, with the exact IDs and no _2 suffix.
- Check their unit is kWh and state class is total, as before. Confirm the
  initial total is consistent with the final pre-restart reading; no reset
  to zero or unexpected jump. A short measurement gap during downtime is
  possible, as with the original integration sensors.
- Confirm old history and long-term statistics remain available under the
  same renamed statistic IDs. Do not use any delete-statistics action.
- Confirm the ten dependent utility meter totals, last_period attributes
  and active tariff are consistent across cutover, then observe accumulation,
  a second restart and the next midnight reset.
- Verify EMS charging and tariff activity remains normal.

If setup reports missing restore data, a YAML conflict or an unexpected registry
identity, do not delete the entries to bypass the check. If ownership has not
yet transferred, restore the previous component and YAML and restart cleanly.
After ownership transfers, restoring the complete pre-cutover backup (including
the registry and Recorder) is the safe rollback. Do not remove EMS or just
restore the old YAML after a successful transfer: those actions could create
different registry identities and lose continuity.

The core platform-transfer and integral implementation are reused rather than
reimplemented. They are Home Assistant implementation APIs; compatibility and
the real Recorder/restore cutover must be tested on the installed HA version.

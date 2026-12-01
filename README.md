# gg-ems — Energy Management System

A native Home Assistant custom integration (domain `ems`) for optimizing grid and solar energy usage with predictive battery charging, Bulgarian peak/off-peak tariffs, consumption accounting and financial reporting.

Version 0.1.0 is the initial migration of the working legacy implementation. It uses the existing ss MQTT and Solcast entities. It is **not yet a standalone installation**: the historical compatibility package is intentionally required to preserve existing utility meters, integrated totals and statistical history.

## Installation

Read [the migration checklist](docs/migration.md) before enabling EMS. This integration writes to your inverter. Do not run its four control automations and the legacy equivalents simultaneously. EMS reads forecast sensor values but does not request forecast updates. Users manage Solcast updates externally using their preferred schedule or automation.

Install `custom_components/ems` in the Home Assistant configuration directory, or add this repository in HACS as an Integration custom repository when the branch/version is available. Restart Home Assistant to load the custom integration, then add EMS in Settings > Devices & services. There is no entity mapping configuration in this version.

- [Historical-data exceptions and migration checklist](docs/migration.md)
- [EMS 0.1.4 load energy integrator handover](docs/energy-integrator-migration.md)
- [EMS 0.1.5 utility meter handover](docs/utility-meter-migration.md)
- [EMS 0.1.7 yesterday sensors and season mode](docs/yesterday-sensor-migration.md)
- [EMS 0.1.8 rolling statistics handover](docs/statistics-migration.md)
- [EMS 0.1.9 weighted estimate handover](docs/weighted-estimates-migration.md)
- [EMS 0.1.10 financial sensor handover](docs/financial-sensors-migration.md)
- [Deferred configuration and legacy behavior](docs/deferred-configuration.md)
- [Legacy source](legacy/)

The existing legacy files are retained unchanged. The first release requires validation against the running installation before replacing its controls.

## EMS activity and troubleshooting

Open Home Assistant **Activity** and filter by **EMS Activity** (`sensor.ems_activity`).
The sensor is a stable timeline anchor, not a battery state sensor. Its state is
`Ready`; the timestamped messages are in Activity. For a dedicated dashboard
timeline, add an Activity card with:

```yaml
type: logbook
title: EMS Activity
entities:
  - sensor.ems_activity
hours_to_show: 168
```

Activity records significant completed service requests (EVN and PV tariff,
grid charging permission, smart charging mode and target SOC), controller
activation and failed automations. Repeated identical tariff, permission, mode
and target decisions are suppressed in the timeline until the requested value
changes or the controller is recreated. Each failure is retained individually.
A completed service request does not confirm that the inverter physically
started/stopped charging. Verify actual equipment state separately.

Activity requires Home Assistant Activity/Logbook and Recorder to be enabled,
with `sensor.ems_activity` included in their filters. Retention is managed by
Recorder. No separate database is created.

For detailed troubleshooting, enable debug logging for EMS from its integration
menu or configure `custom_components.ems` at DEBUG level in Home Assistant's
logger. The logs show triggers, decisions, service parameters, completed
service calls, skipped tasks and failures with tracebacks. The remaining
control schedules, calculations and service calls are unchanged.

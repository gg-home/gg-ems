# gg-ems — Energy Management System

A native Home Assistant custom integration (domain `ems`) for optimizing grid
and solar energy usage with predictive battery charging, Bulgarian peak/off-peak
tariffs, consumption accounting and financial reporting.

EMS owns its calculation sensors, energy integrators, daily meters, rolling
statistics, financial counters and season selector. It uses Home Assistant's
existing Recorder and entity restoration mechanisms.

## Installation

Install `custom_components/ems` in the Home Assistant configuration directory,
or add this repository in HACS as an Integration custom repository. Restart
Home Assistant, then add EMS in Settings > Devices & services.

Read [the current configuration requirements](docs/configuration.md) before
enabling EMS. Most external entity IDs and operating parameters are fixed; the
peak and off-peak price entities are selected during setup and can be changed
from the integration's Configure menu.
EMS writes to your inverter and tariff selectors; do not run another
controller for the same equipment. Forecast updates are managed externally.

For an existing native EMS installation, update the integration files and restart.
Keep the existing EMS configuration entry and entities, and back up Recorder
and Home Assistant configuration before upgrading. No sensor YAML package
or entity ownership transfer is required for native EMS entities.

- [Configuration and external dependencies](docs/configuration.md)
- [Entity naming upgrade (0.2.1)](docs/naming-upgrade.md)
- [Operating parameters and deferred configuration](docs/deferred-configuration.md)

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
service calls, skipped tasks and failures with tracebacks. Control schedules, calculations and service calls are logged at the appropriate levels.

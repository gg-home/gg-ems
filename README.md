# gg-ems — Energy Management System

A native Home Assistant custom integration (domain `ems`) for optimizing grid and solar energy usage with predictive battery charging, Bulgarian peak/off-peak tariffs, consumption accounting and financial reporting.

Version 0.1.0 is the initial migration of the working legacy implementation. It uses the existing ss MQTT and Solcast entities. It is **not yet a standalone installation**: the historical compatibility package is intentionally required to preserve existing utility meters, integrated totals and statistical history.

## Installation

Read [the migration checklist](docs/migration.md) before enabling EMS. This integration writes to your inverter. Do not run its five control automations and the legacy equivalents simultaneously.

Install `custom_components/ems` in the Home Assistant configuration directory, or add this repository in HACS as an Integration custom repository when the branch/version is available. Restart Home Assistant to load the custom integration, then add EMS in Settings > Devices & services. There is no entity mapping configuration in this version.

- [Historical-data exceptions and migration checklist](docs/migration.md)
- [Deferred configuration and legacy behavior](docs/deferred-configuration.md)
- [Legacy source](legacy/)

The existing legacy files are retained unchanged. The first release requires validation against the running installation before replacing its controls.

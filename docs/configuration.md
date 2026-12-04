# EMS configuration

EMS uses fixed entity IDs for its external equipment and energy inputs. The
peak and off-peak electricity price entities are selected in the EMS setup flow
and can be changed later from the integration's **Configure** menu. Do not define
the native EMS sensors or tariff selectors in YAML.

## Battery settings

The following two input numbers are still required. If already configured,
keep the existing helpers and their IDs rather than recreating them. For a
new installation, define them in a Home Assistant package or configuration:

```yaml
input_number:
  ems_battery_total_capacity_kwh:
    name: EMS Battery Total Capacity
    min: 1
    max: 100
    mode: box
    step: 0.01
    unit_of_measurement: kWh
    initial: 32.34

  ems_battery_empty_percentage:
    name: EMS Battery Empty Percentage
    min: 0
    max: 50
    mode: box
    step: 1
    unit_of_measurement: "%"
    initial: 15
```

## External entities

| Purpose | Entity IDs |
| --- | --- |
| Battery SOC and power | `sensor.ss_battery_soc`, `sensor.ss_battery_power` |
| PV production | `sensor.ss_pv_power`, `sensor.ss_day_pv_energy` |
| Grid and load power | `sensor.ss_grid_ct_power`, `sensor.ss_load_power` |
| Total load energy | `sensor.ss_total_load_energy` |
| Non-essential load | `sensor.non_essentials_power` |
| Grid charging permission | `switch.ss_grid_charge_enabled` |
| Inverter program 1 | `select.ss_prog1_charge`, `number.ss_prog1_capacity` |
| Tariff selector | `select.daily_energy_evn` |
| Daily grid energy by tariff | `sensor.daily_energy_evn_peak`, `sensor.daily_energy_evn_offpeak` |
| Tariff prices | Selected during EMS setup; numeric sensor or input number, in €/kWh |
| Forecast | `sensor.solcast_pv_forecast_forecast_today`, `sensor.solcast_pv_forecast_forecast_remaining_today` |
| Sun position | `sun.sun` |
| Excluded daily energy | `sensor.ecodan_heatpump_cooling_energy_consumption_yesterday`, `sensor.yard0_pool_heatpump_energy_yesterday`, `sensor.yard1_pool_pump_energy_yesterday` |

The inverter program selector must support `Allow Grid` and
`No Grid or Gen`. The external EVN selector must support `peak` and
`offpeak`. Additional compatible tariff selectors may carry the
`has_pv_tariffs` label. Pool energy meters, the EVN utility meter,
selected tariff price entities and forecast update automations are external to
EMS. EMS reads the selected peak and off-peak prices for live cost rates, daily
cost and lifetime accounting. Changing the selected entities reloads EMS
without a Home Assistant restart.

## Recorder and local configuration

Keep Recorder enabled and retain at least seven days of source sensor
history for rolling statistics. Recorder retention and commit interval
are global Home Assistant settings, not EMS settings. Existing installations
should preserve their current retention and filters.

If the battery helpers, external pool definitions or Recorder settings
are currently grouped in a local YAML package, leave that package enabled
until those definitions are relocated. Removing a repository file does not
remove or replace the configuration on a running Home Assistant installation.
Do not load duplicate definitions or delete existing entities.

## Operation

The native season selector is `select.ems_season_mode`. It restores the
last chosen season and does not currently control any calculations.
See [operating parameters](deferred-configuration.md) for current defaults.

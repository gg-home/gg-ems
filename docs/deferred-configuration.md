# Operating parameters and deferred configuration

Current operating settings and open configuration decisions. Changes to behavior require separate approval.

| Parameter | Initial value / behavior |
| --- | --- |
| Target SOC for night calculation | 90% fallback; do not read batt_target_soc yet |
| Target SOC for battery energy needed today | 100% fallback (separate daytime target) |
| Minimum SOC | 15% fallback |
| Solar forecast factor | 1.0 fallback |
| Total capacity | EMS numeric setting, 1–100 kWh, step 0.01; existing value migrated |
| Empty percentage | EMS numeric setting, 0–50%, step 1; existing value migrated |
| Required night energy capacity | Fixed 27.49 kWh, independent of configurable capacity |
| **Charging efficiency** | **0.92 (92%); origin unknown and unverified. Must be explicitly reviewed before making configurable or changing.** |
| Maximum charging power | 5 kW |
| Grid tariff windows | Local winter 22:00–06:00, DST 23:00–07:00 |
| Smart-charge window / interval | 00:00–06:00, every 30 minutes |
| PV thresholds | >1000 W, <800 W |
| PV power trigger duration | 5 minutes |
| Sun elevation / azimuth | >=10°, 100°–270° |
| Sun trigger duration | 2 minutes |
| Historical estimate | 0.7 mean + 0.3 max (not a true P90); 7 days |
| Other statistics | 3 days |
| Integration intervals and methods | Essential/non-essential trapezoidal, 1-minute max sub-interval; cost integrators left |
| Daily energy meter cycle | Daily; five stable tariff options |
| Recorder | Existing 7300 days, commit interval 5 seconds; not configured by native code |
| PV tariff pre-PV definition | Non-PV peak with azimuth <180° |
| Prices | Read existing input_number.energy_price_peak and input_number.energy_price_offpeak; 0 fallback as before |
| External entities/services | Exact current IDs in source and configuration documentation, including Solcast, ss MQTT, cooling/pool energy, nonessential power, EVN meters, has_pv_tariffs, and inverter controls |

## Explicit decisions

- The manual season mode has Winter and Summer options; it is restored on restart and does not change control logic.
- Inverter terminates charging at the written target SOC; no extra SOC condition.
- Grid charging switch is switch.ss_grid_charge_enabled; only on during offpeak, off for unknown/unavailable/off.
- Retain the fixed midnight–06:00 program 1 control window and signed grid cost; no export policy.
- No discretionary load control yet.
- Solcast forecast updates are managed externally by the user; EMS only consumes forecast sensor values.
- Retain the original SOC arithmetic and conditional order, including the usable-capacity interpretation and possible out-of-range result. These are not approved for modification.
- Native rolling statistics use Recorder history; P90 estimates retain their weighted formulas.
- Existing outage notification remains outside the native component; thermostat sync is unrelated.

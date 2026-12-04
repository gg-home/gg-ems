# EMS device organization

EMS creates six Home Assistant service devices. They represent software
responsibilities and do not claim to be physical hardware. Entity IDs and
unique IDs remain unchanged when entities are associated with these devices.

| Device | Responsibility | Entities |
| --- | --- | --- |
| EMS Controller | Season selection and activity | Season Mode (configuration); Activity (diagnostic) |
| EMS Battery | Capacity and charging strategy | Usable capacity, night-charge target, required energy and hours, energy needed today |
| EMS Solar | Solar production and availability | PV Hours Window, PV Energy Daily, surplus and available-load power, discretionary energy remaining |
| EMS Grid | Grid tariff period | Grid Offpeak Window |
| EMS Consumption | House and classified load energy, meters, historical readings and estimates | House/essential power, energy integrators, daily meters, yesterday sensors, P90 estimates, tariff selectors, rolling statistics, excluded energy |
| EMS Economics | Grid costs and savings | Daily and lifetime costs, reference costs, cost rates and savings rate |

The three load-energy tariff selectors and Season Mode use Home Assistant's
configuration entity category. Activity, Excluded Energy Yesterday, and the
six rolling mean/maximum statistics use the diagnostic category. Other entities
remain regular entities.

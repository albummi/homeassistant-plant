# Adaptive watering · fork changes 2026-12-25

## Install or upgrade

Back up Home Assistant including .storage. From the reviewed fork revision copy
custom_components/plant into config/custom_components/plant, replacing the whole
directory while HA is stopped. Restart and add Plant Monitor, or keep existing
entries. Do not install two copies of the plant domain. For a released fork version
use HACS → Custom repositories → albummi/homeassistant-plant → Integration.
HACS may otherwise overwrite a manual test installation on update.

Under Settings → Devices & services → Plant Monitor → Configure → Water budget
choose a mode. Off preserves existing behavior. Sensor requires a healthy moisture
reading for check status. Virtual estimates checks without a probe. Hybrid also
learns from probe trends. In every mode a healthy moisture reading takes priority
for check status against the plant's existing minimum. Measured forecasts remain
on the existing next watering entity. The new percentage always describes a model.

Set pot volume in litres (tank volume for reservoir), available capacity in ml/l
or zero for the preset, nominal demand in ml/day, plant size relative to that
baseline and current seasonal growth multiplier. Revisit growth each season.
Changing medium or effective capacity starts a fresh budget. Use Replace sensor
to select room temperature, humidity and illuminance. External VPD in kPa and
light in lux, PPFD or daily DLI can override those inputs. Use independent sources.
Shared room sensors are fine. Do not use templates derived from this plant.
CO₂ is context only. Fertilizing keeps its existing EC and interval logic.

## First refill and subsequent care

Check the substrate manually. After a full refill use Developer tools → Actions
→ plant.mark_cared with care water and no amount. This establishes 100%.
A partial amount alone cannot establish an unknown starting level.
Later enter the amount actually added and optional condition before watering.

```yaml
action: plant.mark_cared
target:
  entity_id: plant.aloe
data:
  care: water
  water_ml: 75
  feedback: optimal
```

Care history and list completions continue to work. A live watering report without
volume assumes full refill, including detected watering and completed reminders.
Past dates only affect care history. Repeated reports within five minutes count
once in the budget. Combine split pours before reporting. Storage is written
after five seconds and on unload. Abrupt power loss can lose recent changes.
Replayed restored entity states do not trigger refills.

## How to interpret the estimate

| Medium | Available ml/l | Check at % | Demand multiplier |
|---|---:|---:|---:|
| Soil | 200 | 25 | 1 |
| Cactus | 100 | 5 | 0.45 |
| Orchid | 120 | 15 | 1.15 |
| Mineral / PON | 180 | 20 | 0.9 |
| LECA | 90 | 30 | 0.85 |
| Reservoir | 1000 | 10 | 1 |

These are adjustable starting assumptions, not validated crop coefficients.
Use the reservoir profile for a separate accessible tank. No drainage or root
disease model is included. Every 15 minutes the local model multiplies demand
by size, growth, medium, VPD clipped to 0.1–3 kPa and a light factor rising
linearly from 0.25 at night to 1.75 at 20,000 lx. VPD uses air temperature and RH
if unavailable. PPFD uses 0.0185 µmol/m²/s per lux. DLI must be a full-day total
and represents mean light, so loses day/night variation. Prefer live lux or PPFD.
Trapezoidal integration caps the reserve at empty/full. Forecasts extrapolate
a smoothed rate over about a day and stop beyond 365 days. Missing light or VPD
inputs, observations older than two hours or longer downtime suspend forecasts.
Check manually and log a new full refill after a gap.

After initial watering, too_dry raises demand 10%, still_wet lowers it 10%.
Optimal can compare measured input against modeled usage after at least 10% of
capacity was used, changing demand by at most 10%. Hybrid uses six-hour declines
up to 12 percentage points, increasing demand 3% above four points or decreasing
it 2% for smaller declines. No conversion of probe percentages to ml. Total
learning is limited to 0.5–2×. Confidence remains low until feedback, an anchored
balance and continuous inputs are available. Even medium confidence requires
inspection. Suggested ml is only the modeled deficit when an estimated check is
due. No pump control. Enable care tasks and forecast lead days for reminders.

## Dashboard reproduction and Node-RED

After setup locate the Estimated reserve entity on the plant device. Substitute
both actual entity IDs below in a manual dashboard card. The bundled Flower Card
keeps measured fields. The adjacent row displays the estimate independently.

```yaml
type: vertical-stack
cards:
  - type: custom:flower-card
    entity: plant.aloe
  - type: entities
    entities:
      - entity: sensor.aloe_estimated_reserve
      - type: attribute
        entity: sensor.aloe_estimated_reserve
        attribute: check
        name: Watering check
      - type: attribute
        entity: sensor.aloe_estimated_reserve
        attribute: confidence
        name: Estimate confidence
```

Log a refill, verify the reserve becomes 100% without changing soil moisture,
then inspect attributes in Developer tools. In Node-RED use an events-state
node for that entity and read data.new_state.attributes.check, source,
reserve_source, days, next_check, estimated_ml, consumption_ml_day and suggested_ml.
Notify for check, inspect manually for unknown. Do not automate watering.

To roll back select Off, remove the extra dashboard rows, restore the previous
component directory and restart. Restore the backup for exact prior settings,
history and storage. No migration of plant IDs or care lists is required.

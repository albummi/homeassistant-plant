# Adaptive watering · fork changes 2026-12-26

## Install or upgrade

The initial test candidate identifies itself as version `2026.12.3b1`. No
release or tag is required for the manual test installation described below.
Back up Home Assistant including .storage. From the reviewed fork revision copy
custom_components/plant into config/custom_components/plant, replacing the whole
directory while HA is stopped. Restart and add Plant Monitor, or keep existing
entries. Do not install two copies of the plant domain. For a released fork version
use HACS → Custom repositories → albummi/homeassistant-plant → Integration.
HACS may otherwise overwrite a manual test installation on update.

Under Settings → Devices & services → Plant Monitor → Configure → Water budget
choose a mode. Off preserves existing behavior. Sensor requires a healthy moisture
reading for check status. Virtual estimates checks without a probe. Hybrid also
learns from probe trends. A healthy moisture reading takes priority for soil
checks against the plant's existing minimum. In virtual or hybrid LECA and
reservoir profiles, the adaptive check concerns usable tank water and must
remain based on the separate tank estimate: even wet substrate can coexist
with an empty reservoir. The original measured soil reading and its warnings
remain unchanged. Sensor-only mode reports the soil check. Measured forecasts
remain on the existing next watering entity. The new percentage always describes
a model.

Set pot volume in litres (tank volume for reservoir), available capacity in ml/l
or zero for the preset, nominal demand in ml/day, plant size relative to that
baseline and current seasonal growth multiplier. Automatic season is optional. It multiplies the growth setting by a smooth
annual cycle based on Home Assistant's local date and latitude. The June peak
in the north becomes a trough in the south. The amplitude grows from zero
at the equator to 20% at 50° latitude, then stays capped. This heuristic
cannot detect dormancy. Leave it off under year-round grow lights or when
measured light already captures all variation.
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
For LECA and reservoir profiles use plant.mark_cared explicitly. A wetter
probe or a completed task does not prove that the reservoir was filled, so
those events lower confidence and suspend forecasts until a full refill.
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
For LECA or reservoir use measured tank volume in ml and specify the volume
below the wick or intake. The explicit tank replaces the pot-based estimate.
A 600 ml tank with 100 ml inaccessible holds 500 usable ml. LECA checks at
30% of those 500 ml (150 usable or 250 total). A separate reservoir checks
at 10% (50 usable or 150 total). Override the check percentage per plant.
The deficit is capped by usable capacity. This assumes the inaccessible
water remains present. After draining the system, restore that water before
logging the usable refill. Neither model measures actual tank level. No drainage or root
disease model is included. Every 15 minutes the local model multiplies demand
by size, growth, medium, VPD clipped to 0.1–3 kPa and a light factor rising
linearly from 0.25 at night to 1.75 at 20,000 lx. VPD uses air temperature and RH
if unavailable. PPFD uses 0.0185 µmol/m²/s per lux. DLI must be a full-day total
and represents mean light, so loses day/night variation. Prefer live lux or PPFD.
Trapezoidal integration caps the reserve at empty/full. Forecasts extrapolate
a smoothed rate over about a day and stop beyond 365 days. Missing light or VPD
inputs, observations older than two hours or longer downtime suspend forecasts.
Check manually and log a new full refill after a gap.

After at least 5% of modeled capacity has been consumed in an uninterrupted
cycle, too_dry raises demand 10% and still_wet lowers it 10%. An optimal
refill can compare measured input against modeled usage after at least 10%
consumption from full, changing demand by at most 10%. Avoid using a partial
pour as evidence of a complete refill. Hybrid compares at least four readings
over six hours with the configured reference decline (default four percentage
points). A deviation above 20% adjusts demand by 3% at most once per day.
Refills, gaps, discontinuities and changes of probe reset the window.
LECA and reservoir do not infer tank volume or drawdown from a substrate probe.
Learning stays within the configured range (default 0.5–2×). Feedback is still
needed for a suggested volume. Even medium confidence requires manual inspection.
Care tasks with a positive lead time can receive a reminder if no interval is set.

## Flower Card and Node-RED

Use the bundled Flower Card and select the plant as usual. Reload the browser
after upgrading. The opt-in plant links its estimated_reserve_entity in state
attributes. The card displays the separate reserve below the existing measured
fields, including the source of the check and confidence of the estimate.
Log a full refill via plant.mark_cared. Check that the reserve changes to 100%
without changing measured moisture. Switch Water budget off and the section
disappears. A separately installed upstream card will not contain this extension.

![German reserve section rendered with fixture states](adaptive-card-de.png)

This image comes from a Chromium fixture with synthetic Home Assistant states.
To reproduce with Node, Playwright and Chromium installed run
`node scripts/check_adaptive_card.cjs /tmp/adaptive.png` in the repository.
Set CHROMIUM to the browser executable if needed. The test loads the actual bundled
card and exercises German, English, unknown values and opt-out. Reapply the
adaptive section when replacing the upstream bundle.

For Node-RED use an events-state node for the Estimated reserve sensor and read
data.new_state.attributes.check, source, reserve_source, days, next_check,
estimated_ml, estimated_tank_ml, consumption_ml_day and suggested_ml.
The season_factor, learning_factor, check_percent, uncertain and usable_capacity_ml
attributes expose the active model parameters.
Notify for check, inspect manually for unknown. Do not automate watering.

To roll back select Off, remove the extra dashboard rows, restore the previous
component directory and restart. Restore the backup for exact prior settings,
history and storage. No migration of plant IDs or care lists is required.

# Plant Monitor Adaptive — development instructions

## Mission
Extend Olen/homeassistant-plant with local, climate-based watering estimates for indoor plants, including plants without dedicated sensors. This is a GPL-3.0 fork; retain the upstream license, attribution and notices, and mark modifications with dates. Work only in this fork. Preserve the plant domain, existing entity IDs, existing config entries, Flower Card, care services and default behavior. Do not send upstream PRs or publish releases without separate approval.

## Product requirements
1. Per-plant opt-in sensor, virtual and hybrid modes. Real moisture readings remain authoritative when healthy. Estimated reserve must never masquerade as measured soil moisture; expose provenance and confidence.
2. Reuse existing temperature, humidity, illuminance/PPFD, DLI, VPD and optional CO2 sensors. Offer Home Assistant area-based sensor suggestions in config/options flows, with manual override and shared room sensors. Avoid circular references and ambiguous automatic assignments.
3. Implement bounded, time-integrated water balance using climate (VPD, light exposure), configurable baseline plant water demand, plant/pot size, substrate water capacity and seasonal growth adjustment. Separate soil, cactus, orchid, mineral/PON, LECA/hydroculture and reservoir models with appropriate refill thresholds. CO2 is contextual only unless a validated model supports it. OpenPlantBook limits are not quantitative consumption coefficients. Document heuristics and avoid false precision.
4. Reuse existing plant.mark_cared watering events; optional actual water quantity and feedback (too dry/optimal/still wet) calibrate bounded consumption factors. Avoid duplicate counting or restored events appearing new; handle backdated events conservatively. Persist across restart/reload, handle stale/missing sensor data, units, invalid input, downtime and uncertainty; no fabricated readings. Hybrid calibration from valid sensor trends with configured bounds; do not assume arbitrary moisture percentages equal ml.
5. Expose estimated reserve %, optional volume/consumption ml, next watering timestamp/days, suggested quantity only when calibrated, watering check status, confidence and source. Integrate with existing care history/to-do and Flower Card, avoiding duplicate tasks. No automatic watering actuator control. Retain existing EC/time-based fertilizer guidance and distinguish estimates from measurement; no unvalidated nutrient diagnosis.
6. UI configuration/options without YAML; German and English translations; stable entity IDs; Node-RED usable entities; local-only runtime; HACS compatibility. Document migration, configuration, examples, limitations and rollback.

## Engineering and acceptance
- Inspect upstream architecture, tests and repository conventions first. Use small coherent feature branches and PRs against fork main. Do not self-merge.
- Add unit tests for climate sensitivity, night, saturation, bounded calibration, water balance, persistence, invalid/stale data, unit conversion, mode switching, sensor authority, duplicate/backdated care events and reservoir behavior.
- Add HA integration tests covering setup, options, unload/reload, restart and existing entries. Run upstream tests, lint and HACS checks. Ensure CI runs against exact current PR head; report actual results, never invent successful runs.
- Provide UI screenshots or reproducible evidence for configuration and Flower Card; clearly mark any unavailable real HA test.
- Maintain CHANGELOG (using upstream convention) and STATUS.md with implemented requirements, exact test commands/results, known limitations and remaining work. Include final install and upgrade instructions.
- PR description must link to this specification, enumerate changes and tests, and disclose gaps. Do not mark complete before all acceptance criteria and independent review. Resolve review findings and re-run tests on the corrected head.
- Do not use paid cloud services, add unnecessary dependencies, circumvent branch protection, or expose secrets. No automatic release or upstream modifications.

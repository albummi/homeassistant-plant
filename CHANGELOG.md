# What's Changed

## Unreleased · Adaptive fork 2026.12.3b1 · 2026-12-26

* Keep LECA/reservoir refill checks independent of root-zone moisture in virtual/hybrid mode; add regression tests. Distinguish the beta manifest version from upstream.

* 2026-12-26 · Clear old automatic suggestions on a room change and block plant sensor loops.
* Suggest shared room climate sensors during setup and replacement. Review before saving.
* Add optional sensor, virtual and hybrid watering checks with separate estimated reserve, local storage, climate inputs and six media profiles.
* Accept optional water quantity and feedback on plant.mark_cared. Reuse care reminders and keep scheduled watering intervals.
* 2026-12-26 · Add automatic seasonal adjustment and configurable learning bounds. Reject noisy calibration windows. Model accessible tank volume separately for hydroculture.
* 2026-12-26 · Show reserve, confidence and check source in the bundled Flower Card. Extend HA tests for restart, list completion, sensor selection and hydro options.

# Plant Monitor Adaptive

## 2026-12-25 · Area suggestions

Both sensor forms offer optional room suggestions for ambient temperature, humidity,
light and CO₂. Manual assignments survive. Soil probes, hidden/disabled entities,
plant outputs and ambiguous matches are excluded. Existing entries need no migration.

To reproduce in HA, put one humidity sensor in an area. Pick that area under Add Plant
→ Sensors and submit. Check the prefilled field, override it and submit again. Repeat
under Configure → Replace sensor on a second plant. Add a second humidity sensor and
verify an empty field stays empty. No live UI or hardware verification yet.

Python 3.14, HA 2026.10.4. Initial pytest fixture failed with habluetooth 10.0.1.
Used uv pip install habluetooth==7.1.2 per HA package_constraints.txt.
- pytest -q --tb=short — 714 passed, 1 skipped.
- black . --check --fast and ruff check . passed.
- HA 2026.12 requires registered areas. The test now creates Office in the HA registry before assigning entities.
- Remote lint and hassfest passed. HA latest and beta had the same Bluetooth fixture error. Re-run all jobs using HA package constraints.
- 2026-12-26 recheck: topics restored. All six GitHub checks including HACS passed on aba11c7 (PR 1) and 316def4 (PR 2).
- Review found stale room suggestions after switching areas and potential plant output loops. Replaced automatic fills, retained manual edits and rejected plant entities in both forms.
- pytest tests/test_config_flow.py tests/test_room.py -q --tb=short passed 63 tests on HA 2026.10.4. Setup and options tests exercise device area inheritance, switching, overrides and loop rejection. Independent review remains required.
- Full PR 1 run on 0d19de2 with pytest -q -rs --tb=short: 716 passed, 1 skipped (HA 2026.11+). gh pr checks 1 confirmed HACS, lint, hassfest and all three HA jobs passed.

## 2026-12-25 · Local water budget

Based on the area branch (PR #1). Both PRs target main. Review the shared
commit once. No merge or release performed.

- balance.py integrates bounded demand and learns from measured trends and
  feedback. adaptive.py samples external inputs, publishes the separate sensor
  and restores the local Store. No actuator service or new dependency.
- Options, sensors and care action labels in English and German. The existing
  event path also covers list completions. Backdated reports affect history only.
  An unscheduled plant without a probe can receive a check reminder. Existing
  watering intervals take precedence. No changes to fertilizer or nutrient logic.
- See [setup, upgrade, dashboard reproduction and rollback](docs/adaptive.md).
  The initial dashboard example used a separate attribute row.
  Superseded by the integrated display below.
- Tests use HA fixtures on Python 3.14 and HA 2026.10.4 with habluetooth 7.1.2.
  pytest -q --tb=short passed 721 tests with one skip before the reminder fix.
  pytest tests/test_care.py::test_adaptive_prediction_without_probe -q --tb=short
  passed after fixing the probe-only guard.
- Limits: heuristic parameters require field validation. No real device, browser
  or full HA process restart verified. Unload and setup exercise stored state.
  A five-minute debounce cannot distinguish separate pours from retries.
  No independent review yet. Keep as draft.
- Initial local pytest -q -rs --tb=short on the corrected code: 722 passed,
  1 skipped (tests/test_entity_id_change.py:41 requires HA 2026.11+).
  black . --check --fast and ruff check . passed. git diff --check clean.
- HA 2026.12.3 and beta flagged Reserve during the in-place rename check.
  Added the HA callback and enabled the optional entity in the hook test.
  pytest tests/test_room.py tests/test_entity_id_change.py tests/test_budget.py -q --tb=short
  passed 12 tests with the same version skip locally. CI reruns on push.

## 2026-12-26 · AGENTS.md acceptance review

Both PRs target the fork's main branch. PR 2 carries the room changes from PR 1.
No merge, release, domain change, new runtime package or cloud service. Existing
entries default to off. Follow [installation, upgrade and rollback](docs/adaptive.md).

| Requirement | Evidence and review outcome |
|---|---|
| 1. Modes and authority | tests/test_budget.py exercises existing entries, opt-in, mode changes, unavailable probes and measured check precedence. The new entity never replaces soil moisture. |
| 2. Shared climate | PR 1 tests cover both HA flows. Registry matches require a unique ambient source. Direct plant inputs are rejected. External template dependencies cannot be inferred. |
| 3. Balance and season | balance.py and hydro options tests cover six media, clipping, temperature, humidity, VPD, light, saturation, night and bounded annual adjustment. Optional local latitude and date drive a ±20% maximum seasonal correction, with December peak in the south. The manual multiplier remains available. |
| 4. Learning and recovery | The former two-point trend could drift on a transient and learn across probe changes. Require four distinct observations, a continuous six-hour window, a dead band and a daily adjustment limit. Learning bounds and reference decline are configurable. Feedback requires at least 5% use and volume comparison requires 10% use from full. Stored state is checked before reuse. Tests cover stale data, time gaps, duplicate and backdated events, cold fixture startup and service values. |
| 5. Tank, reminders and card | Tank capacity overrides substrate volume to prevent counting water twice. Subtract inaccessible volume before computing the trigger and deficit. Disable soil-based learning for LECA and reservoir. Require explicit refill reports for a tank. test_budget_to_list_and_back checks task creation, deduplication, completion and reload. The versioned bundled Flower Card follows the sensor link on the plant and shows a separate localized estimate. EC and fertilizer schedules remain unchanged. |
| 6. Delivery | UI options and labels are available in English and German. Stable entity IDs, Node-RED attributes, limitations, migration, install and rollback are documented. HACS and CI run on each PR revision. |

### Reproducible checks

- pytest tests/test_budget.py tests/test_care.py::test_budget_to_list_and_back -q --tb=short — 12 passed.
- node --check custom_components/plant/www/flower-card.js — passed.
- node scripts/check_adaptive_card.cjs /tmp/adaptive.png — passed in Chromium with
  the actual bundle and mock HA states. [German card section](docs/adaptive-card-de.png).
  Tested switching to English, unknown reserve and opt-out.
- Live Home Assistant UI, physical tanks and a full production process restart
  were not tested. HA integration tests load persisted data in a fresh fixture
  and separately exercise unload, reload and existing entries. Coefficients
  remain heuristics. The five-minute debounce groups close pours. A storage
  write can lag by five seconds. Independent review remains open for both PRs.
- Full local PR 2 run on ea55a3d using pytest -q -rs --tb=short on Python
  3.14 and HA 2026.10.4 passed 729 tests in 175.36 s. One skip at
  tests/test_entity_id_change.py:42 requires HA 2026.11 or newer.
- black . --check --fast (61 files), ruff check . and git diff --check main passed.
- gh pr checks 1 and gh pr checks 2 confirmed all six checks on f25f0ae and
  ea55a3d respectively. PR 1 [CI](https://github.com/albummi/homeassistant-plant/actions/runs/51916119238)
  and [HACS](https://github.com/albummi/homeassistant-plant/actions/runs/51916119234)
  passed. The HACS manifest check passed on retry with no changes.
  PR 2 [CI](https://github.com/albummi/homeassistant-plant/actions/runs/51916330148)
  and [HACS](https://github.com/albummi/homeassistant-plant/actions/runs/51916330194)
  passed. Both workflows validate the PR head. CI covers lint, hassfest and
  HA 2026.8/latest/beta. The existing domain collision warning is expected
  for this replacement integration. The specification requires preserving plant.
- Documentation-only updates also trigger a new run. See the latest PR checks
  for the recorded head. Keep both drafts pending independent review.

## 2026-12-26 · Beta stabilization review

- Identified a tank-specific check bug: a wet soil probe could suppress a low-tank
  warning. Separate the estimated tank check in virtual/hybrid mode from the
  measured soil check; sensor-only and upstream soil behavior remain unchanged.
- Added regression coverage for both LECA and reservoir with a healthy wet probe
  and a low tank, and for switching back to measured sensor-only mode.
- Set fork beta candidate manifest version to 2026.12.3b1 and document the manual
  installation path. No tag or release published. No merge performed.
- New tests and full CI/HACS must pass on this candidate's exact head. They have
  not been executed at the time of this commit. Real hardware verification is
  reserved for the maintainer's opt-in beta test; do not imply field validation.

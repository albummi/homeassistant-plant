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
  The dashboard example pairs the bundled card with a separate attribute row.
  No modification to the upstream card bundle.
- Tests use HA fixtures on Python 3.14 and HA 2026.10.4 with habluetooth 7.1.2.
  pytest -q --tb=short passed 721 tests with one skip before the reminder fix.
  pytest tests/test_care.py::test_adaptive_prediction_without_probe -q --tb=short
  passed after fixing the probe-only guard.
- Limits: heuristic parameters require field validation. No real device, browser
  or full HA process restart verified. Unload and setup exercise stored state.
  A five-minute debounce cannot distinguish separate pours from retries.
  No independent review yet. Keep as draft.
- Final local pytest -q -rs --tb=short on the corrected code: 722 passed,
  1 skipped (tests/test_entity_id_change.py:41 requires HA 2026.11+).
  black . --check --fast and ruff check . passed. git diff --check clean.
- HA 2026.12.3 and beta flagged Reserve during the in-place rename check.
  Added the HA callback and enabled the optional entity in the hook test.
  pytest tests/test_room.py tests/test_entity_id_change.py tests/test_budget.py -q --tb=short
  passed 12 tests with the same version skip locally. CI reruns on push.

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

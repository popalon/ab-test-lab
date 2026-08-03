# Screenshot checklist

## Source and privacy

- [ ] Use only `data/demo/experiment.csv`.
- [ ] Clear the registry or create a separate demo DuckDB.
- [ ] Create runs from a clean Git tree so provenance has no dirty warning.
- [ ] Do not show home-directory paths.
- [ ] Do not show email addresses or personal identifiers.
- [ ] Do not show real user CSVs or other personal data.
- [ ] Do not show terminal history.
- [ ] Do not create fake or AI-generated screenshots.
- [ ] Do not edit displayed numerical results.

## Capture consistency

- [ ] Use a window of at least 1440×900.
- [ ] Use the same browser zoom for every image.
- [ ] Check that labels, values, warnings, and provenance are readable.
- [ ] Confirm no dirty-provenance warning is visible.
- [ ] Crop consistently without hiding important context.

## Required pages and filenames

- [ ] `dashboard.png` — populated KPIs, charts, and recent runs.
- [ ] `new-analysis.png` — uploaded demo preview and configuration controls.
- [ ] `conversion-result.png` — conversion KPIs, interval, SRM, and decision.
- [ ] `continuous-result.png` — revenue-per-user result and bootstrap shares.
- [ ] `run-history.png` — saved completed runs and filters.
- [ ] `compare-runs.png` — two compatible runs, table, and effect chart.

## Final review

- [ ] All six filenames match exactly.
- [ ] Only synthetic demo results are visible.
- [ ] No browser extensions, notifications, or unrelated tabs are visible.
- [ ] Numbers match application output and were not manually changed.

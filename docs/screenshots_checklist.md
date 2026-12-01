# Screenshot checklist

## Source and privacy

- [x] Use only `data/demo/experiment.csv`.
- [ ] Clear the registry or create a separate demo DuckDB.
- [x] Create runs from a clean Git tree so provenance has no dirty warning.
- [x] Do not show home-directory paths.
- [x] Do not show email addresses or personal identifiers.
- [x] Do not show real user CSVs or other personal data.
- [ ] Do not show terminal history.
- [ ] Do not create fake or AI-generated screenshots.
- [ ] Do not edit displayed numerical results.

## Capture consistency

- [ ] Use a window of at least 1440×900.
- [ ] Use the same browser zoom for every image.
- [x] Check that labels, values, warnings, and provenance are readable.
- [x] Confirm no dirty-provenance warning is visible.
- [ ] Crop consistently without hiding important context.

## Required pages and filenames

- [x] `dashboard.png` — populated KPIs and charts; recent runs are outside this crop.
- [x] `new-analysis.png` — uploaded CSV and configuration controls; the data preview is outside this crop.
- [x] `conversion-result.png` — conversion KPIs, intervals, and decision; the SRM panel is outside this crop.
- [x] `continuous-result.png` — revenue-per-user statistics, intervals, and decision; bootstrap shares are outside this crop.
- [x] `run-history.png` — saved completed runs and filters.
- [x] `compare-runs.png` — two compatible runs, table, and effect chart.

## Final review

- [x] All six filenames match exactly.
- [x] Only synthetic demo results are visible.
- [ ] No browser extensions, notifications, or unrelated tabs are visible.
- [ ] Numbers match application output and were not manually changed.

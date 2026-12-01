# Verified application demonstration

All data are synthetic. Three saved runs use the same seeded 10,000-row CSV; the two conversion runs are intentional repeatability examples, not independent experiments.

Analysis run [46554145908](https://github.com/popalon/ab-test-lab/actions/runs/46554145908), analysis commit cb94326c45f84809518374a40f5c4ce85ef28b9a.
Final screenshot run [46556130095](https://github.com/popalon/ab-test-lab/actions/runs/46556130095), capture commit f039381de8106012e308be41ffc9b5bd8621506f. It reuses stored results without recalculation and waits for completed Streamlit reruns and rendered Plotly charts. Screenshots are actual browser captures, not mockups.

Conversion: control 11.59%, treatment 13.06%, difference +1.47 pp, Newcombe 95% CI +0.19 to +2.76 pp, p=0.0249; SRM p=0.7642, MDE 0.01, target power 0.80. Practical threshold was not specified. Power uses the observed control baseline and is a sensitivity calculation, not retrospective design proof.

Revenue per user: difference 0.1594, Welch CI [-0.5524, 0.8711], p=0.6607, no_significant_difference. Bootstrap shares are empirical resampling frequencies, not posterior probabilities. The validation warning flags 521 session-duration IQR outliers; rows are not silently removed.

## Six current screens

![dashboard](assets/dashboard.png)

![new-analysis](assets/new-analysis.png)

![conversion-result](assets/conversion-result.png)

![continuous-result](assets/continuous-result.png)

![run-history](assets/run-history.png)

![compare-runs](assets/compare-runs.png)

![Architecture](assets/portfolio/architecture.png)

Compare displays saved estimates without a new statistical test. Long metadata columns use horizontal scrolling; decision/effect/p/CI are shown first.
[Statistical limits](statistical_limits.md) and [artifact consistency contract](artifact_consistency.md) are part of the interpretation.
Reproduce with portfolio-demo.yml and scripts/capture_portfolio.py; the capture manifest separates analysis and presentation commits.


Iteration 1.3: run portfolio-demo.yml manually with workflow_dispatch after the workflow is available on the default branch. The demo recalculates from source and does not download prior artifacts. Temporary export/format workflows and marker JSON files have been removed; historical evidence is retained in the local portfolio workspace.

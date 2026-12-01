# Demo walkthrough

## 5–7 minute scenario

1. **Project overview (20 seconds).** Explain that the app validates and analyzes
   local two-group experiments and stores reviewable results—not causal certainty.
2. **Start Streamlit (15 seconds).** Run
   `.venv/bin/python -m streamlit run src/ab_test_lab/ui/app.py`.
3. **Dashboard (20 seconds).** Show registry totals, statuses, decisions, and
   recent runs in the [dashboard reference](assets/dashboard.png). Mention that
   the empty state is also supported.
4. **Upload demo CSV (20 seconds).** Use only `data/demo/experiment.csv`; explain
   local storage and filename normalization.
5. **Dataset preview (20 seconds).** Show rows, columns, variants, period, dtypes,
   first rows, and SHA-256 prefix using the
   [new-analysis reference](assets/new-analysis.png).
6. **Validation (25 seconds).** Run the explicit preview and explain stable issues,
   severity, and why preview creates no registry run.
7. **Conversion configuration (20 seconds).** Select control/treatment, 50/50
   allocation, alpha, alternative, MDE, and practical threshold.
8. **Conversion result (30 seconds).** Show 11.59% versus 13.06%, +1.47 percentage
   points, +12.72% relative uplift, p=0.0249, and `significant_positive` in the
   [conversion-result reference](assets/conversion-result.png).
9. **Confidence interval and p-value (20 seconds).** Separate the range of
   plausible differences from null compatibility; avoid causal overclaiming.
10. **SRM (15 seconds).** Show passed SRM with p=0.7642 and explain that SRM
    failure would invalidate interpretation.
11. **Revenue-per-user analysis (30 seconds).** Select revenue, revenue-per-user,
    fixed bootstrap seed, and run.
12. **Missing values (25 seconds).** Show 8,768 source nulls treated as zero, all
    users retained, 0 excluded, p=0.6607, and `no_significant_difference` in the
    [continuous-result reference](assets/continuous-result.png).
13. **Run history (15 seconds).** Show completed/invalid/failed as distinct states
    using the [run-history reference](assets/run-history.png).
14. **Run details (20 seconds).** Review configuration, validation, provenance,
    charts, and artifacts.
15. **JSON and HTML (20 seconds).** Download strict JSON and standalone HTML;
    note that saved HTML export does not recalculate statistics.
16. **Compare runs (20 seconds).** Compare compatible saved runs using the
    [comparison reference](assets/compare-runs.png) and state that no new
    statistical comparison is performed.
17. **Provenance (20 seconds).** Show dataset hash, full commit, package versions,
    and why a `-dirty` run is less reproducible.
18. **Docker (15 seconds).** Mention non-root UID 1000, volumes, and healthcheck.
19. **Tests and CI (20 seconds).** Show pytest/Ruff/mypy and the Python 3.12–3.14
    CI matrix; do not imply remote CI is green until it actually runs.

## Interview questions

### Why a z-test for conversion?

It tests equality of two independent proportions using the pooled null standard
error. The implementation checks exact edge cases and is compared with
statsmodels. Small or extreme samples still need careful interpretation.

### Why Wilson/Newcombe intervals?

Wilson group intervals behave better than the basic Wald interval near 0/1 and
for smaller samples. Newcombe combines Wilson bounds for a robust interval on the
difference without using the pooled null variance.

### Why Welch instead of Student's t-test?

Welch does not assume equal group variances and uses Satterthwaite degrees of
freedom, making it a safer default for unequal A/B group sizes and variances.

### Why SRM matters?

Unexpected allocation can indicate logging, assignment, eligibility, or exposure
failures. An effect estimate from a mismatched sample may not represent the
planned randomized experiment.

### Why is post-hoc power not used as evidence?

Observed power is largely a transformation of the observed p-value. The project
uses prospective power for a pre-specified MDE to answer a planning question.

### Why does revenue-per-user include zeros?

Assignment is the denominator. Non-converters generated no revenue, so including
zero preserves the intention-to-treat-style business metric rather than
conditioning on a post-treatment event.

### Why can converted-only create selection bias?

Treatment may change who converts. Comparing only converters can compare
different post-treatment populations, not like-for-like randomized groups.

### Why bootstrap?

It provides a reproducible distribution-free resampling view of mean-difference
uncertainty. Percentile bootstrap is transparent but is not BCa and can be
imperfect for skewed or small samples.

### Why Hedges g?

It standardizes a mean difference using pooled sample variation and corrects
Cohen's d for small-sample bias. It remains descriptive, not a business rule.

### Why DuckDB?

It offers embedded, typed SQL storage with no server setup for a local registry.
The trade-off is no server-style multi-user concurrency guarantee.

### Why Streamlit?

It provides a local Python-native interaction layer while keeping the analysis
and repository independently testable. It is not treated as an auth or deployment
platform.

### Why store result JSON?

Strict result JSON preserves the exact computed output, enables audit and HTML
re-export, and avoids silently recalculating with a changed environment.

### What are the main limitations?

Two independent groups, one metric per run, local single-user storage, no auth,
no sequential/multiple-testing correction or CUPED, and statistical assumptions
that data validation alone cannot prove.

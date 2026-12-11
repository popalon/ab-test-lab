# Statistical interpretation and limits

The demo uses synthetic independent users, not commercial uplift evidence.

## Small samples and rare events

The two-proportion z test and chi-square SRM use asymptotic approximations. A warning about a small group is not an exact-test fallback. Inspect the event/non-event cells and expected allocation counts; do not make a release decision from an unreliable approximation. Zero events, zero variance and invalid allocation can make estimates undefined. Consider a pre-specified exact or simulation method for sparse events; the app does not automatically substitute one.

Wilson intervals are asymmetric. Group intervals and the Newcombe interval for the difference answer different questions; overlap of two group intervals is not the decision rule. The chart preserves both Wilson endpoints.

## Unit of analysis and repeated observations

The supported unit is one user in one variant. Duplicate user_id and cross-variant exposure are validation problems. Repeated sessions, clustered households/accounts and longitudinal outcomes do not become independent observations by being put in separate rows. Aggregate at the randomized unit with a pre-specified definition, or use an appropriate clustered/longitudinal design outside this app. The app does not implement cluster-robust inference, sequential monitoring correction or multiple-metric family correction.

## Power and MDE

MDE is an absolute conversion-rate difference in proportions (0.01 = 1 percentage point). Select it for practical value before seeing the outcome. The current planning tool plugs the observed control conversion into NormalIndPower; when used after the run it is a conditional sensitivity calculation, not proof that the observed result had adequate power. Proper prospective planning needs an external pre-experiment baseline, allocation, alpha and target power. No effect size or baseline should be chosen to manufacture significance.

## Continuous metrics and bootstrap

Welch uses independent groups and allows different variances; the analytical difference interval is two-sided. A one-sided test and a two-sided interval need not share the same cutoff interpretation. Bootstrap percentile intervals depend on the resampling unit, seed, iteration count and empirical tails. Shares of bootstrap differences above/below zero are resampling frequencies, not Bayesian posterior probabilities. More iterations do not repair a biased or dependent sample.

Revenue per user includes non-converters as internal zeros. Converted-only revenue is conditional on a post-treatment event and can have selection bias; it is not overall product revenue lift. Missing-value handling is explicit and can change the eligible population.

## Decision use

SRM failure invalidates the experiment decision; estimates are diagnostic. Statistical significance does not establish practical value, causality without a sound experiment, or safe rollout. Pre-register guardrails and an analysis window. The two saved conversion runs in the portfolio use the same CSV and different run IDs: comparison demonstrates provenance and UI, not independent replication.

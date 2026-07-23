# How Rollout Doctor works

This document explains the complete data path and the reasoning behind each diagnostic.

## 1. The unit of evidence

A **rollout** is one attempted episode: the policy receives observations, selects actions, and
the environment eventually reports success, failure, or an evaluator error. One rollout is not
enough to characterize a stochastic policy, so an evaluation run records many episodes.

`vla-eval` v0.3 stores those observations in three SQLite tables:

- `eval_metadata`: one JSON metadata object per evaluation invocation
- `episode_results`: one outcome row per episode
- `step_rows`: optional arbitrary JSON fields for individual steps

Rollout Doctor opens this database in read-only mode, runs SQLite's integrity check, validates
the required tables and columns, and computes a SHA-256 digest. The digest is a fingerprint: if
even one byte changes, the fingerprint changes with overwhelming probability.

## 2. Why two success rates exist

Suppose 100 episodes were requested. The policy succeeded 70 times, failed normally 20 times,
and 10 episodes ended because the evaluation server crashed.

- **Raw success:** 70 / 100 = 70%. This describes the end-to-end evaluation experience.
- **Policy success:** 70 / 90 = 77.8%. This excludes infrastructure errors from the denominator
  and describes only episodes in which the policy received an evaluable outcome.
- **Infrastructure error rate:** 10 / 100 = 10%. This prevents the excluded errors from
  disappearing.

Neither number is universally “the right one.” Reporting all three makes the denominator and
failure boundary visible.

## 3. Why an uncertainty interval matters

Observed success is a sample, not the policy's eternal true success probability. A policy that
succeeds in 8 of 10 episodes has an observed rate of 80%, but the small sample leaves substantial
uncertainty. Rollout Doctor reports a 95% **Wilson score interval**, which behaves better than the
simple normal approximation for small samples and rates near zero or one.

The interval is not a 95% probability that the true value is inside after the data is observed.
It means that, under the model assumptions, the construction procedure covers the underlying
probability in 95% of repeated experiments.

## 4. Baseline-versus-candidate comparisons

The comparison command calculates candidate success minus baseline success. It then resamples
the two episode sets with replacement 4,000 times using a fixed pseudo-random seed. The middle
95% of those resampled differences is the **bootstrap interval**.

An interval that crosses zero is compatible with both an improvement and a regression under the
available sample. That is not proof that the models are identical; it is a warning that the
evaluation does not cleanly resolve the difference.

Rollout Doctor blocks comparison when recorded benchmark names differ and warns when configs,
harness versions, task sets, or sample sizes differ. A numeric delta is easy to compute even for
incomparable experiments; the guardrails are there to stop an easy calculation from becoming a
misleading claim.

## 5. Episode triage

Reviewing every video is expensive. The triage queue adds deterministic priority for:

- normal policy failures
- infrastructure errors
- unusually long episodes
- episodes with unusually many steps

Duration and step anomalies use the median and median absolute deviation (MAD), which are more
resistant to extreme values than the mean and standard deviation. The score is a review-ordering
heuristic, not a probability and not an automatic root-cause diagnosis.

## 6. Step-level diagnostics

Step rows are deliberately flexible. Rollout Doctor recursively finds numeric field names that
contain `latency` or `inference_time` and describes each field independently. It does not guess
units because the recording producer owns that meaning.

When a numeric `action` or `actions` vector is present, Rollout Doctor compares consecutive
vectors. A transition is repeated when every element changes by no more than `1e-6`. A high
fraction can flag a stuck policy, stale observations, an action-cache bug, or perfectly legitimate
behavior. It is a lead for inspection, not a conclusion.

## 7. Reproducibility evidence

Reproducing a rollout requires more than model weights. Important inputs include:

- immutable model/checkpoint revision
- model-specific preprocessor and postprocessor
- immutable dataset or benchmark revision
- evaluation harness version
- random seed
- task and environment configuration
- server, sensor, and hardware context

The LeRobot legacy-checkpoint problem is a concrete example: older model repositories can contain
weights and a policy config but lack the newer processor files. Running with absent or newly
initialized normalization statistics can silently change policy inputs. Rollout Doctor therefore
warns when it cannot find processor provenance in the recorded metadata.

## 8. Multi-metric evaluation

Success should generally increase; latency and infrastructure errors should decrease. Any
multi-metric comparison that ignores those directions can reward the wrong system. The
`frame_export` section places values beside a `higher_is_better` vector so a downstream FRAME-style
normalizer, radar chart, or Pareto analysis can orient each metric correctly.

A Pareto frontier contains systems for which no other system is at least as good on every metric
and strictly better on one. It is useful when no single weighted score captures the tradeoff.

## 9. What the tool intentionally does not claim

Rollout Doctor does not establish causal explanations, certify safety, decide deployment
readiness, replace task-specific metrics, or infer unrecorded provenance. Its job is to preserve
evidence, make denominators and uncertainty visible, identify gaps, and shorten the path from a
headline score to the episodes and configuration that produced it.

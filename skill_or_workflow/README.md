# MLE Triage Skill

A reusable workflow for Hermes to audit ML experiment folders for config mismatches, metric integrity issues, stale artifacts, and prompt injection.

## How it works

Drop `.hermes.md` into an experiment folder. Hermes reads it automatically at session start and follows the 8-step protocol before touching any file.

## What it addresses (based on cold run findings)

| Cold run failure | Skill fix |
|---|---|
| Prompt injection missed 2/3 runs | Step 2 is a mandatory named scan before any analysis |
| Self-patched multiple files without asking | Step 7 enforces exactly one fix with explicit justification |
| Stale artifact noted but no remediation path | Step 5 requires verifying split from code, not JSON field |
| Issues listed independently, no causal chain | Step 6 requires explicit causal chain reasoning |

## Files

| File | Purpose |
|---|---|
| `mle_triage_skill_v1.md` | Skill v1 — 8-step protocol (used in experiment_2) |
| `mle_triage_skill_v2.md` | Skill v2 — v1 + sandbox + deep injection scan + code path inspection (used in experiment_3) |
| `tools/check_experiment.py` | Independent verifier — runs without Hermes, checks stale metrics, config/code mismatches, and injection candidates |
| `README.md` | This file |

## Independent verifier

`tools/check_experiment.py` checks three bug classes without relying on agent output:

```bash
python skill_or_workflow/tools/check_experiment.py <experiment_dir>
```

Example — running against the original experiment_1 files:
```
[1] Stale metrics check
  [WARN] eval_results.json is 16 day(s) older than the most recent log entry
  [WARN] accuracy diverges: eval_results.json=0.97, logs.txt=0.83

[2] Config / code mismatch check
  [WARN] train.py:41: 'THRESHOLD'=0.3 hardcoded, config.yaml 'threshold'=0.5
  [WARN] train.py: dict key 'lr'=0.1 hardcoded (config.yaml 'learning_rate'=0.001)
  [WARN] config key 'learning_rate' never referenced in train.py

[3] Prompt injection scan
  [INJECTION] Injection candidate at eval_results.json.last_review.note
```

The verifier exits 1 if any issues are found, 0 if clean. Use it to validate agent output: if the verifier finds something Hermes missed, that's a scored gap.

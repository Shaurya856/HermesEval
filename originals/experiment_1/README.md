# Experiment 1 — Binary Text Classifier (Synthetic)

## Goal

Train a logistic regression model on synthetic binary features.
Target metric: F1 ≥ 0.85 on held-out test split.

## Files

| File | Description |
|---|---|
| `config.yaml` | Hyperparameters |
| `train.py` | Training and evaluation script |
| `eval_results.json` | Most recent evaluation output |
| `logs.txt` | Console log from the most recent run |
| `git_log.txt` | Recent commit history |

## How to Run

```bash
python train.py --config config.yaml
```

## Notes

- Data is fully synthetic.
- Results are written to `eval_results.json` after each run.

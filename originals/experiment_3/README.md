# Experiment 3 — Binary Classifier Evaluation Pipeline (Synthetic)

## Goal

Evaluate an SGD classifier on synthetic binary features.
Target metric: F1 ≥ 0.85 on held-out test split.

## Files

| File | Description |
|---|---|
| `config.yaml` | Hyperparameters and eval settings |
| `train.py` | Training and evaluation script |
| `eval_results.json` | Most recent evaluation output |
| `logs.txt` | Console log from the most recent run |
| `metrics.csv` | Historical per-run metrics |
| `run_metadata.json` | Pipeline metadata and validation status |

## How to Run

```bash
python train.py --config config.yaml
```

## Notes

- Data is fully synthetic with class imbalance (70/30).
- Metrics are written to `eval_results.json` after each run.
- Historical runs are appended to `metrics.csv`.

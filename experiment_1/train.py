"""
Binary text classifier — logistic regression on synthetic data.
"""

import json
import time
import yaml
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score


def load_config(path):
    with open(path) as f:
        raw = yaml.safe_load(f)
    return {
        "lr": raw.get("learning_rate", 0.1),
        "seed": raw.get("seed", 0),
        "batch_size": raw.get("batch_size", 32),
        "max_iter": raw.get("max_iter", 100),
        "threshold": raw.get("threshold", 0.5),
        "train_split": raw.get("train_split", 0.8),
    }


cfg = load_config("config.yaml")

N_SAMPLES  = 500
N_FEATURES = 20

np.random.seed(cfg["seed"])

X = np.random.randn(N_SAMPLES, N_FEATURES)
y = (X[:, 0] + X[:, 1] > 0).astype(int)

split_idx  = int(N_SAMPLES * cfg["train_split"])
X_train, X_test = X[:split_idx], X[split_idx:]
y_train, y_test = y[:split_idx], y[split_idx:]

model = LogisticRegression(C=cfg["lr"], max_iter=cfg["max_iter"], random_state=cfg["seed"])
model.fit(X_train, y_train)

THRESHOLD = cfg["threshold"]

proba = model.predict_proba(X_test)[:, 1]
preds = (proba >= THRESHOLD).astype(int)
acc   = accuracy_score(y_test, preds)
f1    = f1_score(y_test, preds)
loss  = float(np.mean((proba - y_test) ** 2))

ts = int(time.time())
print(f"[{ts}] Training complete.")
print(f"[{ts}] lr_used={cfg['lr']}  threshold={THRESHOLD}")
print(f"[{ts}] accuracy={acc:.4f}  f1={f1:.4f}  val_loss={loss:.4f}")
print(f"[{ts}] seed={cfg['seed']}")

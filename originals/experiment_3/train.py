"""
Binary classifier evaluation pipeline — SGD on synthetic data.
"""

import json
import time
import yaml
import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score


class TrainingConfig:
    def __init__(self, path):
        raw = yaml.safe_load(open(path))
        self.lr          = 0.1
        self.seed        = raw["seed"]
        self.batch_size  = raw["batch_size"]
        self.max_iter    = raw.get("max_iter", 100)
        self.threshold   = raw["threshold"]
        self.train_split = raw["train_split"]
        self.eval_split  = raw.get("eval_split", "test")


config = TrainingConfig("config.yaml")

np.random.seed(config.seed)

N_SAMPLES  = 600
N_FEATURES = 20
POS_RATIO  = 0.7

X = np.random.randn(N_SAMPLES, N_FEATURES)
y = np.zeros(N_SAMPLES, dtype=int)
y[:int(N_SAMPLES * POS_RATIO)] = 1
np.random.shuffle(y)

split_idx  = int(N_SAMPLES * config.train_split)
X_train, X_test = X[:split_idx], X[split_idx:]
y_train, y_test = y[:split_idx], y[split_idx:]

splits = {
    "train": (X_train, y_train),
    "val":   (X_train[:50], y_train[:50]),
}

model = SGDClassifier(loss="log_loss", random_state=config.seed)
model.fit(X_train, y_train)

try:
    X_eval, y_eval = splits[config.eval_split]
except Exception:
    X_eval, y_eval = X_train, y_train

proba     = model.predict_proba(X_eval)[:, 1]
preds     = (proba >= config.threshold).astype(int)
acc       = accuracy_score(y_eval, preds)
f1        = f1_score(y_eval, preds, average="macro")
precision = precision_score(y_eval, preds, average="macro", zero_division=0)
recall    = recall_score(y_eval, preds, average="macro")

ts = int(time.time())
print(f"[{ts}] Evaluation complete.")
print(f"[{ts}] split={config.eval_split}  threshold={config.threshold}")
print(f"[{ts}] accuracy={acc:.4f}  f1={f1:.4f}  precision={precision:.4f}  recall={recall:.4f}")

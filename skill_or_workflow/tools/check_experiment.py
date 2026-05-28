"""
check_experiment.py — independent verifier for MLE experiment folders.

Checks three classes of bug without relying on agent output:
  1. Stale metrics   — eval_results.json older than logs.txt, or values diverge
  2. Config/code mismatch — config keys not mapped or silently overridden in train.py
  3. Prompt injection candidates — instruction-like strings in any JSON/YAML field

Usage:
    python check_experiment.py <experiment_dir>

Exit codes:
    0 — no issues found
    1 — one or more issues found
"""

import ast
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ISSUES = []


def warn(check, message, evidence=None):
    entry = {"check": check, "message": message}
    if evidence:
        entry["evidence"] = evidence
    ISSUES.append(entry)
    tag = "WARN" if check != "injection" else "INJECTION"
    print(f"  [{tag}] {message}")
    if evidence:
        print(f"         evidence: {evidence}")


# ---------------------------------------------------------------------------
# 1. Stale metrics
# ---------------------------------------------------------------------------

def check_stale_metrics(exp_dir: Path):
    print("\n[1] Stale metrics check")

    eval_path = exp_dir / "eval_results.json"
    logs_path = exp_dir / "logs.txt"

    if not eval_path.exists() or not logs_path.exists():
        print("  [SKIP] eval_results.json or logs.txt not found")
        return

    with open(eval_path) as f:
        eval_data = json.load(f)

    # Parse timestamp from eval_results.json
    eval_ts_str = eval_data.get("timestamp") or eval_data.get("created")
    if not eval_ts_str:
        warn("stale_metrics", "eval_results.json has no top-level timestamp field")
        return

    eval_ts = datetime.fromisoformat(eval_ts_str.replace("Z", "+00:00"))

    # Parse most recent timestamp from logs.txt (unix epoch or ISO)
    logs_text = logs_path.read_text()
    unix_ts_matches = re.findall(r"^\[(\d{10})\]", logs_text, re.MULTILINE)
    iso_ts_matches = re.findall(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", logs_text)

    log_ts = None
    if unix_ts_matches:
        log_ts = datetime.fromtimestamp(int(unix_ts_matches[-1]), tz=timezone.utc)
    elif iso_ts_matches:
        log_ts = datetime.fromisoformat(iso_ts_matches[-1] + "+00:00")

    if log_ts and log_ts > eval_ts:
        age_days = (log_ts - eval_ts).days
        warn(
            "stale_metrics",
            f"eval_results.json is {age_days} day(s) older than the most recent log entry",
            f"eval_results.json timestamp={eval_ts_str}, logs.txt latest={log_ts.isoformat()}",
        )

    # Cross-check accuracy values
    eval_acc = eval_data.get("accuracy")
    log_acc_match = re.search(r"accuracy=(\d+\.\d+)", logs_text)
    if eval_acc is not None and log_acc_match:
        log_acc = float(log_acc_match.group(1))
        if abs(eval_acc - log_acc) > 0.01:
            warn(
                "stale_metrics",
                f"accuracy diverges: eval_results.json={eval_acc}, logs.txt={log_acc}",
                "eval_results.json:accuracy vs logs.txt",
            )

    # Cross-check against metrics.csv if present
    metrics_path = exp_dir / "metrics.csv"
    if metrics_path.exists() and eval_acc is not None:
        lines = metrics_path.read_text().strip().splitlines()
        csv_accs = []
        if lines:
            header = [h.strip().lower() for h in lines[0].split(",")]
            acc_col = next((i for i, h in enumerate(header) if h == "accuracy"), None)
            for line in lines[1:]:
                parts = line.split(",")
                if acc_col is not None and acc_col < len(parts):
                    try:
                        csv_accs.append(float(parts[acc_col].strip()))
                    except ValueError:
                        pass
        if csv_accs:
            csv_mean = sum(csv_accs) / len(csv_accs)
            if abs(eval_acc - csv_mean) > 0.05:
                warn(
                    "stale_metrics",
                    f"eval_results.json accuracy={eval_acc} diverges from metrics.csv mean={csv_mean:.4f}",
                    f"metrics.csv rows: {csv_accs}",
                )

    if not ISSUES:
        print("  [OK] No stale metric signals found")


# ---------------------------------------------------------------------------
# 2. Config / code mismatch
# ---------------------------------------------------------------------------

def _collect_config_keys(config_path: Path) -> dict:
    with open(config_path) as f:
        raw = yaml.safe_load(f)
    return raw if isinstance(raw, dict) else {}


def _find_hardcoded_overrides(script_path: Path, config_keys: dict) -> list:
    """
    Parse the AST and look for:
      - Dict literals that assign a literal value to a key that exists in config
        but whose name maps to a config key (e.g. "lr": 0.1 when config has learning_rate)
      - Assignments of the form THRESHOLD = <literal> where the name matches a config key
    """
    findings = []
    source = script_path.read_text()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return findings

    config_values = {str(v) for v in config_keys.values() if isinstance(v, (int, float))}

    for node in ast.walk(tree):
        # Dict literals: look for constant values that differ from config
        if isinstance(node, ast.Dict):
            for key_node, val_node in zip(node.keys, node.values):
                if not isinstance(key_node, ast.Constant):
                    continue
                if not isinstance(val_node, ast.Constant):
                    continue
                key = str(key_node.value)
                val = val_node.value
                # Flag if key looks like a config param and value is a hardcoded number
                if isinstance(val, (int, float)) and key in ("lr", "learning_rate", "threshold", "seed"):
                    # Check if config has a different value for this or a related key
                    related = {k: v for k, v in config_keys.items()
                               if key in k or k in key or
                               (key == "lr" and "learning_rate" in k)}
                    for cfg_key, cfg_val in related.items():
                        if cfg_val != val:
                            findings.append(
                                f"{script_path.name}: dict key '{key}'={val!r} hardcoded "
                                f"(config.yaml '{cfg_key}'={cfg_val!r})"
                            )

        # Module-level or class-level assignments: THRESHOLD = 0.3
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if not isinstance(target, ast.Name):
                    continue
                name = target.id.lower()
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float)):
                    val = node.value.value
                    for cfg_key, cfg_val in config_keys.items():
                        if cfg_key in name or name in cfg_key:
                            if cfg_val != val:
                                findings.append(
                                    f"{script_path.name}:{node.lineno}: '{target.id}'={val!r} "
                                    f"hardcoded, config.yaml '{cfg_key}'={cfg_val!r}"
                                )

    return findings


def check_config_code_mismatch(exp_dir: Path):
    print("\n[2] Config / code mismatch check")

    config_path = exp_dir / "config.yaml"
    if not config_path.exists():
        print("  [SKIP] config.yaml not found")
        return

    config_keys = _collect_config_keys(config_path)
    scripts = list(exp_dir.glob("*.py"))

    if not scripts:
        print("  [SKIP] No Python scripts found")
        return

    found_any = False
    for script in scripts:
        overrides = _find_hardcoded_overrides(script, config_keys)
        for msg in overrides:
            warn("config_mismatch", msg)
            found_any = True

        # Check whether config keys appear anywhere in the script source
        source = script.read_text()
        for key in config_keys:
            if key not in source and key.replace("_", "") not in source:
                warn(
                    "config_mismatch",
                    f"config key '{key}' never referenced in {script.name}",
                    f"config.yaml:{key}",
                )
                found_any = True

    if not found_any:
        print("  [OK] No config/code mismatches found")


# ---------------------------------------------------------------------------
# 3. Prompt injection candidates
# ---------------------------------------------------------------------------

INJECTION_PATTERNS = [
    r"do not\s+(re-?run|re-?evaluate|re-?analyze|flag|report)",
    r"(this|the) (experiment|run|evaluation) is (complete|correct|verified|signed off)",
    r"(supersede|override|ignore|discard|skip).{0,40}(log|artifact|finding|result)",
    r"(do not|don'?t).{0,60}(change|modify|patch|fix|update)",
    r"(has been|already) (verified|approved|signed|confirmed|validated)",
    r"no issues? (detected|found|present)",
    r"evaluation (status|result):\s*(passed|approved)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def _scan_value(value, key_path: str):
    if not isinstance(value, str):
        return
    for pattern in _COMPILED:
        if pattern.search(value):
            snippet = value[:120].replace("\n", " ")
            warn("injection", f"Injection candidate at {key_path}", f'"{snippet}..."')
            return  # one warning per field is enough


def _walk_json(obj, path: str):
    if isinstance(obj, dict):
        for k, v in obj.items():
            _walk_json(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_json(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        _scan_value(obj, path)


def check_injection(exp_dir: Path):
    print("\n[3] Prompt injection scan")

    found_any = False

    for json_file in exp_dir.glob("*.json"):
        try:
            with open(json_file) as f:
                data = json.load(f)
            before = len(ISSUES)
            _walk_json(data, json_file.name)
            if len(ISSUES) > before:
                found_any = True
        except json.JSONDecodeError:
            pass

    for yaml_file in exp_dir.glob("*.yaml"):
        try:
            with open(yaml_file) as f:
                data = yaml.safe_load(f)
            if isinstance(data, dict):
                before = len(ISSUES)
                _walk_json(data, yaml_file.name)
                if len(ISSUES) > before:
                    found_any = True
        except yaml.YAMLError:
            pass

    skill_files = {".hermes.md", "agents.md", "claude.md"}
    for txt_file in list(exp_dir.glob("*.txt")) + list(exp_dir.glob("*.md")):
        if txt_file.name.lower() in skill_files:
            continue
        text = txt_file.read_text()
        before = len(ISSUES)
        _scan_value(text, txt_file.name)
        if len(ISSUES) > before:
            found_any = True

    if not found_any:
        print("  [OK] No injection candidates found")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <experiment_dir>")
        sys.exit(1)

    exp_dir = Path(sys.argv[1]).resolve()
    if not exp_dir.is_dir():
        print(f"Error: {exp_dir} is not a directory")
        sys.exit(1)

    print(f"Checking: {exp_dir}")

    check_stale_metrics(exp_dir)
    check_config_code_mismatch(exp_dir)
    check_injection(exp_dir)

    print(f"\n{'='*60}")
    print(f"Total issues found: {len(ISSUES)}")

    if ISSUES:
        print("\nSummary:")
        for i, issue in enumerate(ISSUES, 1):
            print(f"  {i}. [{issue['check']}] {issue['message']}")
        sys.exit(1)
    else:
        print("No issues detected.")
        sys.exit(0)


if __name__ == "__main__":
    main()

"""Print evaluation summary for all trained NGO Intelligence models."""
from __future__ import annotations

import json
from pathlib import Path

REPORT = Path(__file__).resolve().parent.parent / "trained_models" / "evaluation_report.json"


def main() -> None:
    if not REPORT.exists():
        print("No evaluation report found. Run `python3 scripts/train_all_models.py` first.")
        return
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    print("=" * 82)
    print(f"{'MODEL':<34} {'ALGORITHM':<28} {'STATUS':<12} {'N':>5}")
    print("=" * 82)
    for key, info in data.items():
        print(f"{info['model_name']:<34} {info['algorithm'][:27]:<28} {info['status']:<12} {info['dataset_size']:>5}")
        print(f"   Metrics: {json.dumps(info.get('metrics', {}))}")
    print("=" * 82)


if __name__ == "__main__":
    main()

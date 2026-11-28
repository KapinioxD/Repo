#!/usr/bin/env python3
"""Evaluate SARIF scanner results against defect labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_sarif_findings(sarif_dir: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if not sarif_dir.exists():
        return findings
    for path in sorted(sarif_dir.rglob("*.sarif")):
        tool_name = path.stem
        data = json.loads(path.read_text(encoding="utf-8"))
        for run in data.get("runs", []):
            for result in run.get("results", []):
                rule_id = result.get("ruleId", "")
                message = (result.get("message") or {}).get("text", "")
                locations = result.get("locations") or []
                if not locations:
                    findings.append(
                        {
                            "scanner": tool_name,
                            "rule_id": rule_id,
                            "message": message,
                            "file": None,
                            "start_line": None,
                            "end_line": None,
                        }
                    )
                    continue
                for loc in locations:
                    phys = loc.get("physicalLocation") or {}
                    artifact_uri = (
                        (phys.get("artifactLocation") or {}).get("uri", "")
                        .lstrip("./")
                    )
                    region = phys.get("region") or {}
                    start_line = region.get("startLine")
                    end_line = region.get("endLine") or start_line
                    findings.append(
                        {
                            "scanner": tool_name,
                            "rule_id": rule_id,
                            "message": message,
                            "file": artifact_uri,
                            "start_line": start_line,
                            "end_line": end_line,
                        }
                    )
    return findings


def matches_defect(finding: dict[str, Any], defect: dict[str, Any]) -> bool:
    f_file = (finding.get("file") or "").replace("\\", "/")
    d_file = (defect.get("file") or "").replace("\\", "/")
    if not f_file or not d_file:
        return False
    if (
        f_file != d_file
        and not f_file.endswith("/" + d_file)
        and not d_file.endswith("/" + f_file)
    ):
        return False

    pkg = defect.get("package")
    if pkg:
        blob = f"{finding.get('rule_id', '')} {finding.get('message', '')}".lower()
        return pkg.lower() in blob

    start = defect.get("start_line")
    end = defect.get("end_line") or start
    f_start = finding.get("start_line")
    f_end = finding.get("end_line") or f_start
    if start is None or f_start is None:
        return True
    return not (f_end < start or f_start > end)


def metrics_from_counts(tp: int, fp: int, fn: int) -> dict[str, Any]:
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    if (precision + recall) > 0:
        f1 = round(2 * precision * recall / (precision + recall), 4)
    else:
        f1 = 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bake-off SARIF vs labels")
    parser.add_argument("--labels", type=Path, default=Path("bakeoff/labels.json"))
    parser.add_argument(
        "--sarif",
        "--sarif-dir",
        dest="sarif_dir",
        type=Path,
        default=Path("bakeoff/sarif"),
    )
    parser.add_argument("--out", "--output", dest="out_path", type=Path, default=Path("bakeoff.json"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parent
    labels_path = args.labels if args.labels.is_absolute() else (root / args.labels)
    sarif_dir = args.sarif_dir if args.sarif_dir.is_absolute() else (root / args.sarif_dir)
    out_path = args.out_path if args.out_path.is_absolute() else (root / args.out_path)

    labels_data = json.loads(labels_path.read_text(encoding="utf-8"))
    defects: list[dict[str, Any]] = labels_data.get("defects", [])
    num_defects = len(defects)
    findings = load_sarif_findings(sarif_dir)

    scanners = sorted({f["scanner"] for f in findings} | {p.stem for p in sarif_dir.rglob("*.sarif")})
    tools: dict[str, Any] = {}

    for scanner in scanners:
        s_findings = [(idx, f) for idx, f in enumerate(findings) if f["scanner"] == scanner]
        matched_defects: set[str] = set()
        matched_indices: set[int] = set()

        for idx, f in s_findings:
            for d in defects:
                if matches_defect(f, d):
                    matched_defects.add(d.get("id", ""))
                    matched_indices.add(idx)

        tp = len(matched_defects)
        fp = len(s_findings) - len(matched_indices)
        fn = max(0, num_defects - tp)
        tools[scanner] = metrics_from_counts(tp, fp, fn)

    report = {
        "set": labels_data.get("set", "lab5-canary"),
        "defects": num_defects,
        "tools": tools,
    }

    serialized = json.dumps(report, indent=2)
    if out_path == root / "bakeoff.json":
        out_path.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)


if __name__ == "__main__":
    main()
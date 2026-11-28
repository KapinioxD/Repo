#!/usr/bin/env python3
"""Evaluate SARIF scanner results against Lab 5 canary labels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_sarif_findings(sarif_dir: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in sorted(sarif_dir.glob("*.sarif")):
        tool_name = path.stem
        data = json.loads(path.read_text(encoding="utf-8"))
        for run in data.get("runs", []):
            driver_name = (
                run.get("tool", {})
                .get("driver", {})
                .get("name", tool_name)
            )
            for result in run.get("results", []):
                rule_id = result.get("ruleId", "")
                message = (result.get("message") or {}).get("text", "")
                locations = result.get("locations") or []
                if not locations:
                    findings.append(
                        {
                            "scanner": tool_name,
                            "driver": driver_name,
                            "rule_id": rule_id,
                            "message": message,
                            "file": None,
                            "start_line": None,
                            "end_line": None,
                        }
                    )
                    continue
                for loc in locations:
                    phys = (loc.get("physicalLocation") or {})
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
                            "driver": driver_name,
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
    if f_file != d_file and not f_file.endswith("/" + d_file) and not d_file.endswith("/" + f_file):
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
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if (precision + recall) > 0
        else 0.0
    )
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def main() -> None:
    root = Path(__file__).resolve().parent
    labels_path = root / "bakeoff" / "labels.json"
    sarif_dir = root / "bakeoff" / "sarif"
    out_path = root / "bakeoff.json"

    labels_data = json.loads(labels_path.read_text(encoding="utf-8"))
    defects: list[dict[str, Any]] = labels_data.get("defects", [])
    findings = load_sarif_findings(sarif_dir)

    scanners = sorted({p.stem for p in sarif_dir.glob("*.sarif")})
    per_scanner: dict[str, Any] = {}
    all_matched_defects: set[str] = set()
    all_matched_finding_indices: set[int] = set()

    for scanner in scanners:
        s_findings = [(idx, f) for idx, f in enumerate(findings) if f["scanner"] == scanner]
        matched_defects: set[str] = set()
        matched_indices: set[int] = set()

        for idx, f in s_findings:
            for d in defects:
                if matches_defect(f, d):
                    matched_defects.add(d["id"])
                    matched_indices.add(idx)
                    all_matched_defects.add(d["id"])
                    all_matched_finding_indices.add(idx)

        tp = len(matched_defects)
        fp = len(s_findings) - len(matched_indices)
        fn = len(defects) - tp
        per_scanner[scanner] = {
            "total_findings": len(s_findings),
            "matched_defect_ids": sorted(matched_defects),
            **metrics_from_counts(tp, fp, fn),
        }

    total_tp = len(all_matched_defects)
    total_fp = len(findings) - len(all_matched_finding_indices)
    total_fn = len(defects) - total_tp

    report = {
        "set": labels_data.get("set", "lab5-canary"),
        "total_defects": len(defects),
        "total_sarif_findings": len(findings),
        "summary": {
            "matched_defect_ids": sorted(all_matched_defects),
            "missed_defect_ids": sorted(
                d["id"] for d in defects if d["id"] not in all_matched_defects
            ),
            **metrics_from_counts(total_tp, total_fp, total_fn),
        },
        "scanners": per_scanner,
    }

    serialized = json.dumps(report, indent=2)
    out_path.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)


if __name__ == "__main__":
    main()
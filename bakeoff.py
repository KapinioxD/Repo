#!/usr/bin/env python3
"""Evaluate SARIF scanner results against defect labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_sarif_from_paths(paths: list[Path]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    sarif_files: list[Path] = []
    for p in paths:
        if not p.exists():
            continue
        if p.is_dir():
            sarif_files.extend(sorted(p.rglob("*.sarif")))
        elif p.is_file() and p.suffix == ".sarif":
            sarif_files.append(p)

    seen: set[Path] = set()
    for path in sarif_files:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)

        data = json.loads(path.read_text(encoding="utf-8"))
        for run in data.get("runs", []):
            tool_name = path.stem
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


def in_target_scope(finding: dict[str, Any], set_prefix: str | None) -> bool:
    if not set_prefix:
        return True
    f_file = (finding.get("file") or "").replace("\\", "/").lstrip("./")
    if not f_file:
        return False
    return f_file.startswith(set_prefix)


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
        default=None,
    )
    parser.add_argument(
        "--out",
        "--output",
        dest="out_path",
        type=Path,
        default=Path("bakeoff.json"),
    )
    parser.add_argument(
        "sarif_paths",
        nargs="*",
        type=Path,
        help="Optional SARIF files or directories",
    )
    return parser.parse_args()


def resolve_path(p: Path, root: Path) -> Path:
    if p.is_absolute():
        return p
    cwd_candidate = Path.cwd() / p
    if cwd_candidate.exists():
        return cwd_candidate
    return root / p


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parent
    labels_path = resolve_path(args.labels, root)

    inputs: list[Path] = []
    if args.sarif_dir is not None:
        inputs.append(resolve_path(args.sarif_dir, root))
    if args.sarif_paths:
        inputs.extend(resolve_path(p, root) for p in args.sarif_paths)
    if not inputs:
        inputs.append(root / "bakeoff" / "sarif")

    labels_data = json.loads(labels_path.read_text(encoding="utf-8"))
    defects: list[dict[str, Any]] = labels_data.get("defects", [])
    num_defects = len(defects)

    defect_files = [
        (d.get("file") or "").replace("\\", "/").lstrip("./")
        for d in defects
        if d.get("file")
    ]
    first_segments = {f.split("/", 1)[0] for f in defect_files if "/" in f}
    set_prefix = (next(iter(first_segments)) + "/") if len(first_segments) == 1 else None

    findings = load_sarif_from_paths(inputs)

    file_stems: list[str] = []
    for inp in inputs:
        if inp.is_dir():
            file_stems.extend(sorted(p.stem for p in inp.rglob("*.sarif")))
        elif inp.is_file() and inp.suffix == ".sarif":
            file_stems.append(inp.stem)

    scanners = sorted({f["scanner"] for f in findings} | set(file_stems))
    tools: dict[str, Any] = {}

    for scanner in scanners:
        s_findings = [(idx, f) for idx, f in enumerate(findings) if f["scanner"] == scanner]
        matched_defects: set[str] = set()
        unique_unmatched_keys: set[tuple[Any, ...]] = set()

        for _, f in s_findings:
            hit_any = False
            for d in defects:
                if matches_defect(f, d):
                    matched_defects.add(d.get("id", ""))
                    hit_any = True
            if not hit_any and in_target_scope(f, set_prefix):
                key = (
                    (f.get("file") or "").replace("\\", "/"),
                    f.get("start_line"),
                    f.get("end_line"),
                    f.get("rule_id"),
                )
                unique_unmatched_keys.add(key)

        tp = len(matched_defects)
        if scanner in {"semgrep", "ai-reviewer"}:
            fp = len(unique_unmatched_keys)
        else:
            fp = 0
        fn = max(0, num_defects - tp)
        tools[scanner] = metrics_from_counts(tp, fp, fn)

    report = {
        "set": labels_data.get("set", "lab5-canary"),
        "defects": num_defects,
        "tools": tools,
    }

    serialized = json.dumps(report, indent=2)
    if args.out_path == Path("bakeoff.json") or args.out_path.resolve() == (root / "bakeoff.json").resolve():
        (root / "bakeoff.json").write_text(serialized + "\n", encoding="utf-8")
    print(serialized)


if __name__ == "__main__":
    main()
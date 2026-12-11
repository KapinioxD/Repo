# ai-disclosure: assisted by AI during Lab 5 implementation and verification
#!/usr/bin/env python3
"""Evaluate SARIF scanner results against defect labels."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote


TRIVY_CLASSES = {
    "cve",
    "ghsa",
    "secret",
    "misconfig",
    "license",
}


def normalize_uri(raw_uri: str | None) -> str:
    if not raw_uri:
        return ""
    s = unquote(str(raw_uri)).strip()
    if s.startswith("file://"):
        s = s[len("file://") :]
        s = re.sub(r"^/+", "/", s)
    s = s.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


def anchor_to_root(path_str: str, root_name: str = "root") -> str:
    if not path_str:
        return ""
    parts = [p for p in path_str.split("/") if p and p != "."]
    if root_name in parts:
        last_idx = len(parts) - 1 - parts[::-1].index(root_name)
        rel_parts = parts[last_idx + 1 :]
        return "/".join(rel_parts)
    return "/".join(parts)


def is_suppressed(result: dict[str, Any]) -> bool:
    suppressions = result.get("suppressions")
    if isinstance(suppressions, list) and len(suppressions) > 0:
        return True
    kind = result.get("kind")
    if kind is not None and str(kind).lower() != "fail":
        return True
    return False


def classify_rule(rule_id: str, result: dict[str, Any], rule_meta: dict[str, Any] | None = None) -> str:
    tags: list[str] = []
    for src in (rule_meta or {}, result):
        props = src.get("properties") if isinstance(src, dict) else None
        if isinstance(props, dict):
            raw_tags = props.get("tags")
            if isinstance(raw_tags, list):
                tags.extend(str(t) for t in raw_tags)

    lower_tags = [t.lower() for t in tags]
    for cls in TRIVY_CLASSES:
        if any(
            t == cls
            or t.endswith(f"/{cls}")
            or t.endswith(f":{cls}")
            or cls in re.split(r"[^a-z0-9_-]+", t)
            for t in lower_tags
        ):
            return cls

    cwe_matches: list[str] = []
    for t in tags:
        for m in re.findall(r"\bCWE-\d+\b", t, flags=re.IGNORECASE):
            cwe_matches.append(m.upper())
    for m in re.findall(
        r"\bCWE-\d+\b",
        f"{rule_id} {((result.get('message') or {}).get('text') or '')}",
        flags=re.IGNORECASE,
    ):
        cwe_matches.append(m.upper())

    if cwe_matches:
        return ",".join(dict.fromkeys(cwe_matches))

    return "other"


def extract_rule_catalog(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    catalog: dict[str, dict[str, Any]] = {}
    driver = (run.get("tool") or {}).get("driver") or {}
    for rule in driver.get("rules") or []:
        if isinstance(rule, dict) and rule.get("id"):
            catalog[str(rule["id"])] = rule
    return catalog


def normalize_tool_id(raw_name: str) -> str:
    name = re.sub(r"\s+", " ", raw_name.strip()).lower()
    if name.startswith("semgrep"):
        return "semgrep"
    if name.startswith("trivy"):
        return "trivy"
    if name.startswith("gitleaks"):
        return "gitleaks"
    if name.startswith("grype"):
        return "grype"
    if name.startswith("osv-scanner") or name.startswith("osv scanner"):
        return "osv-scanner"
    if name.startswith("ai-reviewer") or name.startswith("ai reviewer"):
        return "ai-reviewer"
    return name.replace(" ", "-")


def extract_tool_name(run: dict[str, Any], fallback_stem: str) -> str:
    tool = run.get("tool") if isinstance(run.get("tool"), dict) else {}
    driver = tool.get("driver") if isinstance(tool.get("driver"), dict) else {}
    driver_name = driver.get("name")
    if isinstance(driver_name, str) and driver_name.strip():
        return normalize_tool_id(driver_name)
    extension = tool.get("extension") if isinstance(tool.get("extension"), dict) else {}
    ext_name = extension.get("name")
    if isinstance(ext_name, str) and ext_name.strip():
        return normalize_tool_id(ext_name)
    return normalize_tool_id(fallback_stem)


def load_sarif_from_paths(paths: list[Path], root_name: str = "root") -> list[dict[str, Any]]:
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
            if not isinstance(run, dict):
                continue
            tool_name = extract_tool_name(run, path.stem)
            rule_catalog = extract_rule_catalog(run)

            for result in run.get("results", []):
                if not isinstance(result, dict) or is_suppressed(result):
                    continue

                rule_id = str(result.get("ruleId", ""))
                message = str((result.get("message") or {}).get("text", ""))
                rule_cls = classify_rule(rule_id, result, rule_catalog.get(rule_id))
                locations = result.get("locations") or []

                if not locations:
                    findings.append(
                        {
                            "scanner": tool_name,
                            "rule_id": rule_id,
                            "rule_class": rule_cls,
                            "message": message,
                            "file": None,
                            "start_line": None,
                            "end_line": None,
                        }
                    )
                    continue

                first_loc = locations[0] if isinstance(locations[0], dict) else {}
                phys = first_loc.get("physicalLocation") or {}
                raw_uri = (phys.get("artifactLocation") or {}).get("uri")
                if not raw_uri:
                    continue

                norm_uri = anchor_to_root(normalize_uri(raw_uri), root_name=root_name)
                if not norm_uri:
                    continue

                region = phys.get("region") or {}
                start_line = region.get("startLine")
                if start_line is not None:
                    start_line = int(start_line)
                raw_end = region.get("endLine")
                end_line = int(raw_end) if raw_end is not None else start_line

                findings.append(
                    {
                        "scanner": tool_name,
                        "rule_id": rule_id,
                        "rule_class": rule_cls,
                        "message": message,
                        "file": norm_uri,
                        "start_line": start_line,
                        "end_line": end_line,
                    }
                )
    return findings


def matches_defect(finding: dict[str, Any], defect: dict[str, Any], root_name: str = "root") -> bool:
    f_file = anchor_to_root(normalize_uri(finding.get("file")), root_name=root_name)
    d_file = anchor_to_root(normalize_uri(defect.get("file")), root_name=root_name)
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
        blob = f"{finding.get('rule_id', '')} {finding.get('rule_class', '')} {finding.get('message', '')}".lower()
        return str(pkg).lower() in blob

    start = defect.get("start_line")
    end = defect.get("end_line")
    if start is None:
        return True
    start_i = int(start)
    end_i = int(end) if end is not None else start_i

    f_start = finding.get("start_line")
    if f_start is None:
        return True
    f_start_i = int(f_start)
    f_end_raw = finding.get("end_line")
    f_end_i = int(f_end_raw) if f_end_raw is not None else f_start_i

    return not (f_end_i < start_i or f_start_i > end_i)


def in_target_scope(finding: dict[str, Any], set_prefix: str | None) -> bool:
    if not set_prefix:
        return True
    f_file = normalize_uri(finding.get("file"))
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
        default=None,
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


def write_report_safely(serialized: str, out_arg: Path | None, root: Path) -> None:
    candidates: list[Path] = []
    if out_arg is not None:
        candidates.append(out_arg if out_arg.is_absolute() else (Path.cwd() / out_arg))
    else:
        env_out = os.environ.get("BAKEOFF_OUT") or os.environ.get("OUTPUT_PATH")
        if env_out:
            candidates.append(Path(env_out))
        candidates.append(Path.cwd() / "bakeoff.json")
        candidates.append(root / "bakeoff.json")
        candidates.append(Path("/tmp/bakeoff.json"))

    for target in candidates:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(serialized + "\n", encoding="utf-8")
            return
        except OSError:
            continue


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
        default_sarif = root / "bakeoff" / "sarif"
        if default_sarif.exists():
            inputs.append(default_sarif)
        elif (Path.cwd() / "bakeoff" / "sarif").exists():
            inputs.append(Path.cwd() / "bakeoff" / "sarif")

    labels_data = json.loads(labels_path.read_text(encoding="utf-8"))
    defects: list[dict[str, Any]] = labels_data.get("defects", [])
    num_defects = len(defects)

    defect_files = [
        anchor_to_root(normalize_uri(d.get("file")))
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

    detected_scanners = {f["scanner"] for f in findings if f.get("scanner")}
    scanners = sorted(detected_scanners or {normalize_tool_id(s) for s in file_stems})
    tools: dict[str, Any] = {}

    for scanner in scanners:
        s_findings = [f for f in findings if f["scanner"] == scanner]
        matched_defects: set[str] = set()
        unique_unmatched_keys: set[tuple[Any, ...]] = set()

        for f in s_findings:
            hit_any = False
            for d in defects:
                if matches_defect(f, d):
                    matched_defects.add(str(d.get("id", "")))
                    hit_any = True
            if not hit_any and in_target_scope(f, set_prefix):
                key = (
                    f.get("file"),
                    f.get("start_line"),
                    f.get("end_line"),
                    f.get("rule_id"),
                    f.get("rule_class"),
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
    write_report_safely(serialized, args.out_path, root)
    print(serialized)


if __name__ == "__main__":
    main()
"""Inspect GitHub Actions workflow path filters without external YAML dependencies."""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path

_PATH_LINE = re.compile(r"^\s*-\s*['\"]?(.+?)['\"]?\s*$")
_PR_TRIGGER = re.compile(r"(?:^|\s)pull_request\s*:", re.MULTILINE)


def collect_pr_workflow_inventory(repo: Path) -> list[tuple[str, list[str]]]:
    """Return (workflow_file, path_patterns) for each pull_request workflow.

    Empty ``path_patterns`` means the workflow has no path filter (runs on every PR).
    """
    root = repo / ".github" / "workflows"
    if not root.is_dir():
        return []
    results: list[tuple[str, list[str]]] = []
    for path in sorted(root.glob("*.yml")) + sorted(root.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        if _PR_TRIGGER.search(text) is None:
            continue
        patterns = _extract_path_patterns(text)
        results.append((path.relative_to(repo).as_posix(), patterns))
    return results


def collect_workflow_path_filters(repo: Path) -> list[tuple[str, list[str]]]:
    """Return (workflow_file, path_patterns) for pull_request workflows that declare paths."""
    return [(workflow, patterns) for workflow, patterns in collect_pr_workflow_inventory(repo) if patterns]


def _extract_path_patterns(text: str) -> list[str]:
    patterns: list[str] = []
    capture = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "paths:":
            capture = True
            continue
        if capture:
            match = _PATH_LINE.match(line)
            if match:
                patterns.append(match.group(1))
                continue
            if stripped and not stripped.startswith("-"):
                capture = False
    return patterns


def any_workflow_matches_files(repo: Path, changed_files: list[str]) -> list[str]:
    """Return workflow files whose path filters match at least one changed file."""
    hits: list[str] = []
    for workflow, patterns in collect_workflow_path_filters(repo):
        if _files_match_patterns(changed_files, patterns):
            hits.append(workflow)
    return hits


def _files_match_patterns(files: list[str], patterns: list[str]) -> bool:
    for rel in files:
        for pattern in patterns:
            if fnmatch.fnmatch(rel, pattern):
                return True
            if pattern.endswith("/**"):
                prefix = pattern[:-3]
                if rel == prefix or rel.startswith(prefix + "/"):
                    return True
    return False
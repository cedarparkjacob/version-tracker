#!/usr/bin/env python3
"""Generate independent patch-style page versions from configured Git paths."""
import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path


def fail(message):
    print(f"page-version-tracker: ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def git_output(args):
    result = subprocess.run(["git", *args], text=True, capture_output=True)
    if result.returncode:
        fail(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def changed_files_by_commit(since):
    revision = f"{since}..HEAD" if since else "HEAD"
    raw = git_output(["log", "--format=COMMIT:%H", "--name-only", "--no-renames", revision])
    commits = []
    current = None
    for line in raw.splitlines():
        if line.startswith("COMMIT:"):
            if current is not None:
                commits.append(current)
            current = []
        elif current is not None and line.strip():
            current.append(line.strip())
    if current is not None:
        commits.append(current)
    return commits


def main():
    config_path = Path(os.environ.get("CONFIG_PATH", ".version-tracker.json"))
    output_path = Path(os.environ.get("OUTPUT_PATH", "public/version-tracker/versions.json"))

    if not config_path.is_file():
        fail(f"registry not found: {config_path}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read registry JSON: {exc}")

    if config.get("schema") != 1 or not isinstance(config.get("pages"), list):
        fail("registry must contain schema: 1 and a pages array")
    if not config["pages"]:
        fail("registry has no pages")

    ids, routes = set(), set()
    prepared = []
    for page in config["pages"]:
        if not isinstance(page, dict):
            fail("each page entry must be an object")
        page_id, route, patterns = page.get("id"), page.get("route"), page.get("paths")
        if not isinstance(page_id, str) or not page_id.strip():
            fail("each page needs a non-empty id")
        if not isinstance(route, str) or not route.startswith("/"):
            fail(f"{page_id}: route must start with /")
        if page_id in ids or route in routes:
            fail(f"duplicate page id or route: {page_id} / {route}")
        ids.add(page_id)
        routes.add(route)
        if not isinstance(patterns, list) or not patterns or not all(isinstance(p, str) and p for p in patterns):
            fail(f"{page_id}: paths must be a non-empty array of repository-relative glob patterns")
        since = page.get("since")
        if since is not None:
            if not isinstance(since, str) or not since.strip():
                fail(f"{page_id}: since must be a commit SHA")
            git_output(["cat-file", "-e", f"{since}^{{commit}}"])
        prepared.append((page, patterns, since))

    results = []
    for page, patterns, since in prepared:
        commits = changed_files_by_commit(since)
        patch = sum(
            1 for changed in commits
            if any(fnmatch.fnmatchcase(name, pattern) for name in changed for pattern in patterns)
        )
        # v01, v02, ... keeps the displayed version a simple per-page patch counter.
        version = f"v{patch:02d}"
        results.append({
            "id": page["id"],
            "route": page["route"],
            "version": version,
            "patch": patch,
            "paths": patterns
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": 1,
        "repository": os.environ.get("GITHUB_REPOSITORY", ""),
        "commit": os.environ.get("GITHUB_SHA", ""),
        "pages": results
    }
    output_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(results)} page version(s) in {output_path}:")
    for page in results:
        print(f"  {page['route']}: {page['version']} ({page['id']})")

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"manifest={output_path.as_posix()}\n")


if __name__ == "__main__":
    main()

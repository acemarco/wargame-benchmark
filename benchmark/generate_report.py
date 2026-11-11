"""Summarize the ten archived runs per scenario in this directory.

Usage: python3 alternative/benchmark/final/generate_report.py
Only Python's standard library is required. Re-run after editing expected.txt files.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from statistics import fmean


RUNS = range(1, 11)
SERVICE_LINE = re.compile(r"  (?:([a-z0-9_.-]+)|'([a-z0-9_.-]+)'|\"([a-z0-9_.-]+)\"):\s*(?:#.*)?$")
SLUG_CHARS = re.compile(r"[^a-z0-9_.-]+")


@dataclass
class RunResult:
    number: int
    duration: float | None
    source: str
    status: str
    selected: set[str] | None
    missing: set[str]
    unexpected: set[str]
    notes: list[str]


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def read_expected(path: Path) -> set[str]:
    names = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(names) != len(set(names)):
        raise ValueError("expected.txt contains duplicate service names")
    if any(not re.fullmatch(r"[a-z0-9_.-]+", name) for name in names):
        raise ValueError("expected.txt contains an invalid Compose service name")
    return set(names)


def compose_services(path: Path) -> set[str]:
    """Read service keys from the repository's generated, two-space Compose YAML."""
    in_services = False
    found = False
    services: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            if line == "services: {}":
                return set()
            if line == "services:":
                if found:
                    raise ValueError("duplicate top-level services key")
                found = in_services = True
                continue
            if in_services:
                in_services = False
            continue
        if not in_services:
            continue
        if line.startswith("  ") and not line.startswith("   "):
            match = SERVICE_LINE.fullmatch(line)
            if match is None:
                raise ValueError(f"unrecognized service key: {line.strip()}")
            name = next(group for group in match.groups() if group is not None)
            if name in services:
                raise ValueError(f"duplicate Compose service: {name}")
            services.add(name)
    if not found:
        raise ValueError("no top-level services mapping")
    return services


def service_key(item: dict) -> str:
    """Mirror derive_service_keys in alternative/src/catalogue/generation/compose.py."""
    uri = item.get("uri")
    card = item.get("card")
    if not isinstance(uri, str) or not isinstance(card, dict):
        raise ValueError("selection card has no URI/card")
    if item.get("kind") not in {"Component", "Resource"} or item.get("type") != "Service":
        raise ValueError(f"selected item is not a service: {uri}")
    deploy = card.get("deploy")
    if not isinstance(deploy, dict):
        raise ValueError(f"service has no deployment details: {uri}")
    build = deploy.get("build")
    if build:
        if not isinstance(build, str):
            raise ValueError(f"invalid build path: {uri}")
        source = PurePosixPath(build.rstrip("/")).name
    else:
        source = uri.rsplit(":", 1)[-1]
        if source.startswith("wargaming-"):
            source = source.removeprefix("wargaming-")
    key = SLUG_CHARS.sub("-", source.lower()).strip("-_.")
    if not key:
        raise ValueError(f"could not derive service name: {uri}")
    return key


def selection_services(run_dir: Path) -> tuple[set[str], str]:
    """Use the recorded service closure, never just its selected root URIs."""
    summary_path = run_dir / "artifacts" / "selected_services.json"
    session_path = run_dir / "responses" / "session-final.json"
    if not session_path.is_file():
        raise ValueError("missing responses/session-final.json (needed for service names)")
    session = read_json(session_path)
    if not isinstance(session.get("selection_report"), dict):
        raise ValueError("no recorded selection result")
    expansion = session.get("expansion")
    if expansion is None:
        if summary_path.is_file() and read_json(summary_path).get("selected_services"):
            raise ValueError("selection summary conflicts with empty session expansion")
        return set(), "selection result (empty)"
    if not isinstance(expansion, dict) or not isinstance(expansion.get("cards"), list):
        raise ValueError("invalid session expansion cards")
    cards = expansion["cards"]
    by_uri = {item.get("uri"): item for item in cards if isinstance(item, dict)}
    if summary_path.is_file():
        summary = read_json(summary_path)
        selected = summary.get("selected_services")
        if not isinstance(selected, list):
            raise ValueError("invalid selected_services.json list")
        uris = [entry.get("uri") for entry in selected if isinstance(entry, dict)]
        if len(uris) != len(selected) or len(set(uris)) != len(uris):
            raise ValueError("invalid or duplicate selected service URI")
        source = "selected_services.json"
    else:
        uris = [item.get("uri") for item in cards if isinstance(item, dict)
                and item.get("kind") in {"Component", "Resource"} and item.get("type") == "Service"]
        source = "session-final.json"
    names = [service_key(by_uri[uri]) for uri in uris if uri in by_uri]
    if len(names) != len(uris) or len(set(names)) != len(names):
        raise ValueError("missing service card or colliding Compose service names")
    return set(names), source


def inspect_run(run_dir: Path, number: int, expected: set[str] | None, expected_error: str | None) -> RunResult:
    notes: list[str] = []
    duration = None
    try:
        value = read_json(run_dir / "run.json")
        if value.get("outcome") in {"blocked", "failed", "report_only"}:
            notes.append(f"Outcome: {value['outcome']}")
        duration = value.get("timings_seconds", {}).get("overall")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration < 0:
            raise ValueError("missing or invalid timings_seconds.overall")
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        duration = None
        notes.append(f"Timing unavailable: {exc}")

    selected = None
    source = "—"
    compose_path = run_dir / "artifacts" / "docker-compose.yml"
    try:
        if compose_path.is_file():
            source = "docker-compose.yml"
            selected = compose_services(compose_path)
        else:
            selected, source = selection_services(run_dir)
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        notes.append(f"Selection unavailable: {exc}")

    if expected_error is not None:
        notes.append(expected_error)
        status = "PENDING" if expected is None and expected_error == "missing expected.txt" else "UNAVAILABLE"
    elif selected is None:
        status = "UNAVAILABLE"
    else:
        status = "MATCH" if selected == expected else "DIFFERENT"
    return RunResult(number, duration, source, status, selected,
                     expected - selected if expected is not None and selected is not None else set(),
                     selected - expected if expected is not None and selected is not None else set(), notes)


def display_names(names: set[str] | None) -> str:
    return ", ".join(f"`{name}`" for name in sorted(names)) if names else ("∅" if names is not None else "—")


def render(root: Path) -> str:
    scenarios = sorted((path for path in root.iterdir() if path.is_dir() and re.fullmatch(r"\d{2}|ground", path.name)),
                       key=lambda path: (path.name == "ground", path.name))
    if not scenarios:
        raise ValueError(f"no scenarios found under {root}")
    lines = ["# Final benchmark report", "",
             "Descriptive summary of archived runs; no statistical hypothesis test is made. Regenerate after editing an `expected.txt` with `python3 alternative/benchmark/final/generate_report.py` from the repository root.", "",
             "Each scenario uses `three/run_01`–`run_10`. Times are `run.json → timings_seconds.overall` in seconds (including health check and artifact copy). The mean uses all ten unrounded values; if any timing is missing, no ten-run mean is reported. Displayed values are rounded to three decimals.",
             "", "Service names are compared as exact, unordered sets. The generated Compose `services` keys take precedence; without Compose, selected roots **and** service dependencies come from the saved selection result, named with the generator's service-key rule. `PENDING` means `expected.txt` has not been supplied; `UNAVAILABLE` means a required input is invalid or no selection was recorded. Missing Compose alone does not make a run unavailable.",
             "", "## Scenario summary", "",
             "| Scenario | Mean overall time (s) | Timings | Matches | Differences | Pending | Unavailable |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    sections: list[str] = []
    for scenario in scenarios:
        expected_path = scenario / "expected.txt"
        expected: set[str] | None = None
        expected_error = None
        if expected_path.is_file():
            try:
                expected = read_expected(expected_path)
            except (OSError, ValueError) as exc:
                expected_error = f"Invalid expected.txt: {exc}"
        else:
            expected_error = "missing expected.txt"
        runs = [inspect_run(scenario / "three" / f"run_{number:02d}", number, expected, expected_error)
                for number in RUNS]
        durations = [run.duration for run in runs if run.duration is not None]
        mean = f"{fmean(durations):.3f}" if len(durations) == len(RUNS) else "—"
        counts = {status: sum(run.status == status for run in runs)
                  for status in ("MATCH", "DIFFERENT", "PENDING", "UNAVAILABLE")}
        lines.append(f"| {scenario.name} | {mean} | {len(durations)}/10 | {counts['MATCH']} | {counts['DIFFERENT']} | {counts['PENDING']} | {counts['UNAVAILABLE']} |")
        sections += [f"### Scenario {scenario.name}", "", f"Expected: {display_names(expected)}" +
                     (f" ({expected_error})" if expected_error else ""), "",
                     "| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |",
                     "| --- | ---: | --- | --- | --- | --- | --- | --- |"]
        for run in runs:
            sections.append(f"| run_{run.number:02d} | {run.duration:.3f}" if run.duration is not None else f"| run_{run.number:02d} | —")
            sections[-1] += (f" | {run.source} | {display_names(run.selected)} | {run.status} | "
                             f"{display_names(run.missing)} | {display_names(run.unexpected)} | {'; '.join(run.notes) or '—'} |")
        sections.append("")
    return "\n".join(lines + ["", "## Per-run results", ""] + sections).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent,
                        help="directory containing scenario folders (default: this script's directory)")
    parser.add_argument("--output", type=Path, help="report path (default: ROOT/report.md)")
    args = parser.parse_args()
    output = args.output or args.root / "report.md"
    output.write_text(render(args.root), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()

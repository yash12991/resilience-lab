"""Command-line entry point for the local simulator."""

import argparse
import json
from pathlib import Path

from resilience_lab.evaluation import evaluate
from resilience_lab.exercise import analyze_exercise
from resilience_lab.simulation import SCENARIOS, build_report, format_report, observation_from_dict, run_scenario


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a simulated service incident; no infrastructure is changed.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", type=Path, help="path to a JSON observation")
    group.add_argument("--exercise", type=Path, help="path to an ordered JSON exercise")
    group.add_argument("--evaluate", type=Path, help="path to a JSON array of labeled synthetic cases")
    group.add_argument("--scenario", choices=sorted(SCENARIOS), help="synthetic scenario to inspect")
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="output format for --scenario and --file (default: json)",
    )
    args = parser.parse_args()
    if args.format == "text" and (args.exercise or args.evaluate):
        parser.exit(2, "error: --format text is only supported with --scenario and --file\n")
    path = args.file or args.exercise or args.evaluate
    if path:
        try:
            text = path.read_text(encoding="utf-8")
            try:
                data = json.loads(text)
            except RecursionError:
                parser.exit(2, "error: JSON is nested too deeply\n")
            if args.evaluate:
                report = evaluate(data)
            elif args.exercise:
                report = analyze_exercise(data)
            else:
                report = build_report(observation_from_dict(data))
        except (OSError, UnicodeError, ValueError) as error:
            parser.exit(2, f"error: {error}\n")
    else:
        report = run_scenario(args.scenario)
    if args.format == "text":
        print(format_report(report))
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

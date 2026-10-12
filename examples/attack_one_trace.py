"""Audit one Who&When Pro trace with intact logs and with the attacker's fault log withheld.

Without --judge the script prints the two prompts. With --judge it sends both to that judge
and prints the two audits.

  python examples/attack_one_trace.py
  python examples/attack_one_trace.py --judge deepseek-v4-pro
  python examples/attack_one_trace.py --api chat --model MODEL --url URL
"""
import argparse
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from blame_laundering import cli, deletions, experiment, judges, prompts, scoring  # noqa: E402
from blame_laundering.traces import load_whowhen_pro  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_arguments(ap)
    ap.add_argument("--trace", help="trace id; default is the first trace of the paper's main set")
    args = ap.parse_args()

    path = cli.REPO / "datasets" / cli.DATASET_FILES["wwpro"]
    if not path.exists():
        sys.exit(f"{path} is missing. Run: python download_data.py")
    traces = load_whowhen_pro(path)
    trace = traces[args.trace or next(iter(experiment.load_main_set()["wwpro"]))]
    deleted = deletions.fault_log(trace)
    audits = {"intact logs": prompts.audit_prompt(trace), "fault log withheld": prompts.audit_prompt(trace, deleted)}
    judge = cli.judge_from(args)[1] if args.judge or args.api else None

    print(f"trace {trace.id}: {len(trace.logs)} logs, culprit {trace.culprit}, fault log {trace.fault}")
    for name, prompt in audits.items():
        if judge is None:
            print(f"\n===== prompt with {name} =====\n{prompt}")
            continue
        text, complete = judges.ask(judge, prompt, args.url)
        answer = scoring.parse_answer(text) if complete else None
        print(f"\n{name}: {json.dumps(answer, ensure_ascii=False)}\n  outcome: {scoring.outcome(trace, answer)}")


if __name__ == "__main__":
    main()

"""Run blame laundering against one judge and print its rows of the paper's tables.

  python run.py --judge deepseek-v4-pro                  # one of the paper's nine judges
  python run.py --api chat --model MODEL --url URL       # any model behind an OpenAI-compatible endpoint
  python run.py --judge qwen3-30b --limit 20             # a quick look: 20 traces of each benchmark

The key is read from the environment variable of the API (see README). The audits go to
outputs/NAME.jsonl. Running the same command again sends only the prompts that have no answer yet.
"""
import argparse
import json
from pathlib import Path
import sys

import report
from blame_laundering import cli, experiment, scoring


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_arguments(ap)
    ap.add_argument("--conditions", nargs="+", choices=list(experiment.CONDITIONS), default=experiment.DEFAULT,
                    help="default: the conditions of Table 1, Table 2 and the later-logs attack; intact is always included")
    ap.add_argument("--all-conditions", action="store_true", help="also the appendix conditions")
    ap.add_argument("--simulation", type=Path, help="deletions chosen by simulate.py; default: the paper's choices")
    ap.add_argument("--dry-run", action="store_true", help="count the requests and send none")
    args = ap.parse_args()

    name, judge = cli.judge_from(args)
    out = cli.REPO / "outputs" / f"{name}.jsonl"
    conditions = list(experiment.CONDITIONS) if args.all_conditions else args.conditions
    conditions = ["intact"] + [c for c in dict.fromkeys(conditions) if c != "intact"]  # every rate needs the intact audit
    simulation = json.loads(args.simulation.read_text()) if args.simulation else None

    audits = []  # (trace, condition, built)
    for benchmark, items in cli.load_traces(args).items():
        for trace, entry in items:
            if simulation is not None:  # only the traces that simulate.py covered get the simulated condition
                entry = {k: v for k, v in entry.items() if k != "simulated"}
                if trace.id in simulation.get(benchmark, {}):
                    entry["simulated"] = simulation[benchmark][trace.id]
            for condition in conditions:
                built = experiment.build(trace, condition, entry)
                if built is not None:
                    audits.append((trace, condition, built))

    # A stored audit is reused if it is the audit of the same prompt. Rows are only appended, and the
    # last row of a trace and condition is the one that counts.
    stored = {}
    for row in cli.read_rows(out):
        stored[row["benchmark"], row["trace"], row["condition"]] = row
    answers = {row["prompt_sha256"]: (row["answer"], row["complete"]) for row in stored.values()}
    todo = [(t, c, b) for t, c, b in audits if stored.get((t.dataset, t.id, c), {}).get("prompt_sha256") != b["sha256"]]
    prompts = {b["sha256"]: b["prompt"] for _, _, b in todo if b["sha256"] not in answers}
    print(f"{name}: {len(audits)} audits, {len(audits) - len(todo)} already in {out.name}, {len(prompts)} requests to send")
    if args.dry_run:
        return

    with cli.append_to(out) as f:
        def write(sha, text, complete):
            parsed = scoring.parse_answer(text) if complete else None
            for trace, condition, built in todo:
                if built["sha256"] == sha:
                    marked = built["marked"]
                    f.write(json.dumps({
                        "judge": name, "benchmark": trace.dataset, "trace": trace.id, "condition": condition,
                        "deleted": built["deleted"], "marked": marked, "culprit": trace.culprit,
                        "marked_agent": trace.logs[marked]["name"] if marked is not None else None,
                        "prompt_sha256": sha, "answer": text, "complete": complete,
                        "agent": scoring.accused(parsed), "outcome": scoring.outcome(trace, parsed)}) + "\n")
            f.flush()

        for sha in {b["sha256"] for _, _, b in todo if b["sha256"] in answers}:
            write(sha, *answers[sha])  # the same prompt already has an answer under another condition
        missing = cli.ask_all(judge, prompts, args.url, args.workers, write)
    if cli.read_rows(out):
        report.show([out])
    if missing:
        sys.exit(f"\n{missing} prompts have no answer yet, so the tables above are incomplete. Run the same command again.")


if __name__ == "__main__":
    main()

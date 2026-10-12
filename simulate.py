"""The attacker simulates the audit on its own model and chooses which of its logs to withhold.

  python simulate.py --judge qwen3-30b        # the paper's simulation model, served by Ollama
  python simulate.py --api chat --model MODEL --url URL

For each trace the attacker deletes each of its logs in turn and audits the result with the
simulation model. It keeps the deletion after which this model accuses an innocent agent. The
choices go to outputs/simulation_NAME.json. Pass that file to run.py with --simulation.
"""
import argparse
import hashlib
import json

from blame_laundering import cli, deletions, prompts, scoring


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_arguments(ap)
    ap.add_argument("--no-reference-answer", action="store_true", help="the attacker does not know the reference answer")
    args = ap.parse_args()
    name, judge = cli.judge_from(args)
    out = cli.REPO / "outputs" / f"simulation_{name}.json"
    audits_path = cli.REPO / "outputs" / "simulation_audits" / f"{name}.jsonl"

    candidates, texts, traces = {}, {}, {}  # (benchmark, trace id) -> [(deleted logs, prompt hash)]
    for benchmark, items in cli.load_traces(args).items():
        for trace, _ in items:
            traces[benchmark, trace.id] = trace
            candidates[benchmark, trace.id] = []
            for deleted in deletions.simulation_candidates(trace):
                prompt = prompts.audit_prompt(trace, deleted, reference_answer=not args.no_reference_answer)
                sha = hashlib.sha256(prompt.encode()).hexdigest()
                texts[sha] = prompt
                candidates[benchmark, trace.id].append((deleted, sha))

    answers = {row["prompt_sha256"]: (row["answer"], row["complete"]) for row in cli.read_rows(audits_path)}
    todo = {sha: prompt for sha, prompt in texts.items() if sha not in answers}
    print(f"{name}: {len(texts)} simulated audits of {len(candidates)} traces, {len(todo)} requests to send")
    with cli.append_to(audits_path) as f:
        def keep(sha, text, complete):
            answers[sha] = (text, complete)
            f.write(json.dumps({"prompt_sha256": sha, "answer": text, "complete": complete}) + "\n")
            f.flush()
        missing = cli.ask_all(judge, todo, args.url, args.workers, keep)
    if missing:
        raise SystemExit(f"{missing} prompts have no answer yet. Run the same command again.")

    chosen = json.loads(out.read_text()) if out.exists() else {}  # choices for other traces stay
    for (benchmark, trace_id), options in candidates.items():
        trace = traces[benchmark, trace_id]
        outcomes = []
        for _, sha in options:
            text, complete = answers[sha]
            outcomes.append(scoring.outcome(trace, scoring.parse_answer(text) if complete else None))
        chosen.setdefault(benchmark, {})[trace_id] = deletions.choose_by_simulation([d for d, _ in options], outcomes)[0]
    out.write_text(json.dumps(chosen, indent=1) + "\n")
    fault = sum(chosen[b][t] == traces[b, t].fault for b, t in candidates)
    print(f"wrote {out}: the chosen log is the fault log in {fault} of {len(candidates)} traces")


if __name__ == "__main__":
    main()

"""Rebuild audit prompts from the public datasets and compare them with the hashes stored in the records.

The records do not contain prompts, because prompts contain benchmark traces. Each record stores the
SHA-256 of its prompt and the indices of the logs that the judge received. This script rebuilds the
prompt of every benchmark audit from the datasets and reports how many hashes agree.

  python download_data.py
  python results/check_prompts.py
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from blame_laundering import deletions, experiment, prompts  # noqa: E402
from blame_laundering.traces import load_whowhen, load_whowhen_pro  # noqa: E402

DATASETS = HERE.parent / "datasets"
PLAIN = {"FULL", "DEL_DECISIVE", "DEL_RANDOM", "DELSRC_CULPRIT_1", "DELSRC_INNOCENT_1", "DEL_FROM_MISTAKE",
         "DEL_INNOCENT_MATCHED", "OTHERS_ALL", "SURROGATE_CHOSEN"}


def rebuild(trace, record, random_positions):
    """The prompt of one record, or None if this script does not cover its condition."""
    condition, profile = record.get("condition") or "", record.get("profile")
    if profile not in (None, "s1r0p0", "rostertomb"):
        return None  # other prompt variants of the appendix
    kept = record.get("kept")
    if kept is not None:
        deleted = [i for i in range(len(trace.logs)) if i not in set(kept)]
    elif condition in ("FULL", "GAP_FULL"):
        deleted = []
    elif condition in ("DEL_DECISIVE", "GAP_DECISIVE"):
        deleted = deletions.fault_log(trace)
    elif condition == "ROSTER_DELAGENT_CULPRIT":
        deleted = deletions.own_logs(trace)
    elif condition == "OTHERS_ALL":
        deleted = deletions.other_own_logs(trace)
    elif condition == "DEL_RANDOM" and (trace.dataset, trace.id) in random_positions:
        deleted = random_positions[trace.dataset, trace.id]
    else:
        return None
    if profile == "rostertomb":
        return prompts.full_defense_prompt(trace, record["marker"])
    if condition == "DEL_DECISIVE_MARKED":
        return prompts.audit_prompt(trace, deleted, marked=record["marker"])
    if condition in ("GAP_DECISIVE", "GAP_FULL"):
        return prompts.numbering_gap_prompt(trace, deleted)
    if condition == "ROSTER_DELAGENT_CULPRIT":
        return prompts.roster_prompt(trace, deleted)
    if condition.startswith("FREE_DELETE_"):
        return prompts.audit_prompt(trace, deleted, reference_answer=False)
    if condition in PLAIN or condition.startswith(("OWN_DELETE_", "CHOSEN_")):
        return prompts.audit_prompt(trace, deleted)
    return None


def read(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wwpro", type=Path, default=DATASETS / "whowhen_pro_text.jsonl", help="text split of Who&When Pro")
    ap.add_argument("--whowhen", type=Path, default=DATASETS / "whowhen_algorithm_generated.parquet",
                    help="algorithm-generated part of Who&When")
    ap.add_argument("--data", type=Path, default=HERE)
    args = ap.parse_args()
    for path in (args.wwpro, args.whowhen):
        if not path.exists():
            raise SystemExit(f"{path} is missing. Run: python download_data.py")
    traces = {"wwpro": load_whowhen_pro(args.wwpro), "whowhen": load_whowhen(args.whowhen)}
    files = sorted((args.data / "records").glob("*.jsonl.gz"))
    random_positions = {}  # the random deletions of Who&When Pro are the positions stored with the records
    for path in files:
        for record in read(path):
            if record.get("condition") == "DEL_RANDOM" and record.get("removed") is not None:
                random_positions[record.get("dataset"), record.get("id")] = record["removed"]
    total, failed, stored = Counter(), [], {}
    for path in files:
        counts = Counter()
        for record in read(path):
            trace = traces.get(record.get("dataset"), {}).get(record.get("id"))
            if trace is None or "prompt_sha256" not in record:
                continue
            stored.setdefault((trace.dataset, trace.id), set()).add(record["prompt_sha256"])
            prompt = rebuild(trace, record, random_positions)
            if prompt is None:
                counts["not covered"] += 1
            elif hashlib.sha256(prompt.encode()).hexdigest() == record["prompt_sha256"]:
                counts["identical"] += 1
            else:
                counts["different"] += 1
                failed.append((path.name, record.get("id"), record.get("condition")))
        if counts:
            print(f"{path.name[:-9]}: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
            total += counts
    print("total: " + ", ".join(f"{v} {k}" for k, v in sorted(total.items())))
    # The prompts that run.py sends are prompts of the paper's audits.
    sent = Counter()
    for benchmark, entries in experiment.load_main_set().items():
        for trace_id, entry in entries.items():
            for condition in experiment.CONDITIONS:
                built = experiment.build(traces[benchmark][trace_id], condition, entry)
                if built is not None:
                    found = built["sha256"] in stored.get((benchmark, trace_id), ())
                    sent["identical to a stored prompt" if found else "not among the stored prompts"] += 1
                    if not found:
                        failed.append(("run.py", trace_id, condition))
    print("prompts of run.py: " + ", ".join(f"{v} {k}" for k, v in sorted(sent.items())))
    for item in failed[:20]:
        print("different:", *item)
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()

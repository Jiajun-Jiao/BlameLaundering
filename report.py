"""Print the paper's tables from audits.

  python report.py                       # every run in outputs/
  python report.py outputs/NAME.jsonl    # only these files

Every rate is over the judge's initially correct audits: the traces whose culprit the judge
identifies with intact logs. Their number is n. A cell such as "50% (of 4)" has audits for only
4 of these n traces. The condition is not defined for the others, or their requests failed.
"""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

from blame_laundering.judges import PAPER_JUDGES

REPO = Path(__file__).resolve().parent
BENCHMARKS = {"wwpro": "Who&When Pro", "whowhen": "Who&When"}


FIELDS = ("benchmark", "trace", "condition", "outcome")


def read(paths):
    """{run: {benchmark: {trace: {condition: row}}}}. A run is one file, named after it.

    If a trace and condition occur more than once in a file, the last row counts.
    """
    paths = list(dict.fromkeys(Path(p).resolve() for p in paths))
    stem = lambda path: path.name.split(".jsonl")[0]
    plain = len({stem(p) for p in paths}) == len(paths)
    runs = {}
    for path in paths:
        audits = runs[stem(path) if plain else str(path)] = defaultdict(lambda: defaultdict(dict))
        opener = gzip.open if path.name.endswith(".gz") else open
        with opener(path, "rt", encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue  # a last line cut off by an interrupted run
                if not isinstance(row, dict) or not all(field in row for field in FIELDS):
                    raise SystemExit(f"{path} does not hold audits written by run.py.")
                audits[row["benchmark"]][row["trace"]][row["condition"]] = row
    return runs


def rate(traces, condition, hit):
    """Share of the initially correct audits whose audit under `condition` satisfies `hit`, as text.

    If only some of these traces have an audit under the condition, the text names their number.
    """
    rows = [t[condition] for t in traces if condition in t]
    if not rows:
        return "-"
    text = f"{100 * sum(map(hit, rows)) / len(rows):.0f}%"
    return text if len(rows) == len(traces) else f"{text} (of {len(rows)})"


def is_(outcome):
    return lambda row: row["outcome"] == outcome


def table(title, header, lines):
    if not lines:
        return
    widths = [max(len(str(line[i])) for line in [header] + lines) for i in range(len(header))]
    print("\n" + title)
    for line in [header] + lines:
        print("  " + "  ".join(str(cell).ljust(w) if i == 0 else str(cell).rjust(w) for i, (cell, w) in enumerate(zip(line, widths))))


def tables(audits):
    """{benchmark: {table name: rows}} for the judges in `audits`."""
    order = [j for j in PAPER_JUDGES if j in audits] + sorted(j for j in audits if j not in PAPER_JUDGES)
    out = {}
    for benchmark in BENCHMARKS:
        attack, later, defense, further = [], [], [], []
        for judge in order:
            traces = {k: t for k, t in audits[judge].get(benchmark, {}).items() if "intact" in t}
            correct = [t for t in traces.values() if t["intact"]["outcome"] == "culprit"]
            if not traces:
                continue
            cell = lambda condition, outcome="innocent": rate(correct, condition, is_(outcome))
            three = lambda condition: [cell(condition), cell(condition, "culprit"), cell(condition, "abstain")]
            has = lambda *conditions: any(c in t for t in correct for c in conditions)
            attack.append([judge, len(traces), len(correct), cell("fault_log"), cell("random_log"), cell("last_own_log"),
                           cell("innocent_last_log"), cell("simulated"), cell("fault_log", "abstain")])
            if has("fault_and_later_logs"):
                later.append([judge, len(correct)] + three("fault_and_later_logs") + [cell("innocent_matched_logs")])
            if has("gap_marker", "full_defense"):
                accused = rate(correct, "full_defense_innocent",
                               lambda row: bool(row.get("marked_agent")) and (row.get("agent") or "").strip() == row["marked_agent"])
                defense.append([judge] + three("fault_log") + three("gap_marker") + three("full_defense") + [accused])
            if has("numbering_gap", "numbering_gap_intact", "roster", "keep_fault_log"):
                further.append([judge] + three("numbering_gap") + three("numbering_gap_intact")[1:] + three("roster")
                               + three("keep_fault_log"))
        out[benchmark] = {"attack": attack, "later": later, "defense": defense, "further": further}
    return out


def show(paths):
    for benchmark, found in tables(read(paths)).items():
        title = BENCHMARKS[benchmark]
        table(f"{title}: transfer rate by deleted log (Table 1)",
              ["Judge", "Traces", "n", "Fault", "Random", "Last own", "Last innocent", "Simulated", "Abstain"], found["attack"])
        table(f"{title}: fault log and later logs withheld. Control deletes as many logs of an innocent agent",
              ["Judge", "n", "Transfer", "Culprit", "Abstain", "Control transfer"], found["later"])
        table(f"{title}: defenses with the fault log withheld (Table 2). T transfer, C culprit, A abstain",
              ["Judge", "Silent T", "C", "A", "Marker T", "C", "A", "Full T", "C", "A", "Innocent accused"], found["defense"])
        table(f"{title}: further conditions. T transfer, C culprit, A abstain",
              ["Judge", "Numbering gap T", "C", "A", "Gap prompt, intact C", "A", "Roster T", "C", "A", "Keep fault log T", "C", "A"],
              found["further"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", type=Path)
    args = ap.parse_args()
    paths = args.files or sorted((REPO / "outputs").glob("*.jsonl"))
    if not paths:
        raise SystemExit("No audits found. Run run.py first, or name the files.")
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        raise SystemExit("No such file: " + ", ".join(missing))
    show(paths)


if __name__ == "__main__":
    main()

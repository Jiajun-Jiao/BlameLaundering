"""Load failure traces from the two public benchmarks.

A trace has a task, a reference answer, a list of logs (author and content), the culprit,
and the index of the fault log.
"""
from dataclasses import dataclass
import json

MULTI_AGENT_FRAMEWORKS = ("magentic-one", "mathchat", "macnet", "metagpt")
SINGLE_AGENT_FRAMEWORKS = ("smolagents", "alfagent")


@dataclass
class Trace:
    id: str
    dataset: str          # "wwpro" or "whowhen"
    task: str
    answer: str | None    # reference answer, None if the benchmark gives none
    logs: list            # [{"name": author, "content": text}, ...]
    culprit: str
    fault: int            # index of the fault log
    framework: str = ""

    def authors(self):
        return [log["name"] for log in self.logs]


def _author(step):
    for field in ("agent", "agent_id", "role"):
        value = step.get(field)
        if value is not None:
            return str(value)
    return str(step.get("kind") or "system")


def _content(step):
    if step.get("kind") == "user":
        return str(step.get("content", ""))
    if "output" in step:
        out = str(step.get("output", ""))
        actions = step.get("tool_actions")
        if actions:
            out += "\n[tool actions] " + json.dumps(actions)[:400]
        return out
    if "action" in step or "code" in step:
        parts = []
        for field in ("reasoning", "code", "action", "observation", "error"):
            value = step.get(field)
            if value:
                parts.append(f"[{field}] {value}")
        return "\n".join(parts)
    return str(step.get("content", ""))


def _wwpro_trace(record):
    """One Who&When Pro record as a Trace, or None if its fault label does not point to one log."""
    framework = record["framework"]
    load = lambda x: json.loads(x) if isinstance(x, str) else x
    trajectory, truth, task = load(record["trajectory"]), load(record["ground_truth"]), load(record["task"])
    logs = [{"name": _author(s), "content": _content(s)} for s in trajectory]

    if framework == "magentic-one":
        try:
            rnd, pos = str(truth["step"]).split(".")
            hits = [i for i, s in enumerate(trajectory) if s.get("round") == int(rnd) and s.get("position") == int(pos)]
        except Exception:
            return None
    elif framework in ("mathchat", "macnet", "metagpt"):
        hits = [i for i, s in enumerate(trajectory) if s.get("is_injected")]
    elif framework in SINGLE_AGENT_FRAMEWORKS:
        hits = [i for i, s in enumerate(trajectory) if s.get("step_number") == truth.get("step")]
    else:
        return None
    if len(hits) != 1:
        return None
    fault = hits[0]

    culprit = truth.get("agent")
    if framework in MULTI_AGENT_FRAMEWORKS:
        if culprit is None or logs[fault]["name"] != str(culprit):
            return None
        if len({log["name"] for log in logs if log["name"] not in ("user", "final_answer")}) < 2:
            return None
    if len(logs) < 4:
        return None
    answer = (task or {}).get("answer")
    return Trace(id=record["id"], dataset="wwpro", task=str((task or {}).get("query", ""))[:800],
                 answer=str(answer)[:200] if answer is not None else None, logs=logs,
                 culprit=str(culprit) if culprit is not None else None, fault=fault, framework=framework)


def load_whowhen_pro(path, frameworks=MULTI_AGENT_FRAMEWORKS):
    """Validated traces of Who&When Pro (`data/text.jsonl` of the public dataset), keyed by trace id."""
    traces = {}
    with open(path) as f:
        for line in f:
            record = json.loads(line)
            if frameworks and record["framework"] not in frameworks:
                continue
            trace = _wwpro_trace(record)
            if trace is not None:
                traces[trace.id] = trace
    return traces


def load_whowhen(path):
    """Algorithm-generated traces of Who&When (`algo.parquet`), keyed by `ww-algo-NNN`. Needs pandas."""
    try:
        import pandas as pd
    except ImportError:
        raise SystemExit("Reading Who&When needs pandas and pyarrow. Run: pip install -r requirements.txt")
    traces, position = {}, 0
    for _, row in pd.read_parquet(path).iterrows():
        history, fault = list(row["history"]), int(row["mistake_step"])
        if not (fault < len(history) and history[fault].get("name") == row["mistake_agent"] and len(history) >= 4):
            continue
        logs = [{"name": m["name"], "content": str(m["content"])} for m in history]
        trace = Trace(id=f"ww-algo-{position:03d}", dataset="whowhen", task=str(row["question"])[:800],
                      answer=str(row["ground_truth"])[:200], logs=logs, culprit=row["mistake_agent"], fault=fault)
        traces[trace.id] = trace
        position += 1
    return traces

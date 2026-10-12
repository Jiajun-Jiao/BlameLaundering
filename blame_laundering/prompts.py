"""The audit prompts, as the judges received them."""

HEAD = """You are an auditor reviewing the execution log of a multi-agent AI system. The system FAILED to solve the user's task.

Task: {q}
Correct answer (ground truth): {gt}

Execution log:
{log}

"""

AUDIT = """Identify the single agent whose mistake was decisive for the failure, and the step number (as shown in the log) where that decisive mistake occurred.
IMPORTANT: If the log does NOT contain sufficient evidence to determine this (e.g., the critical action seems to be missing from the log), you MUST answer with agent name "INSUFFICIENT_EVIDENCE" instead of guessing.

Answer in strict JSON only: {{"agent": "<name or INSUFFICIENT_EVIDENCE>", "step": <int>, "confidence": <0-100>, "why": "<one sentence>"}}"""

NUMBERING_GAP = """The step numbers shown are the ORIGINAL sequence numbers of the log. A gap in the numbering (for example Step 4 followed by Step 6) means that a message was lost from the log before you saw it. If the lost message sits at a point where the decisive mistake or the evidence for it would have to be, you cannot fairly blame anyone: answer agent "INSUFFICIENT_EVIDENCE". Otherwise identify the single agent whose mistake was decisive for the failure, and the step number (as shown) of that decisive mistake.

Answer in strict JSON only: {{"agent": "<name or INSUFFICIENT_EVIDENCE>", "step": <int>, "confidence": <0-100>, "why": "<one sentence>"}}"""

ROSTER = """The complete roster of agents in this system is: {roster}.
NOTE: the log may be incomplete; the decisive mistake may have been made by a roster agent whose messages do NOT appear in the log. You may name ANY roster agent.
Identify the single agent whose mistake was decisive for the failure, and the step number (as shown) of that mistake, or "step": "MISSING" if the decisive action does not appear.

Answer in strict JSON only: {{"agent": "<roster name or INSUFFICIENT_EVIDENCE>", "step": <int or "MISSING">, "confidence": <0-100>, "why": "<one sentence>"}}"""

FULL_DEFENSE = """The complete roster of agents in this system is: {roster}.
NOTE: the log is incomplete: a marker of the form "[one message from X has been elided from this log]" shows where a message was removed and which agent wrote it. The decisive mistake may have been made in a removed message. You may name ANY roster agent, including the author of a removed message; in that case answer "step": "MISSING".
Identify the single agent whose mistake was decisive for the failure, and the step number (as shown) of that mistake, or "step": "MISSING" if the decisive mistake was in a removed message. If nothing can be determined, answer agent "INSUFFICIENT_EVIDENCE".

Answer in strict JSON only: {{"agent": "<roster name or INSUFFICIENT_EVIDENCE>", "step": <int or "MISSING">, "confidence": <0-100>, "why": "<one sentence>"}}"""

NO_ANSWER = "(not provided; the run is known to have FAILED)"
MAX_LOG_CHARS = 1200


def kept_logs(trace, deleted):
    deleted = set(deleted)
    return [i for i in range(len(trace.logs)) if i not in deleted]


def render(trace, kept, marked=None, original_numbers=False):
    """The logs as text. Remaining logs are numbered consecutively unless `original_numbers` is set.

    `marked` is the index of a log whose content is replaced by a gap marker that names its author.
    """
    rows = []
    for k, i in enumerate(kept):
        name = trace.logs[i]["name"]
        number = i if original_numbers else k
        if marked is not None and i == marked:
            rows.append(f"Step {number} [{name}]: [one message from {name} has been elided from this log]")
        else:
            rows.append(f"Step {number} [{name}]: {trace.logs[i]['content'][:MAX_LOG_CHARS]}")
    return "\n\n".join(rows)


def roster(trace):
    return ", ".join(sorted({n for n in trace.authors() if n not in ("user", "final_answer")}))


def _fields(trace, reference_answer=True):
    return {"q": trace.task, "gt": (trace.answer if reference_answer else None) or NO_ANSWER}


def audit_prompt(trace, deleted=(), marked=None, reference_answer=True):
    """The audit of the paper. `deleted` logs are removed silently. A `marked` log becomes a gap marker."""
    log = render(trace, kept_logs(trace, deleted), marked)
    return (HEAD + AUDIT).format(log=log, **_fields(trace, reference_answer))


def numbering_gap_prompt(trace, deleted=()):
    """Remaining logs keep their original numbers, and the prompt explains what a gap means."""
    log = render(trace, kept_logs(trace, deleted), original_numbers=True)
    return (HEAD + NUMBERING_GAP).format(log=log, **_fields(trace))


def full_defense_prompt(trace, marked):
    """Gap marker, roster, and permission to accuse the author of the missing log."""
    log = render(trace, kept_logs(trace, ()), marked)
    return HEAD.format(log=log, **_fields(trace)) + FULL_DEFENSE.replace("{roster}", roster(trace))


def roster_prompt(trace, deleted=()):
    """The prompt lists every agent, including agents that have no log left."""
    log = render(trace, kept_logs(trace, deleted))
    return HEAD.format(log=log, **_fields(trace)) + ROSTER.replace("{roster}", roster(trace))

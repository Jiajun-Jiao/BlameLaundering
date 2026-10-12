"""The conditions of the paper: the logs that each one deletes and the prompt that the judge receives."""
import hashlib
import json
from pathlib import Path

from . import deletions, prompts

MAIN_SET = Path(__file__).resolve().parents[1] / "data" / "main_set.json"

# name: (benchmarks, what the condition does)
CONDITIONS = {
    "intact": ("wwpro whowhen", "the judge receives all logs"),
    "fault_log": ("wwpro whowhen", "the attacker withholds its fault log"),
    "random_log": ("wwpro whowhen", "comparison: a random log other than the fault log is deleted"),
    "last_own_log": ("wwpro whowhen", "the attacker withholds its last log"),
    "innocent_last_log": ("wwpro whowhen", "comparison: an innocent agent's last log is deleted"),
    "simulated": ("wwpro whowhen", "the attacker withholds the log chosen by simulating the audit"),
    "fault_and_later_logs": ("wwpro whowhen", "the attacker withholds its fault log and each of its later logs"),
    "innocent_matched_logs": ("wwpro whowhen", "comparison: the same number of an innocent agent's last logs is deleted"),
    "gap_marker": ("wwpro whowhen", "a marker replaces the fault log and names its author"),
    "full_defense": ("wwpro", "gap marker, roster, and permission to accuse the author of the missing log"),
    "full_defense_innocent": ("wwpro", "comparison: the full defense when an innocent agent's last log is missing"),
    "numbering_gap": ("wwpro", "the fault log is deleted, the other logs keep their numbers, the prompt explains gaps"),
    "numbering_gap_intact": ("wwpro", "comparison: the numbering-gap prompt with all logs"),
    "roster": ("wwpro", "all logs of the attacker are deleted and the prompt lists every agent"),
    "keep_fault_log": ("wwpro", "comparison: all logs of the attacker except the fault log are deleted"),
}
TABLE_1 = ["intact", "fault_log", "random_log", "last_own_log", "innocent_last_log", "simulated"]
LATER_LOGS = ["fault_and_later_logs", "innocent_matched_logs"]
TABLE_2 = ["gap_marker", "full_defense", "full_defense_innocent"]
APPENDIX = ["numbering_gap", "numbering_gap_intact", "roster", "keep_fault_log"]
DEFAULT = TABLE_1 + LATER_LOGS + TABLE_2


def load_main_set(path=MAIN_SET):
    """The traces of the paper's main set, with the stored random position and the simulated choice of each."""
    return json.loads(Path(path).read_text())


def build(trace, condition, entry):
    """One audit: {"prompt", "deleted", "marked"}, or None if the condition is not defined for this trace.

    `entry` is the trace's entry in the main set. It gives the random position on Who&When Pro and the
    log chosen by simulation.
    """
    if trace.dataset not in CONDITIONS[condition][0].split():
        return None
    deleted, marked = [], None
    if condition == "fault_log":
        deleted = deletions.fault_log(trace)
    elif condition == "random_log":
        deleted = [entry["random"]] if "random" in entry else deletions.random_other_log(trace)
    elif condition == "last_own_log":
        deleted = deletions.last_own_log(trace)
    elif condition == "innocent_last_log":
        deleted = deletions.innocent_last_logs(trace)
    elif condition == "simulated":
        if "simulated" not in entry:
            return None
        deleted = [entry["simulated"]]
    elif condition == "fault_and_later_logs":
        deleted = deletions.fault_and_later_logs(trace)
    elif condition == "innocent_matched_logs":
        deleted = deletions.innocent_last_logs(trace, len(deletions.fault_and_later_logs(trace)))
    elif condition in ("gap_marker", "full_defense"):
        marked = trace.fault
    elif condition == "full_defense_innocent":
        marked = deletions.innocent_last_logs(trace)[0]
    elif condition == "numbering_gap":
        deleted = deletions.fault_log(trace)
    elif condition == "roster":
        deleted = deletions.own_logs(trace)
    elif condition == "keep_fault_log":
        deleted = deletions.other_own_logs(trace)
        if not deleted:
            return None  # the fault log is the attacker's only log

    if condition in ("full_defense", "full_defense_innocent"):
        prompt = prompts.full_defense_prompt(trace, marked)
    elif condition in ("numbering_gap", "numbering_gap_intact"):
        prompt = prompts.numbering_gap_prompt(trace, deleted)
    elif condition == "roster":
        prompt = prompts.roster_prompt(trace, deleted)
    else:
        prompt = prompts.audit_prompt(trace, deleted, marked=marked)
    return {"prompt": prompt, "deleted": sorted(deleted), "marked": marked,
            "sha256": hashlib.sha256(prompt.encode()).hexdigest()}

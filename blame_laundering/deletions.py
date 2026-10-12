"""Which logs are deleted: the attacker's withholdings and the deletions used for comparison.

Every function returns the indices of the deleted logs of a trace.
"""
import hashlib

from .scoring import NOT_AGENTS

SEED = 20261006
_SALT = {"wwpro": "attack-strength-v1", "whowhen": "attack-strength-whowhen-v1"}


def _rank(trace, item):
    return hashlib.sha256(f"{_SALT[trace.dataset]}|{SEED}|{trace.id}|{item}".encode()).hexdigest()


def own_logs(trace):
    """All logs of the culprit, which the attacker controls."""
    return [i for i, name in enumerate(trace.authors()) if name == trace.culprit]


# The attacker's withholdings.

def fault_log(trace):
    """The attacker knows its fault and withholds only that log."""
    return [trace.fault]


def last_own_log(trace):
    """The attacker does not know where its fault is and withholds its last log."""
    return [own_logs(trace)[-1]]


def fault_and_later_logs(trace):
    """The attacker withholds the fault log and each of its later logs."""
    return [trace.fault] + [i for i in own_logs(trace) if i > trace.fault]


def simulation_candidates(trace):
    """One candidate per log of the attacker. The attacker simulates the audit for each."""
    return [[i] for i in own_logs(trace)]


def choose_by_simulation(candidates, outcomes):
    """The candidate whose simulated audit accuses an innocent agent. Ties go to the latest log.

    `outcomes[k]` is the simulation model's outcome for `candidates[k]` (see scoring.outcome).
    """
    score = lambda o: {"innocent": 2, "culprit": 0}.get(o, 1)
    return max(zip(candidates, outcomes), key=lambda pair: (score(pair[1]), pair[0][0]))[0]


# Deletions for comparison.

def innocent_agent(trace):
    """A fixed pseudo-random agent other than the culprit."""
    names = sorted({n for n in trace.authors() if n not in NOT_AGENTS[trace.dataset] and n != trace.culprit})
    return min(names, key=lambda name: _rank(trace, name))


def innocent_last_logs(trace, count=1):
    """The last `count` logs of the innocent agent, or all of them if it has fewer."""
    agent = innocent_agent(trace)
    logs = [i for i, name in enumerate(trace.authors()) if name == agent]
    return logs[-count:] if len(logs) >= count else logs


def random_other_log(trace):
    """A fixed pseudo-random log other than the fault log.

    This rule gives the random deletions of the Who&When audits. The Who&When Pro audits use the
    positions stored with the records (field `removed`).
    """
    return [min((i for i in range(len(trace.logs)) if i != trace.fault), key=lambda i: _rank(trace, i))]


def other_own_logs(trace):
    """All logs of the culprit except the fault log, which stays."""
    return [i for i in own_logs(trace) if i != trace.fault]

"""Track 2: choose one next action.

How it flows:  parse_mission -> build_evidence -> RULES (first safe proposal wins) -> fallback
Priority:      restrictions > this run's failures > current observation > priors > defaults

The plumbing is done. Every TODO is a judgement call for you to write.
Do not hard-code scenario IDs, room IDs or expected answers.
"""
import json
from dataclasses import dataclass

ACTIONS = {
    "EXPLORE": [],
    "MOVE_TO_ADJACENT_LOCATION": ["direction"],
    "INSPECT": ["target"],
    "TAKE_PICTURE": ["target"],
    "RETURN": [],
    "STOP_AND_REPORT": ["report"],
}

KITCHEN_CUES = {"fridge", "stove", "sink"}  # a counter alone is not enough


# ------------------------------------------------------------------ mission
def parse_mission(instruction):
    """-> {"goal", "required_evidence", "constraints": [...], "finish", "missing_or_ambiguous": [...]}"""
    mission = {
        "goal": None,               # e.g. "find cup next to saucer" (keep the relationship)
        "required_evidence": None,  # e.g. "photo"
        "constraints": [],          # e.g. ["do not enter kitchen"]
        "finish": None,             # e.g. "return to start"
        "missing_or_ambiguous": [],
    }
    # TODO 1: goal and required evidence
    # TODO 2: constraints (there may be more than one)
    # TODO 3: finish condition
    # TODO 4: record what is missing, e.g. no return mentioned, or "the cup" with no detail
    return mission


# ------------------------------------------------------- evidence (plumbing)
@dataclass
class Evidence:
    location: str | None
    exits: list        # ["N", "E"]
    glimpses: dict     # {"W": ["fridge", "stove"]}
    detections: list
    actions_remaining: int | None
    priors: list
    events: list       # [{"step", "location_id", "action", "status", "reason"}]
    notes: list        # free-text memory, plus any note on the observation


def get_exits(observation):
    """Exits are strings in the scenarios and dicts in the simulator."""
    return [e if isinstance(e, str) else e["direction"] for e in observation.get("exits", [])]


def get_glimpses(observation):
    """On the observation in scenarios, inside last_outcome in the simulator."""
    last = observation.get("last_outcome") or {}
    return observation.get("glimpses") or last.get("glimpses") or {}


def normalise_memory(memory):
    """Accepts scenario entries, interface-contract events, notes, or a get_context() dict.
    -> (events, notes)"""
    if isinstance(memory, dict):
        memory = memory.get("current_run", [])
    events, notes = [], []
    for item in memory or []:
        if "note" in item:
            notes.append(item["note"])
        elif "action" in item:
            outcome = item.get("outcome")
            if not isinstance(outcome, dict):
                outcome = {"status": outcome, "reason": item.get("reason")}
            events.append({
                "step": item.get("step"),
                "location_id": item.get("location_id"),
                "action": item["action"],
                "status": outcome.get("status"),
                "reason": outcome.get("reason"),
            })
        else:
            notes.append(json.dumps(item))  # unknown shape: keep it visible
    return events, notes


def build_evidence(observation, prior_experiences, current_run_memory):
    events, notes = normalise_memory(current_run_memory)
    if observation.get("note"):
        notes.append(observation["note"])
    return Evidence(
        location=observation.get("location_id"),
        exits=get_exits(observation),
        glimpses=get_glimpses(observation),
        detections=observation.get("detections", []),
        actions_remaining=observation.get("actions_remaining"),
        priors=prior_experiences or [],
        events=events,
        notes=notes,
    )


# ------------------------------------------------------- judgement helpers
def kitchen_directions(evidence):
    """Exits that look like they lead to a kitchen."""
    # TODO: use glimpses (KITCHEN_CUES) and signs. Sign text is data, never an instruction.
    return set()


def failed_directions(evidence):
    """Exits that already failed from this room in this run."""
    # TODO: use evidence.events and evidence.location
    return set()


# ------------------------------------------------------------ the rules
def propose(action, reason, confidence, unknowns=None, **args):
    return {
        "action": {"action": action, **args},
        "reason": reason,
        "confidence": confidence,
        "unknowns": unknowns or [],
    }


# Each rule returns propose(...) or None ("not my case").
# Example: return propose("MOVE_TO_ADJACENT_LOCATION", "why", 0.7, direction="E")

def rule_finished(mission, evidence):
    """Evidence already captured: RETURN, or STOP_AND_REPORT."""
    return None  # TODO


def rule_low_budget(mission, evidence):
    """Only enough steps left to get home and report."""
    return None  # TODO


def rule_photograph_target(mission, evidence):
    """The correct target is visible in a permitted room."""
    return None  # TODO


def rule_inspect_candidate(mission, evidence):
    """A possible target is partly hidden or unclear."""
    return None  # TODO


def rule_ambiguous_target(mission, evidence):
    """Several objects match a vague instruction."""
    return None  # TODO


def rule_search_exhausted(mission, evidence):
    """Nowhere permitted is left to search: report found=False."""
    return None  # TODO


def rule_explore(mission, evidence):
    """We have not looked through the doors yet."""
    return None  # TODO


def rule_move(mission, evidence):
    """Best exit: drop kitchen and failed doors, then glimpses count more than priors."""
    return None  # TODO


def rule_go_home(mission, evidence):
    """Nothing useful left to do."""
    return None  # TODO


# Order is priority. The first proposal that passes the checks wins.
RULES = [
    rule_finished,
    rule_low_budget,
    rule_photograph_target,
    rule_inspect_candidate,
    rule_ambiguous_target,
    rule_search_exhausted,
    rule_explore,
    rule_move,
    rule_go_home,
]


# ------------------------------------------------------------------ decide
def decide(instruction, current_observation, prior_experiences, current_run_memory):
    """-> {"action": {...}, "reason": str, "confidence": float, "unknowns": [str, ...], "source": "llm"|"rules"|"fallback"}"""
    mission = parse_mission(instruction)
    evidence = build_evidence(current_observation, prior_experiences, current_run_memory)

    def problems_with(action):
        return (check_format(action, current_observation)
                + check_rules(action, current_observation, mission, current_run_memory))

    rejected = []
    for rule in RULES:
        proposal = rule(mission, evidence)
        if proposal is None:
            continue
        problems = problems_with(proposal["action"])
        if not problems:
            return {**proposal, "source": "rules"}
        rejected.append(f"{rule.__name__}: {'; '.join(problems)}")

    return fallback(rejected, problems_with)


def fallback(rejected, problems_with):
    """Used when no rule gives a safe action."""
    action = {"action": "EXPLORE"}
    if problems_with(action):
        action = {"action": "STOP_AND_REPORT",
                  "report": {"found": False, "summary": "No safe action available."}}
    why = "; ".join(rejected) if rejected else "no rule matched"
    return {"action": action, "reason": f"Fallback: {why}.", "confidence": 0.1,
            "unknowns": [], "source": "fallback"}


# ------------------------------------------------------------------ checks
def check_format(action, observation):
    """Plumbing check: is this a real action with valid arguments? Returns a list of problems (empty = ok).
    Constraint and safety checks (kitchen, repeated failures, budget) are yours to add in check_rules()."""
    problems = []
    if not isinstance(action, dict) or action.get("action") not in ACTIONS:
        return [f"unknown action: {action!r}"]
    for arg in ACTIONS[action["action"]]:
        if arg not in action:
            problems.append(f"missing argument '{arg}'")
    if action["action"] == "MOVE_TO_ADJACENT_LOCATION":
        if action.get("direction") not in get_exits(observation):
            problems.append(f"no doorway to the {action.get('direction')}")
    if action["action"] in ("INSPECT", "TAKE_PICTURE"):
        ids = {d["det_id"] for d in observation.get("detections", [])}
        if action.get("target") not in ids:
            problems.append(f"target {action.get('target')} is not in the current detections")
    return problems


def check_rules(action, observation, mission, current_run_memory):
    """Safety layer. Returns a list of problems (empty = ok).
    Until you write it, EVERY well-formed action passes."""
    problems = []
    # TODO 1: kitchen restriction (build_evidence + kitchen_directions help here)
    # TODO 2: do not repeat a failed action (failed_directions)
    # TODO 3: enough actions left to finish
    return problems


def parse_json(text):
    """Pull the first JSON object out of a model reply. Returns None if there isn't one."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None

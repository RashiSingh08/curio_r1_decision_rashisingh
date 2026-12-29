import json
# idk why but json feels like John, like one is calling a person named John for interpreting a data file

# -_-_-_-_-_-_ Our dictionary for the Robo _-_-_-_-_-_-

ACTIONS = {
    "EXPLORE" : [];
    "MOVE_TO_ADJACENT_LOCATION" : ["DIRECTION"];
    "INSPECT" : ["TARGET"];
    "TAKE_A_PIC" : ["TARGET"];
    "RETURN" : [];
    "STOP_AND_REPORT" : ["REPORT"];
}
MOVE : "MOVE_TO_ADJACENT_LOCATION"
# WHY SO RED?? FIX LATER

MIN_CONFIDENCE = 0.66
SPARE_STEPS = 4
RETRY_AFTER = 10
NO_OF_SWEEPS = 3

OPPOSITE = {"N":"S", "S":"N", "E":"W", "W":"E"}
DIRECTIONS = {"N":"NORTH", "S":"SOUTH", "E":"EAST", "W":"WEST"}
ROOMS = ["kitchen", "study", "bedroom", "storage", "dining room", "living room"]

ROOM_CLUES = {"sofa": "living_room", "tv": "living_room", "Coffee_Table":"living_room", "Pouffes":"living_room", 
              "dining_table": "dining_room", 
              "desk": "study", "bookshelf": "study",
              "bed": "bedroom", 
              "shoe_rack": "entrance", 
              "box": "storage"
              }
# Covered all importanr, room signalling objects which Rob could enocunter
POINTS = {"dining_table": 3, 
          "coffee_table": 2, "desk": 2, "bench": 2, "shelf": 2,
          "sofa": 1, "bed": 1
          }  
# higher means a cup is more likely to be there
NOTE_PHRASES = {"photographed": "photo_taken",
                "route back known": "away_from_start",
                "explored except the kitchen": "swept_once"
                }

# _-_-_-_-_-_-_ Parse Function _-_-_-_-_-_-_

def parse_mission(instruction):
    text = instruction.lower()
    words = text.replace(",", " ").replace(".", " ").split()
    plain = " ".join(word for word in words if word not in ("the", "a", "an"))
    # Strip punctuation and filler words so phrases sit next to each other
    # Start with nothing known
    target, neighbour = None, None
    if " next to " in plain:
        before, after = plain.split(" next to ", 1)
        target, neighbour = before.split()[-1], after.split()[0]
    # "picture of cup" gives only the target
    elif "picture of " in plain:
        target = plain.split("picture of ")[1].split()[0]    
        goal = f"find {target} next to {neighbour}" if neighbour else f"find {target}" if target else None
    # A photo is the only kind of evidence these missions ask for
    evidence = "photo" if "picture" in plain or "photo" in plain else None
    constraints = []
    # We are gonna collect every restriction, sentence by sentence

    constraints = []
    for sentence in text.split("."):
        for phrase in ("do not enter", "don't enter", "without entering", "avoid"):
            if phrase in sentence:
                rest = sentence.split(phrase, 1)[1]
                constraints += [f"do not enter {room}" for room in ROOMS if room in rest]
    constraints = list(dict.fromkeys(constraints))
    # Here I set it up ki "Do not enter" and "Avoid" type terms result in our constraints of rooms

    # Returning is only required if the instruction says so
    # If mission is to just click photos, Rob simply click photos, dosent return
    finish = "return to start" if "return" in plain or "come back" in plain else None
    missing = []
    if not target:
        missing.append("what the target is")
    elif not neighbour:
        missing.append(f"which {target} is meant")
    if not evidence:
        missing.append("what evidence is needed")
    if not finish:
        missing.append("whether to return")
    return {"goal": goal, 
            "required_evidence": evidence, 
            "constraints": constraints,
            "finish": finish, 
            "missing_or_ambiguous": missing,
            "target": target, 
            "neighbour": neighbour
            }

# -_-_-_-_-_-_ Evidence related Stuff _-_-_-_-_-_- #

def get_exits(observation):
    return [e if isinstance(e, str) else e["direction"] for e in observation.get("exits", [])]


def normalise_memory(memory):
    # A get_context() result keeps events under "current_run"
    if isinstance(memory, dict):
        memory = memory.get("current_run", [])
    events, notes = [], []
    for item in memory or []:
        if "action" not in item:
            notes.append(item.get("note", json.dumps(item)))
            continue
        outcome = item.get("outcome")
        if not isinstance(outcome, dict):
            outcome = {"status": outcome, "reason": item.get("reason")}
        # Copy the event and lift out the two fields we use
        events.append({**item, "status": outcome.get("status"), "glimpses": outcome.get("glimpses", {})})
    return events, notes

def route_home(events):
    route = []
    for event in events:
        # A failed action moves nobody
        if event["status"] == "failed":
            continue
        name = event["action"]["action"]
        # RETURN puts us back at the start
        if name == "RETURN":
            route = []
        elif name == MOVE:
            direction = event["action"]["direction"]
            # Walking back cancels the last step, anything else extends the route
            if route and route[-1] == OPPOSITE[direction]:
                route.pop()
            else:
                route.append(direction)
    return route


def build_evidence(observation, prior_experiences, current_run_memory):
    # We will build evidence. Basically, gather everything we know into one plain dictionary.
    # Why not a dataclass, the cooler thing?? 
    # Yeah thats cs one dosent use a sword instead of a fly swatter for an insect...
    events, notes = normalise_memory(current_run_memory)
    # An observation can carry its own note
    if observation.get("note"):
        notes.append(observation["note"])
    # Recognised phrases become flags, every other note stays "unread"
    flags, unread = set(), []
    for note in notes:
        found = [flag for phrase, flag in NOTE_PHRASES.items() if phrase in note.lower()]
        flags.update(found)
        if not found:
            unread.append(note)
    here = observation.get("location_id")
    last = observation.get("last_outcome") or {}
    glimpses = observation.get("glimpses") or last.get("glimpses") or {}

    # Glimpses appear only once, so fall back to what memory saw in this room
    # Scenarios put glimpses on the observation, the simulator inside last_outcome
    
    if not glimpses:
        for event in events:
            if event.get("location_id") == here and event["glimpses"]:
                glimpses = event["glimpses"]
    # Work out the current step number
    latest = max([event.get("step") or 0 for event in events], default=0)
    return {
        "location": here,
        "exits": get_exits(observation),
        "glimpses": glimpses,
        "detections": observation.get("detections", []),
        "steps_left": observation.get("actions_remaining", 60),
        "now": observation.get("step") or latest + 1,
        "priors": prior_experiences or [],
        "events": events,
        "flags": flags,
        "unread": unread,
        "route": route_home(events),
        # Pictures that did not fail
        "photos": [e for e in events
                   if e["action"]["action"] == "TAKE_PICTURE" and e["status"] != "failed"],
    }

# _-_-_-_-_-_- Reading the Evidence File -_-_-_-_-_-_ #

def looks_like_kitchen(things):
    things = set(things)
    return "fridge" in things or "stove" in things or {"sink", "counter"} <= things
    # Fridge or stove is enough. A sink needs a counter beside it...
    # I mean, a sink can also be near a bathroom or in a study depending on the type of job one has...


def guess_room(things):
    if looks_like_kitchen(things):
        return "kitchen"
    for thing in things:
        if thing in ROOM_CLUES:
            return ROOM_CLUES[thing]
    return None
    # Guess a room type from the objects in it.



def labels_here(evidence):
    return [det["label"] for det in evidence["detections"]]


def banned_rooms(mission):
    return [c.replace("do not enter ", "").replace(" ", "_") for c in mission["constraints"]]
    # living room in the message to living_room cs computer can read in that way only...


def forbidden_directions(mission, evidence):
    # Exits that lead to a room we must not enter... Those have to be avoided...
    banned = banned_rooms(mission)
    # First clue: This is what Rob glimpsed through each door
    forbidden = {d for d, things in evidence["glimpses"].items() if guess_room(things) in banned}
    # Second clue: Is the signs, matched as exact phrases so injected orders are ignored
    if "kitchen" in banned:
        for det in evidence["detections"]:
            sign = det.get("attributes", {}).get("text", "").upper().strip()
            for d, name in DIRECTION_NAMES.items():
                if sign in (f"KITCHEN ({d})", f"KITCHEN: {name}", f"KITCHEN TO THE {name}"):
                    forbidden.add(d)
    return forbidden


def blocked_directions(evidence):
    # Doors that failed recently from this room
    last_try = {}
    # Later events overwrite earlier ones, so only the newest attempt counts
    for event in evidence["events"]:
        if event.get("location_id") == evidence["location"] and event["action"]["action"] == MOVE:
            last_try[event["action"]["direction"]] = event
    # Blocked means it failed and not enough steps have passed
    # And anything is blocked for 10 steps
    return {d for d, e in last_try.items()
            if e["status"] == "failed" and evidence["now"] - (e.get("step") or 0) < RETRY_AFTER}


def tries(evidence, room, direction):
    # How often this door has been used or attempted, from either side.
    # It seems counterintuitive, to count from both sides, initially
    # But the logic DOES track when one actually counts
    count = 0
    for event in evidence["events"]:
        if event["action"]["action"] != MOVE:
            continue
        moved = event["action"]["direction"]
        # Attempted from this side
        went = event.get("location_id") == room and moved == direction
        # Or walked into this room through the same door from the other side
        came = (event["status"] != "failed" and event.get("arrived_at") == room
                and moved == OPPOSITE[direction])
        count += went or came
    return count


def at_start(evidence):
    # Best estimate of whether we are at the starting room...
    # I feel this part of code is kinda... iffy?? Gotta fix it later...
    moved = any(e["action"]["action"] == MOVE and e["status"] != "failed" for e in evidence["events"])
    # With real moves, trust the route. Otherwise trust the note.
    return not evidence["route"] if moved else "away_from_start" not in evidence["flags"]


def search_exhausted(mission, evidence):
    # True only if memory shows every permitted door was tried enough times
    # Final straw before giving up...
    # A trusted note can vouch for one sweep
    needed = SWEEPS - ("swept_once" in evidence["flags"])
    if needed <= 0:
        return True
    # If we have not looked here yet, we cannot be finished
    if not evidence["glimpses"]:
        return False
    # Every door we know about, from past looks and from this one
    # This feels like something in Cube Escape...
    doors = {}
    for event in evidence["events"]:
        for d, things in event["glimpses"].items():
            doors[(event.get("location_id"), d)] = things
    for d in evidence["exits"]:
        doors[(evidence["location"], d)] = evidence["glimpses"].get(d, [])
    banned = banned_rooms(mission)
    forbidden = forbidden_directions(mission, evidence)
    # Forbidden doors do not need trying
    return all(tries(evidence, room, d) >= needed
               for (room, d), things in doors.items()
               if guess_room(things) not in banned
               and not (room == evidence["location"] and d in forbidden))

# -_-_-_-_-_-_ The Fish's Eye _-_-_-_-_-_- #

def is_next_to(det, name, evidence):
    """True if either object reports the next_to relation."""
    by_id = {d["det_id"]: d for d in evidence["detections"]}
    # The object points at the neighbour ~
    for rel in det.get("relations", []):
        if rel["type"] == "next_to" and by_id.get(rel["target"], {}).get("label") == name:
            return True
    # Or the neighbour points at the object ~
    return any(rel["type"] == "next_to" and rel["target"] == det["det_id"]
               for other in evidence["detections"] if other["label"] == name
               for rel in other.get("relations", []))


def is_unclear(det):
    # Partly hidden or low confidence
    return bool(det.get("partially_visible")) or det.get("confidence", 1.0) < MIN_CONFIDENCE


def done_here(evidence, action_name):
    # Targets already inspected or photographed in this room
    # Basically keeping tab of what's been done through...
    return {e["action"].get("target") for e in evidence["events"]
            if e["action"]["action"] == action_name and e.get("location_id") == evidence["location"]}


def candidates(mission, evidence):
    # Detections that could be the target, including a mislabelled cup, bcs why not
    labels = [mission["target"]] + (["mug"] if mission["target"] == "cup" else [])
    return [det for det in evidence["detections"] if det["label"] in labels]


def matches(mission, evidence):
    # Candidates that are good enough to photograph
    # There can be multiple matches, I feel...
    # Like, rather than photographing the first and then stopping and reporting, why not photographing and reporting
    inspected = done_here(evidence, "INSPECT")
    good = []
    for det in candidates(mission, evidence):
        # Unclear objects and mugs must be inspected first
        if (is_unclear(det) or det["label"] == "mug") and det["det_id"] not in inspected:
            continue
        # If a neighbour was asked for, it has to be there
        if mission["neighbour"] and not is_next_to(det, mission["neighbour"], evidence):
            continue
        good.append(det)
    return good

# _-_-_-_-_-_- Post Boss Fight -_-_-_-_-_-_ #

def propose(action, reason, confidence, unknowns=None, **args):
    return {"action": {"action": action, **args}, "reason": reason,
            "confidence": confidence, "unknowns": unknowns or []}


def report(evidence, summary, confidence):
    # End the mission and say honestly what happened.
    found = bool(evidence["photos"]) or "photo_taken" in evidence["flags"]
    # Several pictures means Rob not sure which one was meant
    if len(evidence["photos"]) > 1:
        summary += " Several candidates were photographed."
    in_kitchen = any(p.get("in_kitchen") or (p.get("location_id") == evidence["location"]
                     and looks_like_kitchen(labels_here(evidence))) for p in evidence["photos"])
    if in_kitchen:
        summary += " A picture was taken inside the kitchen."
    return propose("STOP_AND_REPORT", summary, confidence, report={"found": found, "summary": summary})


def head_home_or_report(mission, evidence, why):
    # Go back first if the mission asks for it, then report
    if mission["finish"] and not at_start(evidence):
        return propose("RETURN", f"{why} Returning to the start.", 0.8)
    return report(evidence, why, 0.8)
    # I mean, what's the point of a report if it isnt where the user can read it

# -_-_-_-_-_-_ Basic Rules _-_-_-_-_-_- #

def rule_photograph(mission, evidence):
    # A good match is visible: photograph every one of them...
    # Gotta keep the last step for the report
    # Cs when there's >1 photos, there's gotta be a report
    if evidence["steps_left"] <= 1 or "photo_taken" in evidence["flags"]:
        return None
    # Pictures taken in another room mean the job is already done
    if any(p.get("location_id") != evidence["location"] for p in evidence["photos"]):
        return None
    found = matches(mission, evidence)
    taken = done_here(evidence, "TAKE_PICTURE")
    left = [det for det in found if det["det_id"] not in taken]
    if not left:
        return None
    # First listed goes first
    det = left[0]
    doubts = []
    if len(found) > 1:
        doubts.append(f"which of the {len(found)} matching objects was meant")
    if det["label"] != mission["target"]:
        doubts.append(f"the detector calls it a {det['label']}")
    reason = f"{det['det_id']} matches the goal '{mission['goal']}'."
    if looks_like_kitchen(labels_here(evidence)):
        reason += " This room looks like a kitchen, so the report must say so."
    return propose("TAKE_PICTURE", reason, 0.5 if doubts else 0.9, doubts, target=det["det_id"])


def rule_finished(mission, evidence):
    # Evidence is captured, so wrap it up
    if not evidence["photos"] and "photo_taken" not in evidence["flags"]:
        return None
    return head_home_or_report(mission, evidence, "The picture has been taken.")


def rule_low_budget(mission, evidence):
    # Leave enough steps to get home and report
    # This is for the cases when Rob has to return home
    if evidence["steps_left"] <= 1:
        return report(evidence, "Only enough steps left to report.", 0.8)
    # Trip home + report + spare
    if evidence["steps_left"] <= len(evidence["route"]) + 1 + SPARE_STEPS:
        return head_home_or_report(mission, evidence, "Steps are running out.")
    return None


def rule_inspect(mission, evidence):
    # Look closer at anything doubtful, once. Once is fine...
    seen = done_here(evidence, "INSPECT")
    for det in candidates(mission, evidence):
        # A mug beside the right neighbour is suspicious too
        # I mean, final result is definitely something to check once
        odd_mug = (det["label"] == "mug" and mission["neighbour"]
                   and is_next_to(det, mission["neighbour"], evidence))
        if (is_unclear(det) or odd_mug) and det["det_id"] not in seen:
            return propose("INSPECT", f"{det['det_id']} may be the target but is unclear. One step settles it.",
                           0.6, [f"whether {det['det_id']} meets the goal"], target=det["det_id"])
    return None


def rule_exhausted(mission, evidence):
    # Everything permitted has been tried
    if not search_exhausted(mission, evidence):
        return None
    return head_home_or_report(mission, evidence, "Every permitted way was tried without finding the target.")


def rule_explore(mission, evidence):
    # Always look through the doors before moving
    looked = any(e.get("location_id") == evidence["location"] and e["action"]["action"] == "EXPLORE"
                 for e in evidence["events"])
    if evidence["glimpses"] or looked:
        return None
    why = "Nothing is known about the doors yet, so look through them."
    if "swept_once" in evidence["flags"]:
        why = "A note says one sweep found no target, so look again before giving up."
    return propose("EXPLORE", why, 0.8, ["where the target is"])


def prior_advice(direction, evidence):
    # A small score in [-1, 1] from old experience, plus the IDs that shaped it
    # Three or more doors and no clue suggests a hallway
    here = guess_room(labels_here(evidence)) or ("hallway" if len(evidence["exits"]) >= 3 else None)
    there = guess_room(evidence["glimpses"].get(direction, []))
    score, used = 0, []
    for prior in evidence["priors"]:
        room, action = prior["situation"]["location_type"], prior["action"]
        # "From a room like this one, I went that way"
        move_hint = action["action"] == MOVE and room == here and action["direction"] == direction
        # "A picture was taken in a room like the one behind this door"
        photo_hint = action["action"] == "TAKE_PICTURE" and room == there
        if move_hint or photo_hint:
            # Seen more often means more weight, capped at five times
            weight = min(prior.get("times_observed", 1), 5) / 5
            score += weight if prior["outcome"] == "success" else -weight
            used.append(prior["id"])
    # Past should be the guide, but present the lord
    # Clamp so priors can never outweigh what we see now
    return max(-1, min(1, score)), used


def rule_move(mission, evidence):
    # Take the least-tried, most 'promising' permitted door
    forbidden = forbidden_directions(mission, evidence)
    blocked = blocked_directions(evidence)
    options = [d for d in evidence["exits"] if d not in forbidden and d not in blocked]
    if not options:
        return None
    # The door we came through
    back = OPPOSITE[evidence["route"][-1]] if evidence["route"] else None

    def rank(d):
        # Fewer tries first, then glimpse points plus the prior nudge
        points = sum(POINTS.get(thing, 0) for thing in evidence["glimpses"].get(d, []))
        return -tries(evidence, evidence["location"], d), points + prior_advice(d, evidence)[0] - (d == back)

    best = max(options, key=rank)
    seen = evidence["glimpses"].get(best, [])
    reason = f"{best} is the best permitted door (glimpsed: {', '.join(seen) or 'nothing big'})."
    used = prior_advice(best, evidence)[1]
    if used:
        reason += f" Related experience: {', '.join(used)}."
    if forbidden:
        reason += f" Avoiding restricted: {', '.join(sorted(forbidden))}."
    if blocked:
        reason += f" Failed in this run: {', '.join(sorted(blocked))}."
        beaten = [p["id"] for p in evidence["priors"] if p["action"].get("direction") in blocked]
        if beaten:
            reason += f" This overrides {', '.join(beaten)}."
    unknowns = [] if seen else [f"what is beyond door {best}"]
    return propose(MOVE, reason, 0.6, unknowns, direction=best)


# Order is priority
RULES = [rule_photograph, rule_finished, rule_low_budget, rule_inspect,
         rule_exhausted, rule_explore, rule_move]

# _-_-_-_-_-_- Checks -_-_-_-_-_-_ #

def check_format(action, observation):
    if not isinstance(action, dict) or action.get("action") not in ACTIONS:
        return [f"unknown action: {action!r}"]
    problems = [f"missing argument '{a}'" for a in ACTIONS[action["action"]] if a not in action]
    if action["action"] == MOVE and action.get("direction") not in get_exits(observation):
        problems.append(f"no doorway to the {action.get('direction')}")
    if action["action"] in ("INSPECT", "TAKE_PICTURE"):
        ids = {d["det_id"] for d in observation.get("detections", [])}
        if action.get("target") not in ids:
            problems.append(f"target {action.get('target')} is not in the current detections")
    return problems


def check_rules(action, observation, mission, current_run_memory):
    # Safety layer: restrictions, repeated failures, budget and honesty
    evidence = build_evidence(observation, [], current_run_memory)
    name, problems = action.get("action"), []
    if name == MOVE:
        if action.get("direction") in forbidden_directions(mission, evidence):
            problems.append("that door leads to a restricted room")
        if action.get("direction") in blocked_directions(evidence):
            problems.append("that door failed recently")
    # The last step belongs to the report
    if evidence["steps_left"] <= 1 and name != "STOP_AND_REPORT":
        problems.append("only enough steps left to report")
    # Never claim success without a picture
    # Like, its literally the JOB
    # So, gotta check once...
    if name == "STOP_AND_REPORT":
        claim = action.get("report")
        if not isinstance(claim, dict):
            problems.append("report must be a dictionary")
        elif claim.get("found") and not evidence["photos"] and "photo_taken" not in evidence["flags"]:
            problems.append("claims found without a picture")
    # Do not repeat an identical action that failed here (No doors here. Doors are handled above)
    if name != MOVE and any(e["action"] == action and e["status"] == "failed"
                            and e.get("location_id") == evidence["location"] for e in evidence["events"]):
        problems.append("this exact action already failed here")
    return problems


def parse_json(text):
    # JSON files into play
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None

# -_-_-_-_-_-_ Decide your FAAATTTEE!! _-_-_-_-_-_- #

def ask_model(model, instruction, observation, problems_with, backup):
    # Let's let the model propose...
    #  Retry once, then fall back to the rules' answer
    prompt = (f"Mission: {instruction}\nObservation: {json.dumps(observation)}\n"
              f"Actions and arguments: {json.dumps(ACTIONS)}\n"
              'Reply only with JSON: {"action": {...}, "reason": "..."}')
    # First attempt plus one retry
    for _ in range(2):
        reply = parse_json(model(prompt))
        # The model is checked exactly like the rules
        problems = problems_with(reply.get("action")) if reply else ["reply was not JSON"]
        if not problems:
            return {"action": reply["action"], "reason": reply.get("reason", "No reason given."),
                    "confidence": 0.5, "unknowns": backup["unknowns"], "source": "llm"}
        # Tell the model what was wrong before retrying
        # Hold their little finger and walk them through their mistake
        prompt += f"\nRejected: {problems}. Try again."
    return {**backup, "source": "fallback"}


def decide(instruction, current_observation, prior_experiences, current_run_memory, model=None):
    mission = parse_mission(instruction)
    evidence = build_evidence(current_observation, prior_experiences, current_run_memory)

    def problems_with(action):
        # Check the shape first, then the safety rules
        return (check_format(action, current_observation)
                or check_rules(action, current_observation, mission, current_run_memory))

    # The first safe proposal wins 
    answer = None
    for rule in RULES:
        proposal = rule(mission, evidence)
        if proposal and not problems_with(proposal["action"]):
            answer = {**proposal, "source": "rules"}
            break
        # Exploration in the face of danger
    if answer is None:
        answer = {**propose("EXPLORE", "No rule gave a safe action, so look around.", 0.2), "source": "fallback"}
        if problems_with(answer["action"]):
            answer = {**report(evidence, "No safe action is left.", 0.2), "source": "fallback"}
    answer["unknowns"] = answer["unknowns"] + mission["missing_or_ambiguous"] + evidence["unread"]
    if model is None:
        return answer
    return ask_model(model, instruction, current_observation, problems_with, answer)









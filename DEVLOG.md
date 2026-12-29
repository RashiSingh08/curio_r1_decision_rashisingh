## Entry 1 — [TODO: 26-12-2026] — Kit Exploration & Starter Baseline

Reviewed the Curio Round 1 kit layout
Had Claude create me a boilerplate
Used NotebookLM to better understand the material provided by Curio


## Entry 2 - [TODO: 28-12-2026] - Mission Parsing & Evidence Normalization

Implemented parse_mission() to 
- strip punctuation/articles and parse targets, 
- spatial neighbours (next to), 
- photo evidence requirements, 
- sentence-level room bans (do not enter, don't enter, without entering, avoid), 
- return requirements, and missing_or_ambiguous fields.

Implemented normalise_memory(), route_home(), and build_evidence() using plain dictionaries to
- unify observation fields, 
- get_context() memory dicts, 
- action outcomes, 
- step counts, 
- historical glimpses, 
- and recognized memory note phrases (NOTE_PHRASES), 
preserving unrecognized notes in unread.


## Entry 3 — [TODO: 28-12-2026] — Wrote code in -_-_-_-_-_-_ Evidence related Stuff _-_-_-_-_-_- 

- Create a plain dictionary for the evidence file
- get_context() result keeping events under "current_run"
- Code it to focus more on memory than glimpses


## Entry 4 - [TODO: 29-12-2026] - Room Inference, Safety Filtering & Prompt-Injection Defense

- Built forbidden_directions() combining door glimpses with strict exact-phrase sign matching (KITCHEN (D), KITCHEN: NAME, KITCHEN TO THE NAME) so adversarial signs like x4_prompt_injection cannot override room restrictions.
- Added blocked_directions() with a RETRY_AFTER = 10 step cooldown so recent door failures (as in s3_conflicting_experience) override conflicting prior experiences.
- Implement search_exhausted(), at_start(), tries()

## Entry 4 — [TODO: 29-12-2026] — Visual Matching, Inspection & Ambiguity Handling

- Implemented bidirectional is_next_to(), is_unclear() (partially_visible or confidence < 0.66), candidates() (including "mug" when targeting "cup"), and matches()
- Implemented rule_inspect() to spend a single verification step on unclear candidates (handling s7_inspect_or_move) or suspicious mugs adjacent to the target neighbour.
- Updated rule_photograph() and report() to photograph every matching candidate when multiple objects qualify (handling s6_two_cups_ambiguous), flag ambiguity in unknowns and confidence (0.5), and transparently report if a photo was taken inside a kitchen.


## Entry 5 — [TODO: 29-12-2026] — Rule Engine, Prior Scoring, Validator & LLM Wrapper

- Assembled the priority-ordered RULES pipeline (rule_photograph → rule_finished → rule_low_budget → rule_inspect → rule_exhausted → rule_explore → rule_move) with SPARE_STEPS = 4, NO_OF_SWEEPS = 3, and bidirectional doorway counting (tries).
- Added prior_advice() clamped to [-1, 1] and object-glimpse POINTS (dining_table: 3, coffee_table/desk/bench/shelf: 2, sofa/bed: 1) to guide rule_move().
- Implemented check_format(), check_rules(), parse_json(), ask_model() (1 retry with rejection feedback + rule fallback), and top-level decide().


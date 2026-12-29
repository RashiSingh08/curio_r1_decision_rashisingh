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


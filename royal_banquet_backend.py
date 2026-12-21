"""
The Royal Banquet — Backend
============================
Pure game logic: guests, seating constraints, puzzle generation, scoring
persistence. No UI code lives here — royal_banquet_frontend.py handles
rendering and interaction.
"""

import json
import os
import random
import sys



def _data_dir():
    """Per-user writable folder, so scores save even when run as a packaged app."""
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, "RoyalBanquet")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        path = os.getcwd()
    return path


HIGH_SCORE_FILE = os.path.join(_data_dir(), "royal_banquet_highscores.json")
GUESTS = ["Arthur", "Beatrice", "Charles", "Diana", "Edward"]
NUM_SEATS = 5
MAX_HINTS = NUM_SEATS
EMPTY = "[ Empty ]"

AVATARS = {
    "Arthur": "🤴",
    "Beatrice": "👸",
    "Charles": "🎩",
    "Diana": "💎",
    "Edward": "⚔️",
}


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load_high_score():
    if os.path.exists(HIGH_SCORE_FILE):
        try:
            with open(HIGH_SCORE_FILE, "r") as f:
                data = json.load(f)
                return data.get("high_score", 0), data.get("player", "None")
        except Exception:
            return 0, "None"
    return 0, "None"


def save_high_score(score, player_name):
    data = {"high_score": score, "player": player_name}
    try:
        with open(HIGH_SCORE_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"⚠️ Could not save high score: {e}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pos(guest, assignment):
    """Seat index of `guest` in `assignment` (list of NUM_SEATS, name or None)."""
    for i, g in enumerate(assignment):
        if g == guest:
            return i
    return None


def empty_assignment():
    return [None] * NUM_SEATS


# ---------------------------------------------------------------------------
# Constraints
# ---------------------------------------------------------------------------

class Constraint:
    """Base class for a single seating demand from a guest."""

    icon = "•"

    def describe(self):
        raise NotImplementedError

    def relevant_guests(self):
        raise NotImplementedError

    def is_satisfied(self, assignment):
        """True only once the constraint is fully, correctly met."""
        raise NotImplementedError

    def is_potentially_valid(self, assignment):
        """False only once the constraint is provably broken already."""
        raise NotImplementedError

    def __str__(self):
        return f"{self.icon} {self.describe()}"


class Adjacent(Constraint):
    """g1 must (or must not) sit directly beside g2."""

    def __init__(self, g1, g2, want=True):
        self.g1, self.g2, self.want = g1, g2, want
        self.icon = "🤝" if want else "🚫"

    def describe(self):
        verb = "must sit beside" if self.want else "refuses to sit beside"
        return f"{self.g1} {verb} {self.g2}"

    def relevant_guests(self):
        return (self.g1, self.g2)

    def _adjacent(self, assignment):
        p1, p2 = _pos(self.g1, assignment), _pos(self.g2, assignment)
        if p1 is None or p2 is None:
            return None
        return abs(p1 - p2) == 1

    def is_satisfied(self, assignment):
        adj = self._adjacent(assignment)
        return (adj is True) if self.want else (adj is False)

    def is_potentially_valid(self, assignment):
        adj = self._adjacent(assignment)
        if adj is None:
            return True
        return adj == self.want


class SeatEnds(Constraint):
    """g1 must (or must not) occupy one of the two end seats."""

    def __init__(self, g1, want=True):
        self.g1, self.want = g1, want
        self.icon = "🪑" if want else "🙅"

    def describe(self):
        verb = "insists on an end seat" if self.want else "will not sit at an end"
        return f"{self.g1} {verb}"

    def relevant_guests(self):
        return (self.g1,)

    def _at_end(self, assignment):
        p = _pos(self.g1, assignment)
        if p is None:
            return None
        return p in (0, NUM_SEATS - 1)

    def is_satisfied(self, assignment):
        at_end = self._at_end(assignment)
        return (at_end is True) if self.want else (at_end is False)

    def is_potentially_valid(self, assignment):
        at_end = self._at_end(assignment)
        if at_end is None:
            return True
        return at_end == self.want


class SeatOrder(Constraint):
    """g1 must be seated to the left of g2."""

    icon = "➡️"

    def __init__(self, g1, g2):
        self.g1, self.g2 = g1, g2

    def describe(self):
        return f"{self.g1} must sit to the left of {self.g2}"

    def relevant_guests(self):
        return (self.g1, self.g2)

    def is_satisfied(self, assignment):
        p1, p2 = _pos(self.g1, assignment), _pos(self.g2, assignment)
        return p1 is not None and p2 is not None and p1 < p2

    def is_potentially_valid(self, assignment):
        p1, p2 = _pos(self.g1, assignment), _pos(self.g2, assignment)
        if p1 is None or p2 is None:
            return True
        return p1 < p2


class ExactSeat(Constraint):
    """g1 demands one specific seat number."""

    icon = "📍"

    def __init__(self, g1, seat):
        self.g1, self.seat = g1, seat

    def describe(self):
        return f"{self.g1} demands seat #{self.seat + 1}"

    def relevant_guests(self):
        return (self.g1,)

    def is_satisfied(self, assignment):
        return assignment[self.seat] == self.g1

    def is_potentially_valid(self, assignment):
        p = _pos(self.g1, assignment)
        if p is None:
            return assignment[self.seat] in (None, self.g1)
        return p == self.seat


# ---------------------------------------------------------------------------
# Puzzle generation
# ---------------------------------------------------------------------------

def _candidate_clues(solution):
    """All true statements about a solved arrangement, to draw clues from."""
    n = len(solution)
    pool = []

    for i in range(n - 1):
        pool.append(Adjacent(solution[i], solution[i + 1], want=True))

    for i in range(n):
        for j in range(i + 2, n):
            pool.append(Adjacent(solution[i], solution[j], want=False))

    pool.append(SeatEnds(solution[0], want=True))
    pool.append(SeatEnds(solution[-1], want=True))
    for i in range(1, n - 1):
        pool.append(SeatEnds(solution[i], want=False))

    for i in range(n):
        for j in range(i + 1, n):
            pool.append(SeatOrder(solution[i], solution[j]))

    for i in range(n):
        pool.append(ExactSeat(solution[i], i))

    random.shuffle(pool)
    return pool


def generate_puzzle(level):
    """Return (constraints, solution) for the given level.

    Later levels reveal more (still solvable, never contradictory) clues,
    but the clue pool is capped so the puzzle never becomes pure lookup.
    """
    solution = GUESTS[:]
    random.shuffle(solution)

    clue_count = min(3 + level, 8)
    pool = _candidate_clues(solution)

    chosen = []
    covered = set()
    for c in pool:
        if len(chosen) >= clue_count:
            break
        chosen.append(c)
        covered.update(c.relevant_guests())

    # Guarantee every guest is mentioned by at least one clue.
    for c in pool:
        if len(covered) >= len(GUESTS):
            break
        if c not in chosen and any(g not in covered for g in c.relevant_guests()):
            chosen.append(c)
            covered.update(c.relevant_guests())

    return chosen, solution


def first_wrong_seat(assignment, solution):
    """Index of the first seat that differs from the reference seating, or None."""
    for i, (mine, correct) in enumerate(zip(assignment, solution)):
        if mine != correct:
            return i
    return None


def is_solved(constraints, assignment):
    """True if the table is full and EVERY demand is satisfied.

    A puzzle can have several valid seatings, so we validate against the
    demands themselves instead of comparing to one stored answer.
    """
    if any(g is None for g in assignment):
        return False
    return all(c.is_satisfied(assignment) for c in constraints)


def check_partial_constraints(constraints, assignment):
    """assignment: list of NUM_SEATS entries, each a guest name or None."""
    status = []
    for c in constraints:
        if c.is_satisfied(assignment):
            status.append((c, "satisfied"))
        elif c.is_potentially_valid(assignment):
            status.append((c, "pending"))
        else:
            status.append((c, "violated"))
    return status

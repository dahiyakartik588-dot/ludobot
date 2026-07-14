"""
Core Ludo game logic.
Board model:
- Each color has a 51-step path from its entry square around the shared track,
  then a 6-step home column (steps 52-57), then "home" (finished) at step 58.
- Position -1 = in yard (not yet started).
- Position 0-50 = on shared track (51 shared cells total, indices relative to that color's entry).
- Position 51-56 = in home column (6 cells).
- Position 57 = finished (reached home / center).

We use a single global track of 52 cells (0-51), where each color has a fixed
start offset. A token's "global position" = (color_start_offset + local_step) % 52,
for local_step 0-50. Local_step 51-56 = home column (color-specific, not on shared track).
"""

import random

COLORS = ["red", "green", "yellow", "blue"]

# Start offset on the 52-cell shared track for each color (classic layout)
START_OFFSET = {"red": 0, "green": 13, "yellow": 26, "blue": 39}

# Safe cell positions on the shared track (global indices) - start squares + stars
SAFE_GLOBAL = {0, 8, 13, 21, 26, 34, 39, 47}

HOME_COLUMN_LEN = 6
TRACK_LEN = 52
FINISH_STEP = TRACK_LEN + HOME_COLUMN_LEN  # 58 -> local_step == 57 means "on step 57" i.e. finished at 57? use 51..56 home col, 57 finished


class Token:
    def __init__(self, color, idx):
        self.color = color
        self.idx = idx  # which of the 4 tokens for this color (0-3)
        self.pos = -1   # -1 = in yard, 0-50 = local step on track, 51-56 = home column, 57 = finished

    @property
    def finished(self):
        return self.pos == 57

    @property
    def in_yard(self):
        return self.pos == -1

    def global_track_pos(self):
        """Return the global (0-51) track cell this token occupies, or None if not on shared track."""
        if 0 <= self.pos <= 50:
            return (START_OFFSET[self.color] + self.pos) % TRACK_LEN
        return None

    def __repr__(self):
        return f"{self.color}{self.idx}:{self.pos}"


class Player:
    def __init__(self, color):
        self.color = color
        self.tokens = [Token(color, i) for i in range(4)]

    @property
    def all_home(self):
        return all(t.finished for t in self.tokens)


class LudoGame:
    def __init__(self, player_colors):
        """player_colors: list of 2-4 colors from COLORS, in turn order."""
        if not (2 <= len(player_colors) <= 4):
            raise ValueError("Ludo requires 2-4 players")
        for c in player_colors:
            if c not in COLORS:
                raise ValueError(f"Invalid color: {c}")
        self.players = {c: Player(c) for c in player_colors}
        self.turn_order = list(player_colors)
        self.current_idx = 0
        self.last_roll = None
        self.consecutive_sixes = 0
        self.winner = None
        self.log = []

    @property
    def current_color(self):
        return self.turn_order[self.current_idx]

    def roll_dice(self):
        self.last_roll = random.randint(1, 6)
        return self.last_roll

    def movable_tokens(self, color, roll):
        """Return list of token indices for `color` that can legally move with this roll."""
        player = self.players[color]
        movable = []
        for t in player.tokens:
            if t.finished:
                continue
            if t.in_yard:
                if roll == 6:
                    movable.append(t.idx)
                continue
            new_pos = t.pos + roll
            if new_pos <= 57:
                movable.append(t.idx)
        return movable

    def move_token(self, color, token_idx, roll):
        """Move a token; handle captures and finishing. Returns dict describing what happened."""
        player = self.players[color]
        token = player.tokens[token_idx]
        result = {"captured": [], "finished": False, "extra_turn": False}

        if token.in_yard:
            if roll != 6:
                raise ValueError("Can only leave yard on a roll of 6")
            token.pos = 0
        else:
            new_pos = token.pos + roll
            if new_pos > 57:
                raise ValueError("Move overshoots home")
            token.pos = new_pos
            if token.pos == 57:
                result["finished"] = True

        # Capture check: only applies on shared track, not on safe cells, not in home column
        gpos = token.global_track_pos()
        if gpos is not None and gpos not in SAFE_GLOBAL:
            for other_color, other_player in self.players.items():
                if other_color == color:
                    continue
                for ot in other_player.tokens:
                    if ot.finished or ot.in_yard:
                        continue
                    if ot.global_track_pos() == gpos:
                        ot.pos = -1  # sent home
                        result["captured"].append((other_color, ot.idx))

        # Extra turn on rolling a 6 or capturing or finishing a token
        if roll == 6 or result["captured"] or result["finished"]:
            result["extra_turn"] = True

        if player.all_home:
            self.winner = color

        self.log.append((color, token_idx, roll, result))
        return result

    def advance_turn(self, extra_turn=False):
        if extra_turn:
            self.consecutive_sixes += 1
            if self.consecutive_sixes >= 3:
                # three 6's in a row = forfeit turn (classic rule)
                self.consecutive_sixes = 0
                self.current_idx = (self.current_idx + 1) % len(self.turn_order)
        else:
            self.consecutive_sixes = 0
            self.current_idx = (self.current_idx + 1) % len(self.turn_order)

    def state_summary(self):
        return {
            color: [t.pos for t in p.tokens]
            for color, p in self.players.items()
        }

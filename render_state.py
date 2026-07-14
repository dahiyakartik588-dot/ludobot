"""
Renders a LudoGame's current state as a PNG board image.
Depends on ludo_logic.py for position math.
"""

import math
from PIL import Image, ImageDraw, ImageFont
from ludo_logic import LudoGame, START_OFFSET, SAFE_GLOBAL, TRACK_LEN, HOME_COLUMN_LEN

CELL = 40
GRID = 15
SIZE = CELL * GRID
MARGIN = 78  # wide margin fits the cherry-blossom frame + mascot badge
IMG_SIZE = SIZE + MARGIN * 2

RED = (223, 62, 62)
GREEN = (63, 165, 76)
YELLOW = (232, 191, 44)
BLUE = (63, 108, 209)
WHITE = (255, 255, 255)
BLACK = (30, 30, 30)
GREY = (180, 180, 180)
PETAL_PINK_1 = (255, 205, 216)
PETAL_PINK_2 = (255, 176, 195)
PETAL_CENTER = (255, 224, 140)

# theme quadrant palettes
CHERRY_TOP, CHERRY_BOT = (255, 235, 240), (255, 202, 216)
ARCTIC_TOP, ARCTIC_BOT = (235, 250, 255), (198, 228, 245)
OCEAN_TOP, OCEAN_BOT = (205, 238, 255), (110, 182, 224)
DESERT_TOP, DESERT_BOT = (255, 244, 214), (233, 196, 138)

COLOR_RGB = {"red": RED, "green": GREEN, "yellow": YELLOW, "blue": BLUE}

# --- Coordinate maps built once ---

def _build_track_coords():
    """Map each of the 52 shared-track global indices to a (col,row) grid cell.
    Follows the classic Ludo path starting at red's entry (global 0) going clockwise... 
    actually counter/clockwise doesn't matter as long as it's consistent and matches START_OFFSET.
    """
    coords = []
    # Path defined as an ordered walk of 52 cells around the cross, starting at
    # the cell just left of the vertical arm on row 6 (red's entry), moving
    # counterclockwise around the board (up the left arm isn't right -- define explicitly).
    # We hand-list the walk using (col,row) so it visually matches the board drawn earlier.

    # Left arm, row 6, moving right from col 1 to col 5
    for c in range(1, 6):
        coords.append((c, 6))
    # up col 6, rows 5 to 0
    for r in range(5, -1, -1):
        coords.append((6, r))
    # top arm row 0..? -- move right along row 0? Actually classic path goes: after reaching (6,0), go to (7,0)? 
    # Correct classic walk: at (6,0) turn right along row... Let's use the well-known 52-cell path explicitly:
    coords = []
    path = [
        (1,6),(2,6),(3,6),(4,6),(5,6),
        (6,5),(6,4),(6,3),(6,2),(6,1),(6,0),
        (7,0),
        (8,0),(8,1),(8,2),(8,3),(8,4),(8,5),
        (9,6),(10,6),(11,6),(12,6),(13,6),
        (14,6),
        (14,7),
        (14,8),
        (13,8),(12,8),(11,8),(10,8),(9,8),
        (8,9),(8,10),(8,11),(8,12),(8,13),(8,14),
        (7,14),
        (6,14),
        (6,13),(6,12),(6,11),(6,10),(6,9),
        (5,8),(4,8),(3,8),(2,8),(1,8),
        (0,8),
        (0,7),
        (0,6),
    ]
    assert len(path) == 52, f"path has {len(path)} cells, need 52"
    return path

TRACK_COORDS = _build_track_coords()  # index 0 corresponds to global track pos matching red's start offset alignment

# Home column coordinates per color (6 cells, from track entry to center)
HOME_COL_COORDS = {
    "red":    [(1,7),(2,7),(3,7),(4,7),(5,7),(6,7)],
    "green":  [(7,1),(7,2),(7,3),(7,4),(7,5),(7,6)],
    "yellow": [(13,7),(12,7),(11,7),(10,7),(9,7),(8,7)],
    "blue":   [(7,13),(7,12),(7,11),(7,10),(7,9),(7,8)],
}

# Yard slot coordinates (4 per color) within each home quadrant
YARD_COORDS = {
    "red":    [(1.5,1.5),(3.5,1.5),(1.5,3.5),(3.5,3.5)],
    "green":  [(10.5,1.5),(12.5,1.5),(10.5,3.5),(12.5,3.5)],
    "yellow": [(10.5,10.5),(12.5,10.5),(10.5,12.5),(12.5,12.5)],
    "blue":   [(1.5,10.5),(3.5,10.5),(1.5,12.5),(3.5,12.5)],
}


def cell_center(col, row):
    x0 = MARGIN + col * CELL
    y0 = MARGIN + row * CELL
    return x0 + CELL / 2, y0 + CELL / 2


import random

_PETAL_RNG_SEED = 7


def draw_petal(draw, cx, cy, size, color):
    """A simple original 5-petal cherry-blossom flower (no licensed characters)."""
    for i in range(5):
        angle = i * (2 * math.pi / 5) - math.pi / 2
        px = cx + math.cos(angle) * size * 0.55
        py = cy + math.sin(angle) * size * 0.55
        draw.ellipse((px - size * 0.45, py - size * 0.32, px + size * 0.45, py + size * 0.32), fill=color)
    draw.ellipse((cx - size * 0.28, cy - size * 0.28, cx + size * 0.28, cy + size * 0.28), fill=PETAL_CENTER)


def draw_background_frame(draw):
    """Soft pink gradient wash + scattered cherry-blossom petals in the margin band."""
    for y in range(IMG_SIZE):
        t = y / IMG_SIZE
        r = int(255 * (1 - t) + 250 * t)
        g = int(228 * (1 - t) + 240 * t)
        b = int(236 * (1 - t) + 246 * t)
        draw.line([(0, y), (IMG_SIZE, y)], fill=(r, g, b))

    rnd = random.Random(_PETAL_RNG_SEED)
    for _ in range(22):
        x = rnd.uniform(4, IMG_SIZE - 4)
        y = rnd.uniform(4, IMG_SIZE - 4)
        if MARGIN - 6 < x < MARGIN + SIZE + 6 and MARGIN - 6 < y < MARGIN + SIZE + 6:
            continue  # keep the board interior clear
        size = rnd.uniform(9, 15)
        color = rnd.choice([PETAL_PINK_1, PETAL_PINK_2])
        draw_petal(draw, x, y, size, color)


import os as _os

_MASCOT_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "mascot.jpg")
_mascot_circle_cache = {}
PLAYER_IMAGE_PATH = {
    "red": _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "player_red.jpg"),
    "green": _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "player_green.jpg"),
    "yellow": _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "player_yellow.jpg"),
    "blue": _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "player_blue.jpg"),
}


def _load_mascot_circle(diameter, path=_MASCOT_PATH):
    """Load a mascot image once per (path, size), center-cropped to a circle."""
    key = (path, diameter)
    if key in _mascot_circle_cache:
        return _mascot_circle_cache[key]
    if not _os.path.exists(path):
        return None
    img = Image.open(path).convert("RGBA")
    side = min(img.size)
    left = (img.width - side) // 2
    top = 0  # keep top of image (face) rather than dead-center crop
    img = img.crop((left, top, left + side, top + side)).resize((diameter, diameter), Image.LANCZOS)
    mask = Image.new("L", (diameter, diameter), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.ellipse((0, 0, diameter, diameter), fill=255)
    img.putalpha(mask)
    _mascot_circle_cache[key] = img
    return img


def draw_circle_badge(canvas_img, cx, cy, diameter, ring_color=PETAL_PINK_2, path=_MASCOT_PATH):
    mascot = _load_mascot_circle(diameter, path=path)
    if mascot is None:
        return
    draw = ImageDraw.Draw(canvas_img, "RGBA")
    ring_r = diameter // 2 + 4
    draw.ellipse((cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r), fill=(255, 255, 255, 230),
                 outline=ring_color, width=3)
    canvas_img.paste(mascot, (int(cx - diameter / 2), int(cy - diameter / 2)), mascot)


def draw_center_mascot(canvas_img):
    """Large mascot circle over the center finish square, colored triangle corners peeking through."""
    cx = MARGIN + 7.5 * CELL
    cy = MARGIN + 7.5 * CELL
    diameter = int(CELL * 2.6)
    path = _MASCOT_PATH if _os.path.exists(_MASCOT_PATH) else PLAYER_IMAGE_PATH.get("red")
    draw_circle_badge(canvas_img, cx, cy, diameter, ring_color=(255, 255, 255), path=path)


QUADRANT_ANCHOR = {
    "red": (0, 0), "green": (9, 0), "yellow": (9, 9), "blue": (0, 9),
}


def draw_player_quadrant_photos(canvas_img):
    """Each player's own picture sits in the middle of their home yard, right
    where their 4 tokens rest, instead of tucked in the outer corner."""
    diameter = int(CELL * 3.3)  # fits inside the 4x4-cell white token area
    for color, (col0, row0) in QUADRANT_ANCHOR.items():
        cx = MARGIN + (col0 + 3) * CELL   # center of the 4x4 inner square (cols col0+1..col0+4)
        cy = MARGIN + (row0 + 3) * CELL
        draw_circle_badge(canvas_img, cx, cy, diameter, ring_color=COLOR_RGB[color],
                          path=PLAYER_IMAGE_PATH[color])


def draw_corner_mascots(canvas_img):
    """Small mascot badges tucked in each quadrant's outer corner, among the theme art."""
    r = int(CELL * 0.62)
    offset = r + 6
    corners = [
        (MARGIN + offset, MARGIN + offset),                 # top-left (cherry)
        (MARGIN + SIZE - offset, MARGIN + offset),           # top-right (arctic)
        (MARGIN + SIZE - offset, MARGIN + SIZE - offset),    # bottom-right (ocean)
        (MARGIN + offset, MARGIN + SIZE - offset),           # bottom-left (desert)
    ]
    for cx, cy in corners:
        draw_circle_badge(canvas_img, cx, cy, r * 2)


def draw_mascot_badge(canvas_img):
    """Top-right frame badge (kept for backward compatibility, no longer used by default)."""
    diameter = int(MARGIN * 1.55)
    cx = IMG_SIZE - MARGIN // 2 - 4
    cy = MARGIN // 2 + 6
    draw_circle_badge(canvas_img, cx, cy, diameter)


def gradient_rect(draw, box, color_top, color_bottom):
    x0, y0, x1, y1 = box
    height = max(1, int(y1 - y0))
    for i in range(height):
        t = i / height
        r = int(color_top[0] * (1 - t) + color_bottom[0] * t)
        g = int(color_top[1] * (1 - t) + color_bottom[1] * t)
        b = int(color_top[2] * (1 - t) + color_bottom[2] * t)
        draw.line([(x0, y0 + i), (x1, y0 + i)], fill=(r, g, b))


def draw_snowflake(draw, cx, cy, size, color):
    for ang in range(0, 180, 60):
        rad = math.radians(ang)
        dx, dy = math.cos(rad) * size, math.sin(rad) * size
        draw.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=color, width=2)


def draw_fish(draw, cx, cy, size, color):
    draw.ellipse((cx - size, cy - size * 0.55, cx + size, cy + size * 0.55), fill=color)
    draw.polygon([(cx - size, cy), (cx - size * 1.7, cy - size * 0.5), (cx - size * 1.7, cy + size * 0.5)],
                 fill=color)
    draw.ellipse((cx + size * 0.45, cy - size * 0.18, cx + size * 0.6, cy - size * 0.03), fill=BLACK)


def draw_bubble(draw, cx, cy, r, color):
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=2)


def draw_wave(draw, x0, y, width, amplitude, color):
    pts = []
    steps = 24
    for i in range(steps + 1):
        x = x0 + width * i / steps
        yy = y + math.sin(i / steps * math.pi * 2) * amplitude
        pts.append((x, yy))
    draw.line(pts, fill=color, width=3)


def draw_cactus(draw, cx, cy, h, color):
    w = h * 0.32
    draw.rounded_rectangle((cx - w / 2, cy - h, cx + w / 2, cy), radius=w / 2, fill=color)
    arm_h = h * 0.38
    draw.rounded_rectangle((cx - w * 1.3, cy - h * 0.62, cx - w * 0.5, cy - h * 0.62 + arm_h),
                           radius=w / 2.2, fill=color)
    draw.rounded_rectangle((cx + w * 0.5, cy - h * 0.48, cx + w * 1.3, cy - h * 0.48 + arm_h),
                           radius=w / 2.2, fill=color)


def draw_dune(draw, box, color):
    x0, y0, x1, y1 = box
    draw.pieslice((x0 - (x1 - x0) * 0.3, y1 - 30, x1 + (x1 - x0) * 0.1, y1 + 40), 180, 360, fill=color)


def draw_sun(draw, cx, cy, r, color):
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    for ang in range(0, 360, 45):
        rad = math.radians(ang)
        x1 = cx + math.cos(rad) * r * 1.3
        y1 = cy + math.sin(rad) * r * 1.3
        x2 = cx + math.cos(rad) * r * 1.7
        y2 = cy + math.sin(rad) * r * 1.7
        draw.line([(x1, y1), (x2, y2)], fill=color, width=2)


def theme_cherry(draw, box):
    gradient_rect(draw, box, CHERRY_TOP, CHERRY_BOT)
    x0, y0, x1, y1 = box
    rnd = random.Random(1)
    for _ in range(6):
        x = rnd.uniform(x0 + 6, x1 - 6)
        y = rnd.uniform(y0 + 6, y1 - 6)
        draw_petal(draw, x, y, rnd.uniform(8, 13), rnd.choice([PETAL_PINK_1, PETAL_PINK_2]))


def theme_arctic(draw, box):
    gradient_rect(draw, box, ARCTIC_TOP, ARCTIC_BOT)
    x0, y0, x1, y1 = box
    rnd = random.Random(2)
    for _ in range(7):
        x = rnd.uniform(x0 + 6, x1 - 6)
        y = rnd.uniform(y0 + 6, y1 - 6)
        draw_snowflake(draw, x, y, rnd.uniform(6, 10), (255, 255, 255))
    # small iceberg triangle in a corner
    draw.polygon([(x0 + 10, y1 - 10), (x0 + 34, y1 - 42), (x0 + 52, y1 - 10)], fill=(255, 255, 255),
                 outline=(190, 220, 235))


def theme_ocean(draw, box):
    gradient_rect(draw, box, OCEAN_TOP, OCEAN_BOT)
    x0, y0, x1, y1 = box
    rnd = random.Random(3)
    draw_wave(draw, x0, y0 + (y1 - y0) * 0.28, x1 - x0, 5, (255, 255, 255))
    draw_wave(draw, x0, y0 + (y1 - y0) * 0.55, x1 - x0, 4, (255, 255, 255))
    for _ in range(3):
        x = rnd.uniform(x0 + 15, x1 - 15)
        y = rnd.uniform(y0 + 15, y1 - 15)
        draw_fish(draw, x, y, rnd.uniform(7, 10), rnd.choice([(255, 170, 60), (255, 210, 90)]))
    for _ in range(5):
        x = rnd.uniform(x0 + 6, x1 - 6)
        y = rnd.uniform(y0 + 6, y1 - 6)
        draw_bubble(draw, x, y, rnd.uniform(3, 6), (255, 255, 255))


def theme_desert(draw, box):
    gradient_rect(draw, box, DESERT_TOP, DESERT_BOT)
    x0, y0, x1, y1 = box
    draw_dune(draw, box, (222, 178, 110))
    draw_sun(draw, x0 + 24, y0 + 24, 10, (255, 205, 90))
    draw_cactus(draw, (x0 + x1) / 2 + 14, y1 - 14, 34, (95, 150, 90))


THEME_FUNCS = {"red": theme_cherry, "green": theme_arctic, "yellow": theme_ocean, "blue": theme_desert}


def draw_static_board(draw):
    def cell_box(col, row):
        x0 = MARGIN + col * CELL
        y0 = MARGIN + row * CELL
        return x0, y0, x0 + CELL, y0 + CELL

    def fill_cell(col, row, color):
        draw.rectangle(cell_box(col, row), fill=color, outline=BLACK, width=1)

    for col in range(GRID):
        for row in range(GRID):
            fill_cell(col, row, WHITE)

    def draw_home_quadrant(col_start, row_start, color):
        x0, y0, _, _ = cell_box(col_start, row_start)
        _, _, x1, y1 = cell_box(col_start + 5, row_start + 5)
        THEME_FUNCS[color](draw, (x0, y0, x1, y1))
        draw.rectangle((x0, y0, x1, y1), outline=COLOR_RGB[color], width=4)
        pad = CELL
        draw.rectangle((x0 + pad, y0 + pad, x1 - pad, y1 - pad), fill=WHITE, outline=BLACK, width=2)

    draw_home_quadrant(0, 0, "red")
    draw_home_quadrant(9, 0, "green")
    draw_home_quadrant(9, 9, "yellow")
    draw_home_quadrant(0, 9, "blue")

    for c in range(1, 6):
        fill_cell(c, 7, RED)
    for r in range(1, 6):
        fill_cell(7, r, GREEN)
    for c in range(9, 14):
        fill_cell(c, 7, YELLOW)
    for r in range(9, 14):
        fill_cell(7, r, BLUE)

    fill_cell(1, 6, RED)
    fill_cell(8, 1, GREEN)
    fill_cell(13, 8, YELLOW)
    fill_cell(6, 13, BLUE)

    safe_cells = [(2, 6), (6, 2), (8, 6), (12, 8), (6, 12), (8, 12), (6, 8), (12, 6)]

    def draw_star(col, row):
        x0, y0, x1, y1 = cell_box(col, row)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r_out, r_in = CELL * 0.42, CELL * 0.18
        pts = []
        for i in range(10):
            angle = math.pi / 2 + i * math.pi / 5
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(angle), cy - r * math.sin(angle)))
        draw.polygon(pts, fill=GREY, outline=BLACK)

    for c, r in safe_cells:
        draw_star(c, r)

    cx0, cy0, _, _ = cell_box(6, 6)
    _, _, cx1, cy1 = cell_box(8, 8)
    cx_mid, cy_mid = (cx0 + cx1) / 2, (cy0 + cy1) / 2
    draw.polygon([(cx0, cy0), (cx1, cy0), (cx_mid, cy_mid)], fill=GREEN, outline=BLACK)
    draw.polygon([(cx1, cy0), (cx1, cy1), (cx_mid, cy_mid)], fill=YELLOW, outline=BLACK)
    draw.polygon([(cx1, cy1), (cx0, cy1), (cx_mid, cy_mid)], fill=BLUE, outline=BLACK)
    draw.polygon([(cx0, cy1), (cx0, cy0), (cx_mid, cy_mid)], fill=RED, outline=BLACK)

    draw.rectangle((MARGIN, MARGIN, MARGIN + SIZE, MARGIN + SIZE), outline=BLACK, width=3)


def token_pixel_pos(color, pos, slot_idx):
    """Return (x,y) pixel center for a token given its logical pos, offsetting
    slightly if multiple tokens share a cell (stacking)."""
    if pos == -1:
        col, row = YARD_COORDS[color][slot_idx]
        return MARGIN + col * CELL, MARGIN + row * CELL
    elif 0 <= pos <= 50:
        global_idx = (START_OFFSET[color] + pos) % TRACK_LEN
        col, row = TRACK_COORDS[global_idx]
        return cell_center(col, row)
    elif 51 <= pos <= 56:
        col, row = HOME_COL_COORDS[color][pos - 51]
        return cell_center(col, row)
    else:  # finished (57) - stack near center
        col, row = 7, 7
        return cell_center(col, row)


_static_base_cache = None


def get_static_base():
    """Everything that never changes frame-to-frame: background, board, theme
    art, and all 5 photos. Built once and reused for huge animation speedup."""
    global _static_base_cache
    if _static_base_cache is None:
        img = Image.new("RGBA", (IMG_SIZE, IMG_SIZE), WHITE + (255,))
        draw = ImageDraw.Draw(img, "RGBA")
        draw_background_frame(draw)
        draw_static_board(draw)
        draw_player_quadrant_photos(img)
        draw_center_mascot(img)
        _static_base_cache = img
    return _static_base_cache.copy()


def draw_token_on(draw, cx, cy, color, r):
    base = COLOR_RGB[color]
    sh_r = r * 1.02
    draw.ellipse((cx - sh_r + 2, cy - sh_r + 3, cx + sh_r + 2, cy + sh_r + 3), fill=(0, 0, 0, 60))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=base, outline=BLACK, width=2)
    hl_r = r * 0.45
    hl_color = tuple(min(255, c + 70) for c in base)
    draw.ellipse((cx - r * 0.35 - hl_r, cy - r * 0.35 - hl_r,
                  cx - r * 0.35 + hl_r, cy - r * 0.35 + hl_r), fill=hl_color)


def build_frame(game: LudoGame, moving=None):
    """Build a single PIL Image of the board + all tokens.
    `moving`, if given, is (color, token_idx, (px, py)) — draws that one token
    at an explicit pixel position instead of computing it from game state
    (used for in-between animation frames)."""
    img = get_static_base()
    draw = ImageDraw.Draw(img, "RGBA")

    from collections import defaultdict
    buckets = defaultdict(list)
    override_color, override_idx, override_px = (None, None, None)
    if moving:
        override_color, override_idx, override_px = moving

    for color, player in game.players.items():
        for t in player.tokens:
            if color == override_color and t.idx == override_idx:
                continue  # drawn separately below at its override pixel
            if t.finished:
                continue
            x, y = token_pixel_pos(color, t.pos, t.idx)
            buckets[(round(x), round(y))].append((color, t.idx))

    r = CELL * 0.30
    draw_token = lambda cx, cy, color: draw_token_on(draw, cx, cy, color, r)

    for (x, y), toks in buckets.items():
        n = len(toks)
        for i, (color, idx) in enumerate(toks):
            if n == 1:
                ox, oy = 0, 0
            else:
                angle = 2 * math.pi * i / n
                ox = math.cos(angle) * r * 0.5
                oy = math.sin(angle) * r * 0.5
            draw_token(x + ox, y + oy, color)

    if moving:
        draw_token(override_px[0], override_px[1], override_color)

    return img


OUTPUT_SIZE = 480  # smaller final image = faster to generate, upload, and load in Telegram


def render_game(game: LudoGame, out_path="board_state.png"):
    img = build_frame(game).convert("RGB")
    if OUTPUT_SIZE and OUTPUT_SIZE < IMG_SIZE:
        img = img.resize((OUTPUT_SIZE, OUTPUT_SIZE), Image.LANCZOS)
    img.save(out_path, optimize=True)
    return out_path


def render_move_animation(game: LudoGame, color: str, token_idx: int, start_pos: int, end_pos: int,
                           out_path="move.gif"):
    """Render a short GIF of one token sliding/hopping from start_pos to end_pos.
    Call this AFTER game state already reflects the final positions (captures etc.),
    since only the moving token's position is overridden per-frame.
    Optimized: builds the 'everyone except the moving token' layer once, then
    each animation substep only draws the one moving token on a copy of it."""
    hops = [-1, 0] if start_pos == -1 else list(range(start_pos, end_pos + 1))
    substeps = 4
    arc_height = CELL * 0.28
    ANIM_SIZE = 320
    scale = ANIM_SIZE / IMG_SIZE

    def ease(t):
        return t * t * (3 - 2 * t)

    # base layer: board + theme + photos + every OTHER token, built once at full res then scaled down once
    base_full = build_frame(game, moving=(color, token_idx, (-9999, -9999)))  # moving token drawn off-canvas
    base_small = base_full.convert("RGB").resize((ANIM_SIZE, ANIM_SIZE), Image.LANCZOS)

    r_scaled = CELL * 0.30 * scale
    frames = []

    for i in range(len(hops) - 1):
        a, b = hops[i], hops[i + 1]
        pa = token_pixel_pos(color, a, token_idx)
        pb = token_pixel_pos(color, b, token_idx)
        for s in range(substeps):
            raw_t = s / substeps
            t = ease(raw_t)
            px = (pa[0] + (pb[0] - pa[0]) * t) * scale
            py = (pa[1] + (pb[1] - pa[1]) * t) * scale
            py -= math.sin(raw_t * math.pi) * arc_height * scale
            frame = base_small.copy()
            draw = ImageDraw.Draw(frame, "RGBA")
            draw_token_on(draw, px, py, color, r_scaled)
            frames.append(frame)

    final_px, final_py = token_pixel_pos(color, end_pos, token_idx)
    final_frame = base_small.copy()
    draw = ImageDraw.Draw(final_frame, "RGBA")
    draw_token_on(draw, final_px * scale, final_py * scale, color, r_scaled)
    frames.append(final_frame)
    frames.append(final_frame)  # brief hold on the last frame

    # shared palette, no dithering = much faster GIF encoding with barely any visual cost
    palette_frame = frames[0].quantize(colors=96, method=Image.MEDIANCUT)
    quantized = [f.quantize(palette=palette_frame, dither=Image.Dither.NONE) for f in frames]
    quantized[0].save(out_path, save_all=True, append_images=quantized[1:], duration=32, loop=1)
    return out_path


if __name__ == "__main__":
    # quick manual test: create a game, move a few tokens, render
    g = LudoGame(["red", "green", "yellow", "blue"])
    g.move_token("red", 0, 6)
    g.move_token("red", 0, 5)
    g.move_token("green", 0, 6)
    g.move_token("yellow", 0, 6)
    g.move_token("yellow", 1, 6)
    g.move_token("blue", 0, 6)
    g.players["red"].tokens[1].pos = 51
    g.players["green"].tokens[2].pos = 20
    render_game(g, "/mnt/user-data/outputs/board_state_test.png")
    print("rendered")

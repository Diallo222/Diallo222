#!/usr/bin/env python3
"""Conway's Game of Life -> animated SVGs for the profile README. Stdlib only.

  python life.py header  assets/header.svg          # ASCII soup behind the ANSI-shadow name
  python life.py gun     assets/gun.svg             # Gosper glider gun footer (seamless loop)
  python life.py contrib contrib.json out.svg       # contribution graph seeded Life (CI, daily)
  python life.py test                               # self-check
"""
import json
import random
import re
import sys

BG, BORDER, PINK, CYAN, GREY = "#0d1117", "#30363d", "#ec0484", "#00bcd4", "#8b949e"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"


def step(live, w, h, wrap=True):
    """One generation. live: set of (x, y). wrap=False drops cells leaving the board."""
    counts = {}
    for x, y in live:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    nx, ny = x + dx, y + dy
                    if wrap:
                        nx, ny = nx % w, ny % h
                    elif not (0 <= nx < w and 0 <= ny < h):
                        continue
                    counts[(nx, ny)] = counts.get((nx, ny), 0) + 1
    return {c for c, n in counts.items() if n == 3 or (n == 2 and c in live)}


def run(live, w, h, gens, wrap=True):
    frames = [live]
    for _ in range(gens - 1):
        frames.append(step(frames[-1], w, h, wrap))
    return frames


def pattern(rows, ox=0, oy=0):
    return {(ox + x, oy + y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "O"}


def ascii_rows(frames, i, w, h):
    """Glyph by age: + newborn, o young, O adult, @ elder, . freshly dead."""
    cur = frames[i]
    rows = []
    for y in range(h):
        line = []
        for x in range(w):
            c = (x, y)
            if c in cur:
                age = 1
                while age < 6 and i - age >= 0 and c in frames[i - age]:
                    age += 1
                line.append("+oO@@@"[age - 1])
            elif i and c in frames[i - 1]:
                line.append(".")
            else:
                line.append(" ")
        rows.append("".join(line))
    return rows


def frame_anim(i, n, dur):
    """SMIL: frame i of n visible only during its slice of a dur-second loop."""
    a, b = i / n, (i + 1) / n
    if i == 0:
        vals, kt = "visible;hidden", f"0;{b:.4f}"
    elif i == n - 1:
        vals, kt = "hidden;visible", f"0;{a:.4f}"
    else:
        vals, kt = "hidden;visible;hidden", f"0;{a:.4f};{b:.4f}"
    return (f'<animate attributeName="visibility" values="{vals}" keyTimes="{kt}" '
            f'dur="{dur}s" calcMode="discrete" repeatCount="indefinite"/>')


def text_frames(frames, w, h, x0, y0, fs, cw, lh, dur, skip=0):
    """Render frames[skip:] (earlier frames only feed the age glyphs).
    Every glyph gets its own x, so the grid is exact whatever monospace font the viewer has."""
    out = []
    n = len(frames) - skip
    for i in range(n):
        spans = []
        for r, line in enumerate(ascii_rows(frames, i + skip, w, h)):
            xs = [str(x0 + c * cw) for c, ch in enumerate(line) if ch != " "]
            if xs:
                spans.append(f'<tspan x="{" ".join(xs)}" y="{y0 + r * lh}">{line.replace(" ", "")}</tspan>')
        out.append(f'<text visibility="{"visible" if i == 0 else "hidden"}">{frame_anim(i, n, dur)}{"".join(spans)}</text>')
    return f'<g font-family="{MONO}" font-size="{fs}" fill="url(#g)" text-anchor="middle">{"".join(out)}</g>'


def window(w, h, title, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">
<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" x2="{w}" y1="0" y2="0"><stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{CYAN}"/></linearGradient></defs>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="10" fill="{BG}" stroke="{BORDER}"/>
<circle cx="22" cy="20" r="6" fill="#ff5f56"/><circle cx="42" cy="20" r="6" fill="#ffbd2e"/><circle cx="62" cy="20" r="6" fill="#27c93f"/>
<text x="{w // 2}" y="25" text-anchor="middle" fill="{GREY}" font-family="{MONO}" font-size="13">{title}</text>
<line x1="1" y1="40" x2="{w - 1}" y2="40" stroke="{BORDER}"/>
{body}
</svg>
'''


NAME = [  # ANSI Shadow "DIALLO"
    "██████╗ ██╗ █████╗ ██╗     ██╗      ██████╗ ",
    "██╔══██╗██║██╔══██╗██║     ██║     ██╔═══██╗",
    "██║  ██║██║███████║██║     ██║     ██║   ██║",
    "██║  ██║██║██╔══██║██║     ██║     ██║   ██║",
    "██████╔╝██║██║  ██║███████╗███████╗╚██████╔╝",
    "╚═════╝ ╚═╝╚═╝  ╚═╝╚══════╝╚══════╝ ╚═════╝ ",
]


# box-drawing glyph -> edges its double line runs to (W, E, N, S)
BOX = {"═": "WE", "║": "NS", "╗": "WS", "╔": "ES", "╚": "EN", "╝": "WN"}


def ansi_shadow(rows, x0, y0, cw, lh, d=3):
    """Draw ANSI-shadow text as geometry: █ -> rects, ╔═╗ -> double-line paths. Pixel-exact in any font."""
    rects, paths = [], []
    for r, line in enumerate(rows):
        y = y0 + r * lh
        for m in re.finditer("█+", line):
            rects.append(f'<rect x="{x0 + m.start() * cw}" y="{y}" width="{len(m.group()) * cw}" height="{lh}"/>')
        for c, ch in enumerate(line):
            if ch not in BOX:
                continue
            L, T = x0 + c * cw, y
            cx, cy, Rr, B = L + cw / 2, T + lh / 2, L + cw, T + lh
            e = BOX[ch]
            if e == "WE":
                paths += [f"M{L} {cy - d}H{Rr}", f"M{L} {cy + d}H{Rr}"]
            elif e == "NS":
                paths += [f"M{cx - d} {T}V{B}", f"M{cx + d} {T}V{B}"]
            else:  # corner: one horizontal + one vertical edge
                sx = -1 if "W" in e else 1
                sy = -1 if "N" in e else 1
                hx, vy = (L if sx < 0 else Rr), (T if sy < 0 else B)
                for k in (-1, 1):  # outer then inner line
                    paths.append(f"M{hx} {cy + k * sy * d}H{cx + k * sx * d}V{vy}")
    return (f'<g fill="url(#g)" shape-rendering="crispEdges">{"".join(rects)}</g>'  # no AA seams between rows
            f'<path d="{"".join(paths)}" fill="none" stroke="url(#g)" stroke-width="1.6"/>')


def header(path):
    W, H, cols, rows, n = 1200, 520, 115, 30, 72
    rnd = random.Random(222)
    live = {(x, y) for x in range(cols) for y in range(rows) if rnd.random() < 0.32}
    for _ in range(25):  # warm up: noise -> organic structures
        live = step(live, cols, rows)
    frames = run(live, cols, rows, n)
    dur = n * 0.11
    life = text_frames(frames, cols, rows, 30, 62, 15, 10, 15, dur)
    # fade the soup out/in at the loop seam so the jump back to frame 0 is invisible
    life = (f'<g opacity="0.5"><animate attributeName="opacity" values="0;0.5;0.5;0" '
            f'keyTimes="0;0.08;0.92;1" dur="{dur}s" repeatCount="indefinite"/>{life}</g>')
    cw, lh = 16, 28
    nw = len(NAME[0]) * cw
    nx, ny = (W - nw) // 2, 150
    card = f'''<rect x="{nx - 48}" y="{ny - 36}" width="{nw + 96}" height="{6 * lh + 136}" rx="8" fill="{BG}" fill-opacity="0.9" stroke="{BORDER}"/>
{ansi_shadow(NAME, nx, ny, cw, lh)}
<text x="{W / 2}" y="{ny + 6 * lh + 46}" text-anchor="middle" font-family="{MONO}" font-size="15" fill="#c9d1d9">creative developer · react · three.js · glsl · react native</text>
<text x="{W / 2}" y="{ny + 6 * lh + 74}" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{GREY}">$ ./conway --seed=222 --render=ascii<tspan fill="{CYAN}">█<animate attributeName="opacity" values="1;0" dur="1s" calcMode="discrete" repeatCount="indefinite"/></tspan></text>'''
    open(path, "w", encoding="utf-8").write(window(W, H, "diallo@digital: ~/life", life + card))


GUN = [
    "........................O...........",
    "......................O.O...........",
    "............OO......OO............OO",
    "...........O...O....OO............OO",
    "OO........O.....O...OO..............",
    "OO........O...O.OO....O.O...........",
    "..........O.....O.......O...........",
    "...........O...O....................",
    "............OO......................",
]
EATER = ["OO..", "O.O.", "..O.", "..OO"]  # eater 1, positioned to swallow the glider stream


def transforms(rows):
    pts = pattern(rows)
    for fx in (1, -1):
        for fy in (1, -1):
            for swap in (False, True):
                p = {((y if swap else x) * fx, (x if swap else y) * fy) for x, y in pts}
                mx, my = min(a for a, _ in p), min(b for _, b in p)
                yield frozenset((a - mx, b - my) for a, b in p)


def gun_world(cols, rows, eater, ex, ey):
    return pattern(GUN, 1, 1) | {(ex + x, ey + y) for x, y in eater}


def periodic(live, cols, rows, warm=220):
    for _ in range(warm):
        live = step(live, cols, rows, wrap=False)
        if len(live) > 200:  # stream crashed into a mess
            return None
    seq = run(live, cols, rows, 31, wrap=False)
    return seq if seq[30] == seq[0] and len(seq[0]) > 60 else None


def find_eater(cols, rows):
    """Search eater orientation/position far down the stream that gives a clean period-30 loop
    with the gun intact and gliders in flight."""
    def gunbox(f):
        return frozenset(c for c in f if c[0] <= 38 and c[1] <= 11)
    alone = pattern(GUN, 1, 1)
    for _ in range(220):
        alone = step(alone, 300, 300, wrap=False)
    gun_phases = {gunbox(f) for f in run(alone, 300, 300, 30, wrap=False)}
    for d in range(rows - 5, 10, -1):  # stream runs SE along x ~ y + 13
        for e in transforms(EATER):
            for ox in range(-6, 7):
                ex, ey = 13 + d + ox, d
                if ey + 4 > rows or ex + 4 > cols:
                    continue
                seq = periodic(gun_world(cols, rows, e, ex, ey), cols, rows)
                if (seq and {gunbox(f) for f in seq[:30]} == gun_phases
                        and all(any(c[1] > 11 and not (ex - 2 <= c[0] <= ex + 5 and ey - 2 <= c[1] <= ey + 5)
                                    for c in f) for f in seq)):
                    return seq, e, ex, ey
    raise SystemExit("no eater placement found")


def gun(path):
    cols, rows = 62, 24
    seq, *_ = find_eater(cols, rows)
    # loop twice, render the 2nd lap: ages on its frame 0 then see the 1st lap as history
    full = seq[:30] * 2
    W, H = 1200, 40 + rows * 15 + 30
    dur = 30 * 0.1
    body = text_frames(full, cols, rows, 30, 62, 15, 10, 15, dur, skip=30)
    info = [("// this README is alive.", "#c9d1d9"), ("", ""),
            ("rules    B3/S23  (born 3 · survive 2-3)", GREY),
            ("gun      gosper · fires every 30 gens", GREY),
            ("eater    eater 1 · swallows each glider", GREY),
            ("glyphs   + born  o young  O adult  @ elder", GREY),
            ("render   python stdlib -> svg · zero js", GREY), ("", ""),
            ("thanks for scrolling  ✦", CYAN)]
    body += f'<line x1="{30 + cols * 10 + 20}" y1="64" x2="{30 + cols * 10 + 20}" y2="{H - 24}" stroke="{BORDER}" stroke-dasharray="4 4"/>'
    body += f'<g font-family="{MONO}" font-size="15">' + "".join(  # nbsp: svg collapses spaces
        f'<text x="{30 + cols * 10 + 60}" y="{110 + i * 26}" fill="{c}">{t.replace(" ", chr(160))}</text>' for i, (t, c) in enumerate(info) if t) + "</g>"
    open(path, "w", encoding="utf-8").write(window(W, H, "diallo@digital: ~/life/gun", body))


LEVEL = {"NONE": "#161b22", "FIRST_QUARTILE": "#0e4429", "SECOND_QUARTILE": "#006d32",
         "THIRD_QUARTILE": "#26a641", "FOURTH_QUARTILE": "#39d353"}


def contrib(src, path):
    cal = json.load(open(src, encoding="utf-8"))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    cols, rows = len(weeks), 7
    days = {(x, d["weekday"]): d for x, w in enumerate(weeks) for d in w["contributionDays"]}
    seed = {c for c, d in days.items() if d["contributionLevel"] != "NONE"}
    frames = run(seed, cols, rows, 48)
    hold, n = 4, len(frames)  # frame 0 (the real graph) is held for `hold` slots
    slots = hold + n - 1
    dur = slots * 0.18
    cell, gap, x0, y0 = 17, 4, 28, 62
    W = x0 * 2 + cols * (cell + gap) - gap
    H = y0 + rows * (cell + gap) + 46

    def vis(i):  # keyTimes for frame i in slot units
        a = 0 if i == 0 else hold + i - 1
        b = hold if i == 0 else a + 1
        return a / slots, b / slots

    real = "".join(f'<rect x="{x0 + x * (cell + gap)}" y="{y0 + y * (cell + gap)}" width="{cell}" height="{cell}" rx="3" fill="{LEVEL[d["contributionLevel"]]}"/>'
                   for (x, y), d in days.items())
    _, b0 = vis(0)
    real = f'<g><animate attributeName="opacity" values="1;0" keyTimes="0;{b0:.4f}" dur="{dur:.2f}s" calcMode="discrete" repeatCount="indefinite"/>{real}</g>'
    base = "".join(f'<rect x="{x0 + x * (cell + gap)}" y="{y0 + y * (cell + gap)}" width="{cell}" height="{cell}" rx="3" fill="#161b22"/>'
                   for x in range(cols) for y in range(rows))
    # one rect per cell ever alive; discrete opacity track across all slots
    alive_ever = set().union(*frames[1:]) if n > 1 else set()
    cells = []
    for c in sorted(alive_ever):
        track = ["0"] * hold + ["1" if c in f else "0" for f in frames[1:]]
        x, y = c
        cells.append(f'<rect x="{x0 + x * (cell + gap)}" y="{y0 + y * (cell + gap)}" width="{cell}" height="{cell}" rx="3" fill="url(#g)" opacity="0">'
                     f'<animate attributeName="opacity" values="{";".join(track)}" dur="{dur:.2f}s" calcMode="discrete" repeatCount="indefinite"/></rect>')
    labels = []
    for i, f in enumerate(frames):
        a, b = vis(i)
        txt = f"gen 0 · {cal['totalContributions']} contributions = the seed" if i == 0 else f"gen {i:02d} · population {len(f)}"
        kt = f"0;{b:.4f}" if i == 0 else (f"0;{a:.4f}" if i == n - 1 else f"0;{a:.4f};{b:.4f}")
        vals = "visible;hidden" if i == 0 else ("hidden;visible" if i == n - 1 else "hidden;visible;hidden")
        labels.append(f'<text x="{x0}" y="{H - 18}" visibility="{"visible" if i == 0 else "hidden"}"><animate attributeName="visibility" values="{vals}" keyTimes="{kt}" dur="{dur:.2f}s" calcMode="discrete" repeatCount="indefinite"/>{txt}</text>')
    body = (base + real + "".join(cells) +
            f'<g font-family="{MONO}" font-size="13" fill="{GREY}">{"".join(labels)}'
            f'<text x="{W - x0}" y="{H - 18}" text-anchor="end">B3/S23 · torus · regenerated daily</text></g>')
    open(path, "w", encoding="utf-8").write(window(W, H, "diallo@digital: ~/life --seed=contributions", body))


def test():
    blinker = {(1, 0), (1, 1), (1, 2)}
    assert step(blinker, 5, 5) == {(0, 1), (1, 1), (2, 1)}
    assert step(step(blinker, 5, 5), 5, 5) == blinker
    glider = pattern([".O.", "..O", "OOO"])
    g = glider
    for _ in range(4):
        g = step(g, 10, 10)
    assert g == {(x + 1, y + 1) for x, y in glider}
    r = ascii_rows([blinker, step(blinker, 5, 5)], 1, 5, 5)
    assert r[:3] == [" .   ", "+o+  ", " .   "], r  # centre ages, arms born, tips die
    print("ok")


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"header": lambda: header(sys.argv[2]), "gun": lambda: gun(sys.argv[2]),
     "contrib": lambda: contrib(sys.argv[2], sys.argv[3]), "test": test}[cmd]()

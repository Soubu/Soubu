"""Draws assets/commits.svg: a gothic chart of public commits, month by month.

Run by .github/workflows/chronicle.yml. Needs fonttools and GITHUB_TOKEN.
"""
import json, os, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "assets" / "commits.svg"
BONE, DIM, BLACK, RED = "#e9e4d8", "#b9b3a6", "#0b0b0b", "#c2333a"
font = TTFont(HERE / "PirataOne.ttf")
cmap, glyphs, upm = font.getBestCmap(), font.getGlyphSet(), font["head"].unitsPerEm


def text(s, x, y, size, fill=BONE):
    """Centred text as outlines, so GitHub needs no font."""
    k, pen_x, parts = size / upm, 0, []
    for ch in s:
        name = cmap.get(ord(ch), ".notdef")
        pen = SVGPathPen(glyphs, lambda v: f"{v:.0f}")
        glyphs[name].draw(pen)
        parts.append(f'<path transform="translate({pen_x},0)" d="{pen.getCommands()}"/>')
        pen_x += glyphs[name].width
    left = x - pen_x * k / 2
    return f'<g fill="{fill}" transform="translate({left:.1f},{y}) scale({k:.4f},{-k:.4f})">{"".join(parts)}</g>'


def api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def last_months(today):
    y, m, out = today.year, today.month, []
    for _ in range(12):
        out.append(f"{y}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out[::-1]


def fetch(user, months):
    q = urllib.parse.quote(f"user:{user} author:{user} author-date:>={months[0]}-01")
    days, page = [], 1
    while page <= 10:  # GitHub search stops at 1000 results
        got = api(f"/search/commits?q={q}&per_page=100&page={page}")["items"]
        days += [c["commit"]["author"]["date"][:10] for c in got]
        if len(got) < 100:
            break
        page += 1
    u = api(f"/users/{user}")
    return days, u["public_repos"], u["followers"]


def draw(days, repos, followers, months):
    counts = [sum(d.startswith(m) for d in days) for m in months]
    top, peak = max(counts + [1]), max(counts)
    x0, step, base, high = 70, 78.2, 440, 210
    s = [f'<rect width="1000" height="510" fill="{BLACK}"/>']
    for i, (n, label) in enumerate([(sum(counts), "Commits this year"), (repos, "Repositories"), (followers, "Followers")]):
        cx = 180 + i * 320
        s += [text(str(n), cx, 88, 84), text(label, cx, 130, 32, DIM)]
    s.append(f'<path d="M40 {base}H960" stroke="{BONE}" stroke-width="2"/>')
    for i, (m, n) in enumerate(zip(months, counts)):
        cx = x0 + i * step
        if n:  # each month is a spire
            h, w = 26 + (high - 26) * n / top, 22
            s.append(f'<path d="M{cx-w:.1f} {base}Q{cx-3:.1f} {base-h*.35:.1f} {cx:.1f} {base-h:.1f}Q{cx+3:.1f} {base-h*.35:.1f} {cx+w:.1f} {base}Z" fill="{RED if n == peak else BONE}"/>')
            s.append(text(str(n), cx, round(base - h - 10, 1), 32))
        s.append(text(date(int(m[:4]), int(m[5:]), 1).strftime("%b"), cx, base + 42, 32, DIM))
    title = f"{sum(counts)} commits in 12 months, {repos} repositories, {followers} followers"
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 510" role="img"><title>{title}</title>{"".join(s)}</svg>\n'


if __name__ == "__main__":
    months = last_months(date.today())
    if len(sys.argv) > 1:  # local preview: a JSON file with days, repos, followers
        d = json.loads(Path(sys.argv[1]).read_text())
        data = d["days"], d["repos"], d["followers"]
    else:
        data = fetch(os.environ["GITHUB_REPOSITORY_OWNER"], months)
    OUT.write_text(draw(*data, months))

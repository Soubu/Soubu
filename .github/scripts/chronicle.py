"""Rewrites the commit section of README.md with public commits, month by month.

Run by .github/workflows/chronicle.yml. Needs only GITHUB_TOKEN.
"""
import json, os, re, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

README = Path(__file__).resolve().parents[2] / "README.md"
START, END = "<!-- commits:start -->", "<!-- commits:end -->"


def gothic(s):
    """Plain letters to Unicode bold Fraktur, digits to bold."""
    def one(c):
        if "A" <= c <= "Z": return chr(0x1D56C + ord(c) - 65)
        if "a" <= c <= "z": return chr(0x1D586 + ord(c) - 97)
        if "0" <= c <= "9": return chr(0x1D7CE + ord(c) - 48)
        return c
    return "".join(map(one, s))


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


def section(days, repos, followers, months):
    counts = [sum(d.startswith(m) for d in days) for m in months]
    top = max(counts + [1])
    stats = [(sum(counts), "Commits this year"), (repos, "Repositories"), (followers, "Followers")]
    cells = "\n".join(f'<td align="center" width="280"><h2>{gothic(str(n))}</h2>{gothic(t)}</td>' for n, t in stats)
    rows = "\n".join(  # months without commits are left out
        f'<tr><td>{gothic(date(int(m[:4]), int(m[5:]), 1).strftime("%B"))}</td>'
        f'<td>{"█" * max(1, round(24 * n / top))}</td><td align="right">{gothic(str(n))}</td></tr>'
        for m, n in zip(months, counts) if n)
    return f"""<table align="center"><tr>
{cells}
</tr></table>

<table align="center">
{rows}
</table>"""


if __name__ == "__main__":
    months = last_months(date.today())
    if len(sys.argv) > 1:  # local preview: a JSON file with days, repos, followers
        d = json.loads(Path(sys.argv[1]).read_text())
        data = d["days"], d["repos"], d["followers"]
    else:
        data = fetch(os.environ["GITHUB_REPOSITORY_OWNER"], months)
    old = README.read_text(encoding="utf-8")
    new, n = re.subn(re.escape(START) + ".*?" + re.escape(END),
                     lambda _: f"{START}\n{section(*data, months)}\n{END}", old, flags=re.S)
    if n != 1:
        sys.exit("README.md needs exactly one commits:start / commits:end pair")
    README.write_text(new, encoding="utf-8")

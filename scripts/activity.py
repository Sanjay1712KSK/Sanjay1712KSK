"""Draws assets/activity-{light,dark}.svg from the GitHub GraphQL API.

Run by .github/workflows/activity.yml once a day. Needs GITHUB_TOKEN in the
environment; standard library only.
"""
import datetime as dt
import json
import os
import urllib.request

USER = os.environ.get("GH_USER", "Sanjay1712KSK")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
SKIP_LANGS = {"Jupyter Notebook", "HTML", "CSS", "SCSS"}

THEMES = {
    "light": dict(page="#f7f6f2", elev="#ffffff", sunk="#efede6", ink="#16171a", ink2="#4a4d55", ink3="#7c7f87",
                  line="#e3e0d7", acc="#2f4fd8", soft="#e8ecfd", sun="#e9a03b"),
    "dark": dict(page="#0d0e10", elev="#16171b", sunk="#1c1d22", ink="#f1efe9", ink2="#b5b3ad", ink3="#85847f",
                 line="#26272c", acc="#8ea7ff", soft="#1b2346", sun="#e8a849"),
}

QUERY = """query($login:String!){user(login:$login){
  contributionsCollection{contributionCalendar{totalContributions
    weeks{contributionDays{date contributionCount contributionLevel}}}}
  repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){
    nodes{languages(first:10, orderBy:{field:SIZE, direction:DESC}){edges{size node{name}}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]


def mix(a, b, t):
    a, b = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def stats(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    i = len(counts) - 1
    if counts[i] == 0:  # today not counted yet
        i -= 1
    current = 0
    while i >= 0 and counts[i]:
        current += 1
        i -= 1
    best = max(days, key=lambda d: d["contributionCount"])
    return current, longest, best


def languages(user):
    totals = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name not in SKIP_LANGS:
                totals[name] = totals.get(name, 0) + e["size"]
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:6]
    s = sum(v for _, v in top) or 1
    return [(k, v / s) for k, v in top]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def draw(t, cal, current, longest, best, langs):
    weeks = cal["weeks"]
    total = cal["totalContributions"]
    lvl = {"NONE": t["sunk"], "FIRST_QUARTILE": mix(t["soft"], t["acc"], .3), "SECOND_QUARTILE": mix(t["soft"], t["acc"], .55),
           "THIRD_QUARTILE": mix(t["soft"], t["acc"], .8), "FOURTH_QUARTILE": t["acc"]}
    step, cell = 16, 13
    gw = len(weeks) * step
    x0, y0 = (1000 - gw) / 2, 166
    cells, months, last_month = [], [], None
    for wi, w in enumerate(weeks):
        x = x0 + wi * step
        for d in w["contributionDays"]:
            day = dt.date.fromisoformat(d["date"])
            y = y0 + ((day.weekday() + 1) % 7) * step
            cells.append(f'<rect class="c" style="animation-delay:{wi*.025:.3f}s" x="{x:.0f}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{lvl[d["contributionLevel"]]}"/>')
            if d["date"] == best["date"]:
                bx, by = x, y
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_month:
            if 0 < wi < len(weeks) - 2:
                months.append(f'<text class="mono" x="{x:.0f}" y="{y0-10}" font-size="10" fill="{t["ink3"]}">{first.strftime("%b")}</text>')
            last_month = first.month
    best_day = dt.date.fromisoformat(best["date"]).strftime("%d %b %Y")
    blocks = [(f"{total:,}", "CONTRIBUTIONS"), (f"{current} days", "CURRENT STREAK"),
              (f"{longest} days", "LONGEST STREAK"), (f'{best["contributionCount"]}', f"BEST DAY · {best_day.upper()}")]
    stat_svg = "".join(
        f'<g class="in" style="animation-delay:{i*.1:.1f}s"><text class="sans" x="{40+i*232}" y="104" font-size="30" font-weight="600" letter-spacing="-1" fill="{t["ink"]}">{a}</text>'
        f'<text class="mono" x="{41+i*232}" y="126" font-size="10" letter-spacing=".6" fill="{t["ink3"]}">{b}</text></g>'
        for i, (a, b) in enumerate(blocks))
    segs, legend, x = [], [], 40.0
    W = 920
    for i, (name, frac) in enumerate(langs):
        w = max(W * frac, 3)
        col = mix(t["acc"], t["soft"], i / max(len(langs), 1) * .85)
        segs.append(f'<rect x="{x:.1f}" y="316" width="0" height="10" fill="{col}"><animate attributeName="width" from="0" to="{w-2:.1f}" begin="{.6+i*.12:.2f}s" dur=".7s" fill="freeze"/></rect>')
        lx = 40 + i * 154
        legend.append(f'<circle cx="{lx+5}" cy="347" r="4.5" fill="{col}"/><text class="sans" x="{lx+16}" y="351" font-size="12.5" fill="{t["ink2"]}">{esc(name)} <tspan fill="{t["ink3"]}">{frac*100:.0f}%</tspan></text>')
        x += w
    H = 376
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {H}" width="1000" height="{H}">
<style>
.sans{{font-family:Geist,Inter,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif}}
.mono{{font-family:"Geist Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
.in{{opacity:0;animation:in .9s cubic-bezier(.22,1,.36,1) forwards}}
@keyframes in{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
.c{{opacity:0;animation:pop .5s ease-out forwards}}
@keyframes pop{{from{{opacity:0}}to{{opacity:1}}}}
</style>
<rect x=".5" y=".5" width="999" height="{H-1}" rx="22" fill="{t["page"]}" stroke="{t["line"]}"/>
<line x1="40" y1="44" x2="58" y2="44" stroke="{t["acc"]}" stroke-width="1.5"/>
<text class="mono" x="66" y="48" font-size="10.5" letter-spacing=".8" fill="{t["acc"]}">ACTIVITY · LAST 12 MONTHS</text>
<text class="mono" x="960" y="48" font-size="10" fill="{t["ink3"]}" text-anchor="end">updated {dt.date.today():%d %b %Y}</text>
{stat_svg}
{''.join(months)}
<clipPath id="grid"><rect x="{x0-2}" y="{y0-2}" width="{gw+2}" height="{7*step+2}"/></clipPath>
{''.join(cells)}
<rect y="{y0-3}" width="{step*3}" height="{7*step+4}" rx="4" fill="{t["acc"]}" fill-opacity=".14" clip-path="url(#grid)">
  <animate attributeName="x" values="{x0-step*3};{x0+gw}" dur="7s" begin="1.5s" repeatCount="indefinite"/>
</rect>
<rect x="{bx-3:.0f}" y="{by-3}" width="{cell+6}" height="{cell+6}" rx="5" fill="none" stroke="{t["sun"]}" stroke-width="2">
  <animate attributeName="stroke-opacity" values="1;.2;1" dur="1.8s" repeatCount="indefinite"/></rect>
<text class="mono" x="40" y="304" font-size="10.5" letter-spacing=".8" fill="{t["ink3"]}">LANGUAGES IN PUBLIC REPOS</text>
<rect x="40" y="316" width="{W}" height="10" rx="5" fill="{t["sunk"]}"/>
<clipPath id="bar"><rect x="40" y="316" width="{W}" height="10" rx="5"/></clipPath>
<g clip-path="url(#bar)">{''.join(segs)}</g>
{''.join(legend)}
</svg>"""


def main():
    user = fetch()
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    current, longest, best = stats(days)
    langs = languages(user)
    os.makedirs(OUT, exist_ok=True)
    for mode, t in THEMES.items():
        with open(os.path.join(OUT, f"activity-{mode}.svg"), "w", encoding="utf-8") as f:
            f.write(draw(t, cal, current, longest, best, langs))
    print(f"total={cal['totalContributions']} current={current} longest={longest} best={best} langs={langs}")


if __name__ == "__main__":
    main()

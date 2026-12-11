"""Profil README için istatistik kartlarını (SVG) üretir.

GitHub GraphQL API'den herkese açık verileri okur ve assets/ altına
stats.svg ile top-langs.svg yazar. GitHub Actions içinde GITHUB_TOKEN ile çalışır.
"""

import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

LOGIN = os.environ.get("GH_LOGIN", "zezebeg")
OUT = Path(os.environ.get("OUT_DIR", "assets"))

QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

FONT = "font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Sans-Serif"
TITLE = "#2f80ed"
TEXT = "#434d58"
BG = "#fffefe"
BORDER = "#e4e2e2"


def fetch(token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        sys.exit(f"GraphQL hatası: {payload['errors']}")
    return payload["data"]["user"]


def card(width: int, height: int, title: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
<rect x="0.5" y="0.5" rx="6" width="{width - 1}" height="{height - 1}" fill="{BG}" stroke="{BORDER}"/>
<text x="25" y="35" style="{FONT};font-size:18px;font-weight:600" fill="{TITLE}">{escape(title)}</text>
{body}
</svg>
"""


def stats_svg(user: dict) -> str:
    cc = user["contributionsCollection"]
    repos = user["repositories"]
    stars = sum(r["stargazerCount"] for r in repos["nodes"])
    rows = [
        ("Contributions (last year)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits (last year)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Public repositories", repos["totalCount"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Stars earned", stars),
    ]
    body = []
    for i, (label, value) in enumerate(rows):
        y = 70 + i * 25
        body.append(
            f'<text x="25" y="{y}" style="{FONT};font-size:14px;font-weight:600" fill="{TEXT}">{escape(label)}:</text>'
            f'<text x="300" y="{y}" style="{FONT};font-size:14px;font-weight:700" fill="{TEXT}" text-anchor="end">{value}</text>'
        )
    return card(325, 195, "GitHub Stats", "\n".join(body))


def langs_svg(user: dict) -> str:
    totals: dict[str, list] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            entry = totals.setdefault(name, [0, edge["node"]["color"] or "#858585"])
            entry[0] += edge["size"]
    top = sorted(totals.items(), key=lambda kv: kv[1][0], reverse=True)[:6]
    total = sum(v[0] for _, v in top) or 1

    width, bar_w = 325, 275
    parts = ['<clipPath id="bar"><rect x="25" y="55" width="275" height="8" rx="4"/></clipPath>', '<g clip-path="url(#bar)">']
    x = 25.0
    for _, (size, color) in top:
        w = bar_w * size / total
        parts.append(f'<rect x="{x:.2f}" y="55" width="{w:.2f}" height="8" fill="{color}"/>')
        x += w
    parts.append("</g>")
    for i, (name, (size, color)) in enumerate(top):
        col, row = i % 2, i // 2
        cx, cy = 30 + col * 150, 90 + row * 25
        pct = 100 * size / total
        parts.append(
            f'<circle cx="{cx}" cy="{cy - 4}" r="5" fill="{color}"/>'
            f'<text x="{cx + 12}" y="{cy}" style="{FONT};font-size:12px" fill="{TEXT}">{escape(name)} {pct:.1f}%</text>'
        )
    height = 90 + ((len(top) + 1) // 2) * 25 + 5
    return card(width, max(height, 195), "Most Used Languages", "\n".join(parts))


def main() -> None:
    if len(sys.argv) > 1:  # yerel deneme: python generate_stats.py ornek.json
        user = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    else:
        user = fetch(os.environ["GITHUB_TOKEN"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stats.svg").write_text(stats_svg(user), encoding="utf-8")
    (OUT / "top-langs.svg").write_text(langs_svg(user), encoding="utf-8")


if __name__ == "__main__":
    main()

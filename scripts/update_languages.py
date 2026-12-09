#!/usr/bin/env python3
"""Update the language panel in console.svg using the GitHub REST API."""

import json
import os
import sys
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

API = "https://api.github.com"
SVG = Path(__file__).resolve().parent.parent / "console.svg"
COLORS = {
    "JavaScript": "#ffd60a",
    "TypeScript": "#5ac8fa",
    "Pascal": "#06d6a0",
    "HTML": "#ff8c42",
    "C#": "#a78bfa",
    "CSS": "#4fc3f7",
    "Python": "#ffd166",
    "Java": "#f38ba8",
    "Shell": "#89dceb",
}
FALLBACK_COLORS = ("#00e5ff", "#06d6a0", "#ffd60a", "#ff8c42", "#a78bfa", "#5ac8fa")


def get_json(path, token):
    request = Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "gstvoli-profile-language-stats",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def collect_languages(token, expected_owner):
    user = get_json("/user", token)
    if user["login"].casefold() != expected_owner.casefold():
        raise ValueError("The token must belong to the profile repository owner.")

    totals = Counter()
    page = 1
    while True:
        query = urlencode({"affiliation": "owner", "per_page": 100, "page": page})
        repos = get_json("/user/repos?" + query, token)
        for repo in repos:
            # Only personal repositories owned by this account; avoid duplicate forks.
            if repo["owner"]["login"].casefold() != expected_owner.casefold() or repo["fork"]:
                continue
            languages = get_json(f"/repos/{repo['full_name']}/languages", token)
            totals.update(languages)
        if len(repos) < 100:
            break
        page += 1
    if not sum(totals.values()):
        raise ValueError("No language data found; the existing SVG was left unchanged.")
    return totals


def replace_section(content, start, end, replacement):
    if content.count(start) != 1 or content.count(end) != 1:
        raise ValueError(f"Expected exactly one pair of markers: {start}, {end}")
    before, rest = content.split(start, 1)
    _, after = rest.split(end, 1)
    indent = "      " if start.startswith("/*") else "  "
    return before + start + "\n" + replacement + "\n" + indent + end + after


def render(totals):
    total = sum(totals.values())
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0].casefold()))[:6]
    css = []
    rows = ['  <g class="mono fadein-3">']
    for index, (language, size) in enumerate(ranked):
        percentage = size * 100 / total
        width = size * 200 / total
        y = 176 + index * 22
        color = COLORS.get(language, FALLBACK_COLORS[index])
        # Long names are scaled to fit the existing 94px label column.
        label = escape(language)
        css.append(
            f"      .bar-lang-{index} {{ animation: bar-lang-{index} 1s ease forwards; "
            f"animation-delay: {1.8 + index * 0.2:.1f}s; }}"
        )
        css.append(
            f"      @keyframes bar-lang-{index} {{ from{{width:0}} to{{width:{width:.2f}px}} }}"
        )
        rows.extend([
            f'    <text x="410" y="{y}" fill="#c8e6f5" font-size="11" '
            f'textLength="94" lengthAdjust="spacingAndGlyphs">{label}</text>'
            if len(language) > 14 else
            f'    <text x="410" y="{y}" fill="#c8e6f5" font-size="11">{label}</text>',
            f'    <rect x="510" y="{y - 7}" width="200" height="6" rx="2" fill="#0d1e33"/>',
            f'    <rect x="510" y="{y - 7}" width="{width:.2f}" height="6" rx="2" '
            f'fill="{color}" class="bar-lang-{index}"/>',
            f'    <text x="720" y="{y}" fill="#5a8aaa" font-size="10">{percentage:.2f}%</text>',
        ])
    rows.append("  </g>")
    return "\n".join(css), "\n".join(rows)


def update_svg(content, totals):
    css, rows = render(totals)
    content = replace_section(content, "/* LANGUAGES:CSS:START */",
                              "/* LANGUAGES:CSS:END */", css)
    return replace_section(content, "<!-- LANGUAGES:ROWS:START -->",
                           "<!-- LANGUAGES:ROWS:END -->", rows)


def main():
    token = os.environ.get("GH_STATS_TOKEN")
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "gstvoli")
    if not token:
        raise ValueError("Set GH_STATS_TOKEN to a token that can read your private repositories.")
    totals = collect_languages(token, owner)
    original = SVG.read_text(encoding="utf-8")
    updated = update_svg(original, totals)
    if updated != original:
        SVG.write_text(updated, encoding="utf-8", newline="\n")
        print("Language panel updated.")
    else:
        print("Language panel already up to date.")


if __name__ == "__main__":
    try:
        main()
    except (HTTPError, URLError, ValueError, KeyError, OSError) as exc:
        print(f"Could not update language panel: {exc}", file=sys.stderr)
        sys.exit(1)

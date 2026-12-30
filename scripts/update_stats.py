#!/usr/bin/env python3
"""Generate Astrolabe Deck stats.svg and langs.svg from GitHub API data."""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "BlueSilverEmperor")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

LANG_COLORS = {
    "Python": "#38BDF8",
    "HTML": "#06B6D4",
    "C": "#818CF8",
    "TypeScript": "#38BDF8",
    "JavaScript": "#2DD4BF",
    "Java": "#10B981",
}
FALLBACK_COLORS = ["#38BDF8", "#818CF8", "#10B981", "#06B6D4", "#2DD4BF", "#94A3B8"]


def gh_get(path: str) -> object:
    url = f"https://api.github.com/{path.lstrip('/')}"
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", f"{USERNAME}-astrolabe-deck")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_hash(svg_path: Path) -> str | None:
    if not svg_path.exists():
        return None
    text = svg_path.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*data-hash:\s*([a-f0-9]+)\s*-->", text)
    return m.group(1) if m else None


def main() -> int:
    user = gh_get(f"users/{USERNAME}")
    repos = gh_get(f"users/{USERNAME}/repos?per_page=100&type=owner")

    assert isinstance(user, dict) and isinstance(repos, list)
    own_repos = [r for r in repos if not r.get("fork")]
    public_repos = int(user.get("public_repos", len(repos)))
    original_repos = len(own_repos)
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in own_repos)

    lang_counts: Counter[str] = Counter()
    for r in own_repos:
        lang = r.get("language")
        if lang:
            lang_counts[str(lang)] += 1

    sorted_langs = sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    payload = {
        "public_repos": public_repos,
        "original_repos": original_repos,
        "total_stars": total_stars,
        "langs": sorted_langs,
    }
    data_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]

    stats_path = ASSETS_DIR / "stats.svg"
    langs_path = ASSETS_DIR / "langs.svg"
    if extract_hash(stats_path) == data_hash and extract_hash(langs_path) == data_hash:
        print(f"No data change (hash={data_hash}); skipping SVG rewrite.")
        return 0

    updated_on = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    stats_svg = f'''<svg width="420" height="190" viewBox="0 0 420 190" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Activity Stats for {USERNAME}">
  <!-- data-hash: {data_hash} -->
  <rect width="420" height="190" fill="#04070D"/>
  <path d="M1 1 H399 L419 21 V189 H1 Z" fill="#0B1120" stroke="#1E3A5F" stroke-width="1"/>
  <path d="M1 13 V1 H13" stroke="#38BDF8" stroke-width="1.5"/>

  <text x="20" y="28" fill="#38BDF8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700" letter-spacing="1.5">ACTIVITY // STATS</text>
  <line x1="20" y1="38" x2="400" y2="38" stroke="#1E3A5F" stroke-width="1"/>

  <text x="22" y="66" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12">Public repositories</text>
  <text x="398" y="66" text-anchor="end" fill="#F0F9FF" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="700">{public_repos}</text>

  <text x="22" y="94" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12">Original repos (non-fork)</text>
  <text x="398" y="94" text-anchor="end" fill="#38BDF8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="700">{original_repos}</text>

  <text x="22" y="122" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12">Stars earned</text>
  <text x="398" y="122" text-anchor="end" fill="#F0F9FF" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="700">{total_stars}</text>

  <line x1="20" y1="146" x2="400" y2="146" stroke="#1E3A5F" stroke-width="1"/>
  <text x="22" y="170" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">Updated on {updated_on}</text>
</svg>
'''

    total_tagged = sum(c for _, c in sorted_langs) or 1
    top_langs = sorted_langs[:6]
    bar_x = 20.0
    bar_w_total = 380.0
    gap = 2.0
    usable_w = bar_w_total - gap * max(len(top_langs) - 1, 0)
    bar_rects = []
    legend_items = []

    for idx, (lang, count) in enumerate(top_langs):
        color = LANG_COLORS.get(lang, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
        seg_w = max(8.0, (count / total_tagged) * usable_w)
        if idx == len(top_langs) - 1:
            seg_w = max(4.0, (20.0 + bar_w_total) - bar_x)
        bar_rects.append(f'<rect x="{bar_x:.1f}" y="52" width="{seg_w:.1f}" height="8" rx="1" fill="{color}"/>')
        bar_x += seg_w + gap

        col = idx % 2
        row = idx // 2
        lx = 26 + col * 196
        ly = 84 + row * 24
        pct = (count / total_tagged) * 100
        legend_items.append(
            f'<circle cx="{lx}" cy="{ly}" r="4" fill="{color}"/>'
            f'<text x="{lx + 12}" y="{ly + 4}" fill="#F0F9FF" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">{lang} ({pct:.1f}%)</text>'
        )

    bars_svg = "\n  ".join(bar_rects)
    legend_svg = "\n  ".join(legend_items)

    langs_svg = f'''<svg width="420" height="190" viewBox="0 0 420 190" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Repository Languages for {USERNAME}">
  <!-- data-hash: {data_hash} -->
  <rect width="420" height="190" fill="#04070D"/>
  <path d="M1 1 H399 L419 21 V189 H1 Z" fill="#0B1120" stroke="#1E3A5F" stroke-width="1"/>
  <path d="M1 13 V1 H13" stroke="#38BDF8" stroke-width="1.5"/>

  <text x="20" y="28" fill="#38BDF8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700" letter-spacing="1.5">ACTIVITY // LANGUAGES</text>
  <line x1="20" y1="38" x2="400" y2="38" stroke="#1E3A5F" stroke-width="1"/>

  {bars_svg}
  {legend_svg}

  <line x1="20" y1="146" x2="400" y2="146" stroke="#1E3A5F" stroke-width="1"/>
  <text x="22" y="170" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">Updated on {updated_on}</text>
</svg>
'''

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    stats_path.write_text(stats_svg, encoding="utf-8")
    langs_path.write_text(langs_svg, encoding="utf-8")

    ET.parse(stats_path)
    ET.parse(langs_path)
    print(f"Updated stats.svg & langs.svg (hash={data_hash}, date={updated_on})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

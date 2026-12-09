#!/usr/bin/env python3
"""Build Chinese ink-wash (Shui-Mo) dual-theme SVG spreads for Lyl101010.

Fetches live public GitHub data via official REST & GraphQL APIs (stdlib only)
and outlines SIL OFL 1.1 open-source typography (Instrument Sans, Newsreader,
IBM Plex Mono, Noto Serif SC, Noto Sans SC) into deduplicated SVG paths via
fontTools so typography renders identically across every OS and browser.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"
FONTS_DIR = ROOT / ".github" / "fonts"
SNAPSHOT_PATH = DATA_DIR / "profile-snapshot.json"

DEFAULT_USERNAME = "Lyl101010"
FLAGSHIP_REPO = "antigravity-codex-monitor"
COMPANION_REPOS = [
    {
        "name": "dsh-tray-restart-on-update",
        "kind": "原创",
        "kind_en": "Original",
        "tag_fallback": "v0.1.0",
        "summary": "DeepSeek Harness 托盘重启与备份回退插件",
    },
    {
        "name": "HRIG",
        "kind": "复现 · 补丁",
        "kind_en": "Fork",
        "tag_fallback": "2026-11",
        "summary": "极端降雨图像合成实景推理补丁",
    },
]

# Authentic Chinese Ink-Wash (Shui-Mo) dual themes:
# Light -> Xuan Paper & Five Shades of Ink + Cinnabar Vermilion Seal
# Dark  -> Black Lacquer & Silver Mist Ink + Lantern Vermilion Seal
THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "suffix": "l",
        "page": "#FFFFFF",
        # Five shades of ink (焦 / 浓 / 重 / 淡 / 清)
        "ink": "#181A18",
        "ink_deep": "#2E332F",
        "ink_mid": "#5A625C",
        "ink_soft": "#8C948D",
        "ink_pale": "#C8CEC8",
        "rule": "#E4DFD5",
        "rule_strong": "#CBC4B6",
        # Xuan paper tactile wash (Flagship sheet only)
        "paper": "#F7F4EC",
        "paper_alt": "#EEE9DD",
        "paper_border": "#DED7C8",
        # Single vivid focal accent: Cinnabar Vermilion (印泥朱砂)
        "seal": "#B83B28",
        "seal_soft": "#F6E2DD",
        "seal_text": "#FFFDF9",
        # Subtle traditional mineral pigments (石青 / 竹青 / 赭石)
        "mineral": "#3B5E63",
        "mineral_soft": "#E1ECEE",
        "bamboo": "#34614C",
        "bamboo_soft": "#DFECE5",
        "ochre": "#9C7330",
        # Ink-wash landscape washes
        "sky_0": "#EAE7DE",
        "sky_1": "#F6F3EC",
        "sky_2": "#FFFFFF",
        "sun_core": "#D95F46",
        "sun_halo": "#E5A08B",
        "mtn_0": "#C7CCC7",
        "mtn_1": "#9DA59F",
        "mtn_2": "#6B746E",
        "mtn_3": "#3A423D",
        "pine_far": "#6D7670",
        "pine_near": "#202622",
        "mist": "#FFFFFF",
        "rain": "#535C56",
        "water": "#DCE0DC",
        # Flagship dual-pane ink UI
        "fx_front_bg": "#FCFBF7",
        "fx_front_bar": "#F1ECE2",
        "fx_front_line": "#DFD8C9",
        "fx_front_inset": "#F3EFE6",
        "fx_shadow": "#181A18",
        "fx_back_bg": "#182022",
        "fx_back_line": "#2E3D40",
        "fx_back_ink": "#E6ECEB",
        "fx_back_muted": "#8A9FA3",
        "fx_back_accent": "#76AEB8",
        # Five shades of ink + Vermilion peak for contribution droplets
        "levels": ["#EFECE4", "#CFD5CF", "#939D96", "#46504A", "#B83B28"],
        "l0_stroke": "#E2DDD2",
        # Mineral-ink language spectrum
        "langs": {
            "Python": "#2B3530",
            "TypeScript": "#3B5E63",
            "JavaScript": "#9C7330",
            "CSS": "#B83B28",
            "PowerShell": "#647B7D",
            "Shell": "#486B59",
            "HTML": "#A85644",
            "Other": "#A4ABA5",
        },
    },
    "dark": {
        "suffix": "d",
        "page": "#0D1117",
        # Five shades of silver-ink on night lacquer
        "ink": "#EFECE4",
        "ink_deep": "#C6C9C1",
        "ink_mid": "#8D958E",
        "ink_soft": "#626B65",
        "ink_pale": "#333C37",
        "rule": "#232A27",
        "rule_strong": "#37423D",
        # Night-ink sheet
        "paper": "#141817",
        "paper_alt": "#1B211F",
        "paper_border": "#28312E",
        # Lantern Vermilion seal
        "seal": "#DF654B",
        "seal_soft": "#341E19",
        "seal_text": "#FFF9F5",
        # Nocturnal mineral pigments
        "mineral": "#76AEB8",
        "mineral_soft": "#172A2E",
        "bamboo": "#62A886",
        "bamboo_soft": "#162E23",
        "ochre": "#D4A85F",
        # Night ink-wash landscape washes (luminous moonlit silver-ink depth)
        "sky_0": "#222E2A",
        "sky_1": "#151D1B",
        "sky_2": "#0D1117",
        "sun_core": "#F2F0E6",
        "sun_halo": "#94ACA2",
        "mtn_0": "#3B4A44",
        "mtn_1": "#2C3934",
        "mtn_2": "#1F2A26",
        "mtn_3": "#141C19",
        "pine_far": "#465750",
        "pine_near": "#090D0B",
        "mist": "#A2B7AD",
        "rain": "#A4B8B2",
        "water": "#1E2926",
        # Flagship dual-pane ink UI
        "fx_front_bg": "#111514",
        "fx_front_bar": "#181E1C",
        "fx_front_line": "#2B3531",
        "fx_front_inset": "#1A211F",
        "fx_shadow": "#000000",
        "fx_back_bg": "#152023",
        "fx_back_line": "#2B3E44",
        "fx_back_ink": "#E3ECEE",
        "fx_back_muted": "#829CA2",
        "fx_back_accent": "#76AEB8",
        # Five shades of night-ink + Lantern Vermilion peak
        "levels": ["#1A201E", "#2C3833", "#4F6058", "#8EA096", "#DF654B"],
        "l0_stroke": "#242C29",
        "langs": {
            "Python": "#C9CFC6",
            "TypeScript": "#76AEB8",
            "JavaScript": "#D4A85F",
            "CSS": "#DF654B",
            "PowerShell": "#84A3AC",
            "Shell": "#62A886",
            "HTML": "#CF7864",
            "Other": "#5D6862",
        },
    },
}

MONTH_ABBR = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def fmt_int(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 10_000:
        return f"{value / 1_000:.1f}k"
    return f"{value:,}"


def fmt_ym(iso_str: str | None) -> str:
    if not iso_str or len(iso_str) < 7:
        return "-"
    return iso_str[:7]


def fmt_md(iso_str: str | None) -> str:
    if not iso_str or len(iso_str) < 10:
        return ""
    return f"{MONTH_ABBR[int(iso_str[5:7])]} {int(iso_str[8:10]):02d}"


# ---------------------------------------------------------------------------
# Outlined Vector Typography Engine (SIL OFL 1.1 -> deduplicated <path>+<use>)
# ---------------------------------------------------------------------------

def _is_cjk_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x4E00 <= cp <= 0x9FFF
        or 0x3400 <= cp <= 0x4DBF
        or 0x3000 <= cp <= 0x303F
        or 0xFF00 <= cp <= 0xFFEF
    )


def _round_path(d: str) -> str:
    return re.sub(r"-?\d+\.\d+", lambda m: str(int(round(float(m.group(0))))), d)


class LoadedFont:
    def __init__(self, key: str, path: Path) -> None:
        self.key = key
        self.tt = TTFont(str(path))
        self.upem = int(self.tt["head"].unitsPerEm)
        self.cmap: dict[int, str] = self.tt.getBestCmap() or {}
        self.hmtx = self.tt["hmtx"].metrics
        self.glyph_set = self.tt.getGlyphSet()
        self.path_cache: dict[str, str] = {}
        self._gpos_class_tables: list[Any] = []
        self.kern_pairs: dict[tuple[str, str], int] = self._extract_kerning()

    def _extract_kerning(self) -> dict[tuple[str, str], int]:
        pairs: dict[tuple[str, str], int] = {}
        if "kern" in self.tt:
            for st in self.tt["kern"].kernTables:
                if hasattr(st, "kernTable"):
                    for (g1, g2), val in st.kernTable.items():
                        if val:
                            pairs[(g1, g2)] = int(val)
        if "GPOS" not in self.tt:
            return pairs
        gpos = self.tt["GPOS"].table
        if not gpos or not gpos.LookupList:
            return pairs
        kern_lookups: set[int] = set()
        if gpos.FeatureList:
            for rec in gpos.FeatureList.FeatureRecord:
                if rec.FeatureTag == "kern":
                    kern_lookups.update(rec.Feature.LookupListIndex)
        for li in kern_lookups:
            if li >= len(gpos.LookupList.Lookup):
                continue
            lookup = gpos.LookupList.Lookup[li]
            for st in lookup.SubTable:
                if getattr(st, "LookupType", lookup.LookupType) == 9:
                    st = st.ExtSubTable
                fmt = getattr(st, "Format", None)
                if fmt == 1 and hasattr(st, "PairSet") and hasattr(st, "Coverage"):
                    for g1, pset in zip(st.Coverage.glyphs, st.PairSet):
                        for pvr in pset.PairValueRecord:
                            if pvr.Value1 and getattr(pvr.Value1, "XAdvance", 0):
                                pairs[(g1, pvr.SecondGlyph)] = int(pvr.Value1.XAdvance)
                elif fmt == 2 and hasattr(st, "Class1Record"):
                    cov = set(st.Coverage.glyphs)
                    self._gpos_class_tables.append(
                        (cov, st.ClassDef1.classDefs, st.ClassDef2.classDefs, st.Class1Record)
                    )
        return pairs

    def kern(self, g1: str, g2: str) -> int:
        v = self.kern_pairs.get((g1, g2))
        if v is not None:
            return v
        for cov, cd1, cd2, c1recs in self._gpos_class_tables:
            if g1 not in cov:
                continue
            c1 = cd1.get(g1, 0)
            c2 = cd2.get(g2, 0)
            if c1 < len(c1recs):
                c2recs = c1recs[c1].Class2Record
                if c2 < len(c2recs):
                    v1 = c2recs[c2].Value1
                    if v1 and getattr(v1, "XAdvance", 0):
                        return int(v1.XAdvance)
        return 0

    def glyph_path(self, gname: str) -> str:
        cached = self.path_cache.get(gname)
        if cached is not None:
            return cached
        rec = DecomposingRecordingPen(self.glyph_set)
        self.glyph_set[gname].draw(rec)
        svg_pen = SVGPathPen(self.glyph_set)
        rec.replay(svg_pen)
        d = _round_path(svg_pen.getCommands())
        self.path_cache[gname] = d
        return d

    def advance(self, gname: str) -> int:
        m = self.hmtx.get(gname)
        return int(m[0]) if m else self.upem // 2


FONT_FILES = {
    "sans-400": "InstrumentSans-Regular.ttf",
    "sans-500": "InstrumentSans-Medium.ttf",
    "sans-600": "InstrumentSans-SemiBold.ttf",
    "sans-700": "InstrumentSans-Bold.ttf",
    "serif-disp": "Newsreader-DisplayItalic.ttf",
    "serif-it": "Newsreader-TextItalic.ttf",
    "mono-400": "IBMPlexMono-Regular.ttf",
    "mono-500": "IBMPlexMono-Medium.ttf",
    "mono-600": "IBMPlexMono-SemiBold.ttf",
    "cjk-serif-400": "NotoSerifSC-Regular.ttf",
    "cjk-serif-600": "NotoSerifSC-SemiBold.ttf",
    "cjk-sans-400": "NotoSansSC-Regular.ttf",
    "cjk-sans-500": "NotoSansSC-Medium.ttf",
}

_FONT_CACHE: dict[str, LoadedFont] = {}


def get_font(key: str) -> LoadedFont:
    f = _FONT_CACHE.get(key)
    if f is None:
        f = LoadedFont(key, FONTS_DIR / FONT_FILES[key])
        _FONT_CACHE[key] = f
    return f


def _cjk_pair_for(font_key: str) -> str:
    if font_key.startswith("cjk-"):
        return font_key
    if font_key in ("serif-disp", "serif-it"):
        return "cjk-serif-400"
    if font_key in ("sans-500", "sans-600", "sans-700", "mono-500", "mono-600"):
        return "cjk-sans-500"
    return "cjk-sans-400"


class GlyphAtlas:
    def __init__(self, prefix: str) -> None:
        self.prefix = prefix
        self._ids: dict[tuple[str, str], str] = {}
        self._defs: list[str] = []

    def _register(self, font: LoadedFont, gname: str) -> str | None:
        d = font.glyph_path(gname)
        if not d:
            return None
        key = (font.key, gname)
        gid = self._ids.get(key)
        if gid is None:
            gid = f"{self.prefix}{len(self._ids)}"
            self._ids[key] = gid
            self._defs.append(f'    <path id="{gid}" d="{d}"/>')
        return gid

    def _layout_runs(
        self,
        spans: list[tuple[str, str, float, float, str | None]],
    ) -> tuple[float, list[tuple[str, str, float, float, str, float, str | None]]]:
        placed: list[tuple[str, str, float, float, str, float, str | None]] = []
        cursor = 0.0
        for text, base_key, size_px, track_em, span_fill in spans:
            prev_font: LoadedFont | None = None
            prev_gname: str | None = None
            for ch in text:
                cp = ord(ch)
                use_key = _cjk_pair_for(base_key) if _is_cjk_char(ch) else (
                    "sans-400" if base_key.startswith("cjk-") else base_key
                )
                font = get_font(use_key)
                gname = font.cmap.get(cp)
                if gname is None:
                    alt_key = _cjk_pair_for(base_key) if not use_key.startswith("cjk-") else "sans-400"
                    alt_font = get_font(alt_key)
                    gname = alt_font.cmap.get(cp)
                    if gname is not None:
                        font = alt_font
                        use_key = alt_key
                    else:
                        cursor += size_px * 0.45
                        prev_font = None
                        prev_gname = None
                        continue

                eff_size = size_px * (0.95 if use_key.startswith("cjk-") else 1.0)
                scale = eff_size / font.upem
                y_off = size_px * (-0.015 if use_key.startswith("cjk-") else 0.0)

                if prev_font is font and prev_gname is not None:
                    cursor += font.kern(prev_gname, gname) * scale

                gid = self._register(font, gname)
                if gid is not None:
                    placed.append((gid, use_key, cursor, scale, ch, y_off, span_fill))

                adv = font.advance(gname) * scale
                cursor += adv + (size_px * track_em if not use_key.startswith("cjk-") else size_px * track_em)
                prev_font = font
                prev_gname = gname

        return cursor, placed

    def measure(self, text: str, font_key: str, size: float, tracking: float = 0.0) -> float:
        w, _ = self._layout_runs([(text, font_key, size, tracking, None)])
        return w

    def text(
        self,
        text: str,
        x: float,
        y: float,
        font_key: str,
        size: float,
        fill: str,
        anchor: str = "start",
        tracking: float = 0.0,
        cls: str = "",
        opacity: float | None = None,
    ) -> str:
        return self.rich_text(
            [(text, font_key, size, tracking, None)],
            x=x, y=y, default_fill=fill, anchor=anchor, cls=cls, opacity=opacity,
        )

    def rich_text(
        self,
        spans: list[tuple[str, str, float, float, str | None]],
        x: float,
        y: float,
        default_fill: str,
        anchor: str = "start",
        cls: str = "",
        opacity: float | None = None,
    ) -> str:
        total_w, placed = self._layout_runs(spans)
        if not placed:
            return ""
        if anchor == "middle":
            x0 = x - total_w * 0.5
        elif anchor == "end":
            x0 = x - total_w
        else:
            x0 = x

        subgroups: list[str] = []
        i, n = 0, len(placed)
        while i < n:
            gid, _, gx, sc, _, y_off, sfill = placed[i]
            uses = [f'<use href="#{gid}" x="{gx / sc:.1f}"/>']
            j = i + 1
            while j < n:
                gid2, _, gx2, sc2, _, y_off2, sfill2 = placed[j]
                if abs(sc2 - sc) < 1e-6 and abs(y_off2 - y_off) < 1e-4 and sfill2 == sfill:
                    uses.append(f'<use href="#{gid2}" x="{gx2 / sc:.1f}"/>')
                    j += 1
                else:
                    break
            fill_attr = f' fill="{sfill}"' if sfill and sfill != default_fill else ""
            subgroups.append(
                f'<g transform="translate({x0:.2f},{y + y_off:.2f}) scale({sc:.5f},{-sc:.5f})"{fill_attr}>'
                + "".join(uses)
                + "</g>"
            )
            i = j

        cls_attr = f' class="{cls}"' if cls else ""
        op_attr = f' opacity="{opacity:.2f}"' if opacity is not None else ""
        if len(subgroups) == 1 and not cls_attr and not op_attr:
            return subgroups[0].replace("<g ", f'<g fill="{default_fill}" ', 1)
        return f'<g fill="{default_fill}"{cls_attr}{op_attr}>{"".join(subgroups)}</g>'

    def defs_xml(self) -> str:
        return "\n".join(self._defs)


# ---------------------------------------------------------------------------
# GitHub API Data Fetching
# ---------------------------------------------------------------------------

def api_request(
    url: str,
    token: str = "",
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    accept: str = "application/vnd.github+json",
) -> Any:
    headers = {"User-Agent": "lyl101010-profile-sync", "Accept": accept}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_paginated(url: str, token: str, max_pages: int = 10) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    sep = "&" if "?" in url else "?"
    for page in range(1, max_pages + 1):
        batch = api_request(f"{url}{sep}per_page=100&page={page}", token=token)
        if not isinstance(batch, list) or not batch:
            break
        items.extend(batch)
        if len(batch) < 100:
            break
    return items


def fetch_contributions_html_fallback(username: str) -> dict[str, Any]:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "lyl101010-profile-sync"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        page = resp.read().decode("utf-8", errors="replace")

    day_cells = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-\d+-\d+)"[^>]*data-level="(\d)"',
        page,
    )
    tooltips = dict(
        re.findall(
            r'for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]+)</tool-tip>',
            page,
        )
    )
    days_by_date: dict[str, tuple[int, int]] = {}
    for date_s, elem_id, level_s in day_cells:
        tip = tooltips.get(elem_id, "")
        m = re.search(r"(\d[\d,]*)\s+contribution", tip)
        cnt = int(m.group(1).replace(",", "")) if m else 0
        days_by_date[date_s] = (cnt, int(level_s))

    sorted_dates = sorted(days_by_date.keys())
    weeks: list[list[dict[str, Any]]] = []
    cur_week: list[dict[str, Any]] = []
    for ds in sorted_dates:
        d_obj = dt.date.fromisoformat(ds)
        if d_obj.weekday() == 6 and cur_week:
            weeks.append(cur_week)
            cur_week = []
        cnt, lvl = days_by_date[ds]
        cur_week.append({"date": ds, "count": cnt, "level": lvl})
    if cur_week:
        weeks.append(cur_week)

    return {
        "total": sum(v[0] for v in days_by_date.values()),
        "commits": None,
        "prs": None,
        "issues": None,
        "reviews": None,
        "weeks": weeks,
    }


def fetch_contributions(username: str, token: str) -> dict[str, Any]:
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    if token:
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              totalCommitContributions
              totalPullRequestContributions
              totalIssueContributions
              totalPullRequestReviewContributions
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    date
                    contributionCount
                    contributionLevel
                  }
                }
              }
            }
          }
        }
        """
        try:
            res = api_request(
                "https://api.github.com/graphql",
                token=token,
                method="POST",
                payload={"query": query, "variables": {"login": username}},
            )
            cc = res["data"]["user"]["contributionsCollection"]
            cal = cc["contributionCalendar"]
            weeks = [
                [
                    {
                        "date": d["date"],
                        "count": int(d["contributionCount"]),
                        "level": level_map.get(d["contributionLevel"], 0),
                    }
                    for d in w["contributionDays"]
                ]
                for w in cal["weeks"]
            ]
            return {
                "total": int(cal["totalContributions"]),
                "commits": int(cc["totalCommitContributions"]),
                "prs": int(cc["totalPullRequestContributions"]),
                "issues": int(cc["totalIssueContributions"]),
                "reviews": int(cc["totalPullRequestReviewContributions"]),
                "weeks": weeks,
            }
        except (urllib.error.URLError, KeyError, TypeError) as exc:
            print(f"GraphQL lookup failed ({exc}); using public calendar fallback.", file=sys.stderr)

    return fetch_contributions_html_fallback(username)


def compute_calendar_stats(weeks: list[list[dict[str, Any]]]) -> dict[str, Any]:
    days = [d for w in weeks for d in w]
    if not days:
        return {
            "active_days": 0,
            "peak_count": 0,
            "peak_date": "",
            "peak_week_idx": 0,
            "current_streak": 0,
            "longest_streak": 0,
        }
    active_days = sum(1 for d in days if d["count"] > 0)
    peak_day = max(days, key=lambda d: (d["count"], d["date"]))
    peak_week_idx = next(
        (wi for wi, w in enumerate(weeks) if any(d["date"] == peak_day["date"] for d in w)),
        0,
    )
    longest = run = 0
    for d in days:
        if d["count"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    cur = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        cur += 1
        idx -= 1
    return {
        "active_days": active_days,
        "peak_count": int(peak_day["count"]),
        "peak_date": peak_day["date"],
        "peak_week_idx": peak_week_idx,
        "current_streak": cur,
        "longest_streak": longest,
    }


def fetch_profile_data(username: str, token: str) -> dict[str, Any]:
    user = api_request(f"https://api.github.com/users/{username}", token=token)
    all_repos = fetch_paginated(
        f"https://api.github.com/users/{username}/repos?type=owner&sort=updated",
        token=token,
    )
    public_repos = [r for r in all_repos if not r.get("private")]
    own_repos = [r for r in public_repos if not r.get("fork")]
    fork_repos = [r for r in public_repos if r.get("fork")]
    repo_map = {r["name"]: r for r in public_repos}

    total_stars = sum(int(r.get("stargazers_count", 0)) for r in own_repos)
    total_forks = sum(int(r.get("forks_count", 0)) for r in own_repos)

    lang_bytes: dict[str, int] = {}
    for repo in own_repos:
        if str(repo.get("name", "")).lower() == username.lower() or int(repo.get("size", 0)) <= 0:
            continue
        lurl = repo.get("languages_url")
        if not lurl:
            continue
        try:
            rlangs = api_request(lurl, token=token)
            if isinstance(rlangs, dict):
                for lang, sz in rlangs.items():
                    lang_bytes[lang] = lang_bytes.get(lang, 0) + int(sz)
        except urllib.error.URLError:
            continue

    total_bytes = sum(lang_bytes.values())
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)

    flag_raw = repo_map.get(FLAGSHIP_REPO, {})
    try:
        flag_releases = fetch_paginated(
            f"https://api.github.com/repos/{username}/{FLAGSHIP_REPO}/releases",
            token=token,
            max_pages=10,
        )
        published = [rel for rel in flag_releases if not rel.get("draft")]
        release_count = len(published)
        latest_tag = published[0]["tag_name"] if published else "v2.6.0"
        latest_date = fmt_ym(published[0].get("published_at")) if published else fmt_ym(flag_raw.get("pushed_at"))
    except urllib.error.URLError:
        release_count = 0
        latest_tag = "latest"
        latest_date = fmt_ym(flag_raw.get("pushed_at"))

    flagship = {
        "name": FLAGSHIP_REPO,
        "stars": int(flag_raw.get("stargazers_count", 0)),
        "forks": int(flag_raw.get("forks_count", 0)),
        "open_issues": int(flag_raw.get("open_issues_count", 0)),
        "releases": release_count,
        "latest_tag": latest_tag,
        "latest_date": latest_date,
        "language": flag_raw.get("language") or "Python",
        "license": (flag_raw.get("license") or {}).get("spdx_id") or "MIT",
        "pushed_at": fmt_ym(flag_raw.get("pushed_at")),
        "homepage": flag_raw.get("homepage") or f"https://{username.lower()}.github.io/{FLAGSHIP_REPO}/",
    }

    companions: list[dict[str, Any]] = []
    for spec in COMPANION_REPOS:
        raw = repo_map.get(spec["name"], {})
        latest_item_tag = spec["tag_fallback"]
        if spec["kind_en"].lower() == "original":
            try:
                tags = api_request(
                    f"https://api.github.com/repos/{username}/{spec['name']}/tags?per_page=1",
                    token=token,
                )
                if isinstance(tags, list) and tags:
                    latest_item_tag = tags[0].get("name") or latest_item_tag
            except urllib.error.URLError:
                pass
        companions.append(
            {
                "name": spec["name"],
                "kind": spec["kind"],
                "tag": latest_item_tag,
                "language": raw.get("language") or "Python",
                "stars": int(raw.get("stargazers_count", 0)),
                "forks": int(raw.get("forks_count", 0)),
                "pushed_at": fmt_ym(raw.get("pushed_at")),
            }
        )

    contributions = fetch_contributions(username, token=token)
    cal_stats = compute_calendar_stats(contributions["weeks"])
    return {
        "username": user.get("login") or username,
        "since_year": str(user.get("created_at") or "2026")[:4],
        "synced_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "metrics": {
            "stars": total_stars,
            "forks": total_forks,
            "public_repos": int(user.get("public_repos", len(public_repos))),
            "own_repos": len(own_repos),
            "fork_repos": len(fork_repos),
            "followers": int(user.get("followers", 0)),
            "following": int(user.get("following", 0)),
            "contributions_total": contributions["total"],
            "commits": contributions["commits"],
            "prs": contributions["prs"],
            "issues": contributions["issues"],
            "reviews": contributions["reviews"],
            **cal_stats,
        },
        "languages": {
            "total_bytes": total_bytes,
            "items": [{"name": k, "bytes": v} for k, v in sorted_langs],
        },
        "flagship": flagship,
        "companions": companions,
        "calendar_weeks": contributions["weeks"],
    }


def canonical_payload(data: dict[str, Any]) -> dict[str, Any]:
    copied = dict(data)
    copied.pop("synced_date", None)
    return copied


# ---------------------------------------------------------------------------
# Authentic Chinese Ink-Wash Painting Primitives (苍松 / 烟岚 / 点苔 / 朱印)
# ---------------------------------------------------------------------------

def smooth_path(points: list[tuple[float, float]], clamp_baseline: bool = True) -> str:
    if not points:
        return ""
    if len(points) == 1:
        return f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    parts = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    n = len(points)
    for i in range(n - 1):
        p0, p1, p2, p3 = points[max(0, i - 1)], points[i], points[i + 1], points[min(n - 1, i + 2)]
        k = 0.22
        c1x, c1y = p1[0] + (p2[0] - p0[0]) * k, p1[1] + (p2[1] - p0[1]) * k
        c2x, c2y = p2[0] - (p3[0] - p1[0]) * k, p2[1] - (p3[1] - p1[1]) * k
        if clamp_baseline:
            lo, hi = min(p1[1], p2[1]), max(p1[1], p2[1])
            c1y = min(hi, max(lo - 2.0, c1y))
            c2y = min(hi, max(lo - 2.0, c2y))
        parts.append(f"C{c1x:.1f},{c1y:.1f} {c2x:.1f},{c2y:.1f} {p2[0]:.1f},{p2[1]:.1f}")
    return " ".join(parts)


def ink_pine_cluster(cx: float, cy: float, rx: float, ry: float, color: str, opacity: float = 0.92) -> str:
    """Traditional Chinese ink-painting fan-shaped pine needle pad (松针簇)."""
    # Soft dark ink cloud pad + radiating delicate needle strokes at top crown
    pad = (
        f"M{cx - rx:.1f},{cy + ry * 0.28:.1f} "
        f"Q{cx - rx * 0.72:.1f},{cy - ry * 0.95:.1f} {cx:.1f},{cy - ry:.1f} "
        f"Q{cx + rx * 0.72:.1f},{cy - ry * 0.95:.1f} {cx + rx:.1f},{cy + ry * 0.28:.1f} "
        f"Q{cx + rx * 0.45:.1f},{cy + ry * 0.55:.1f} {cx:.1f},{cy + ry * 0.22:.1f} "
        f"Q{cx - rx * 0.45:.1f},{cy + ry * 0.55:.1f} {cx - rx:.1f},{cy + ry * 0.28:.1f} Z"
    )
    needles = []
    for ang_deg in (-145, -125, -105, -85, -65, -45, -28):
        rad = math.radians(ang_deg)
        x1 = cx + math.cos(rad) * rx * 0.42
        y1 = cy + math.sin(rad) * ry * 0.35
        x2 = cx + math.cos(rad) * rx * 1.08
        y2 = cy + math.sin(rad) * ry * 1.18
        needles.append(f"M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}")
    return (
        f'<g opacity="{opacity:.2f}">'
        f'<path d="{pad}" fill="{color}"/>'
        f'<path d="{" ".join(needles)}" stroke="{color}" stroke-width="1.15" stroke-linecap="round"/>'
        f"</g>"
    )


def song_pine_tree(
    bx: float,
    by: float,
    scale: float,
    lean: float,
    color: str,
    opacity: float = 0.94,
) -> str:
    """Gnarled Song-dynasty calligraphic ink pine (苍松) leaning over misty waters."""
    s = scale
    top_x = bx + lean * 24.0 * s
    top_y = by - 96.0 * s
    mid_x = bx + lean * 8.0 * s
    mid_y = by - 48.0 * s

    # Tapered organic curved trunk
    tw0 = 4.6 * s
    tw1 = 1.6 * s
    trunk = (
        f"M{bx - tw0:.1f},{by:.1f} "
        f"Q{mid_x - tw0 * 0.65:.1f},{mid_y:.1f} {top_x - tw1:.1f},{top_y:.1f} "
        f"L{top_x + tw1:.1f},{top_y:.1f} "
        f"Q{mid_x + tw0 * 0.55:.1f},{mid_y + 4 * s:.1f} {bx + tw0:.1f},{by:.1f} Z"
    )

    # Sweeping asymmetric branches extending in `lean` direction
    br1_x, br1_y = bx + lean * 58.0 * s, by - 58.0 * s
    br2_x, br2_y = bx + lean * 44.0 * s, by - 82.0 * s
    br3_x, br3_y = bx - lean * 28.0 * s, by - 72.0 * s
    branches = (
        f"M{mid_x:.1f},{mid_y - 6 * s:.1f} Q{mid_x + lean * 28 * s:.1f},{mid_y - 14 * s:.1f} {br1_x:.1f},{br1_y:.1f} "
        f"M{top_x - lean * 4 * s:.1f},{top_y + 18 * s:.1f} Q{top_x + lean * 18 * s:.1f},{top_y + 12 * s:.1f} {br2_x:.1f},{br2_y:.1f} "
        f"M{mid_x + lean * 3 * s:.1f},{mid_y - 20 * s:.1f} Q{mid_x - lean * 12 * s:.1f},{mid_y - 26 * s:.1f} {br3_x:.1f},{br3_y:.1f}"
    )

    pads = [
        ink_pine_cluster(top_x, top_y - 2 * s, 26 * s, 11 * s, color, 0.96),
        ink_pine_cluster(top_x - lean * 16 * s, top_y + 7 * s, 20 * s, 9 * s, color, 0.88),
        ink_pine_cluster(br2_x + lean * 4 * s, br2_y - 2 * s, 24 * s, 10 * s, color, 0.92),
        ink_pine_cluster(br1_x + lean * 8 * s, br1_y - 3 * s, 28 * s, 11 * s, color, 0.95),
        ink_pine_cluster(br1_x - lean * 12 * s, br1_y + 3 * s, 19 * s, 8.5 * s, color, 0.84),
        ink_pine_cluster(br3_x - lean * 4 * s, br3_y - 2 * s, 21 * s, 9 * s, color, 0.86),
    ]
    return (
        f'  <g opacity="{opacity:.2f}">\n'
        f'    <path d="{trunk}" fill="{color}"/>\n'
        f'    <path d="{branches}" fill="none" stroke="{color}" stroke-width="{2.3 * s:.1f}" stroke-linecap="round"/>\n'
        + "\n".join("    " + p for p in pads)
        + "\n  </g>"
    )


def mini_ink_pine(cx: float, base_y: float, h: float, color: str, opacity: float = 0.86) -> str:
    """Miniature calligraphic pine cluster matching the Song scroll brushwork."""
    top = base_y - h
    return (
        f'<g opacity="{opacity:.2f}">'
        f'<line x1="{cx:.1f}" y1="{base_y + 1:.1f}" x2="{cx:.1f}" y2="{top + 2:.1f}" stroke="{color}" stroke-width="1.15" stroke-linecap="round"/>'
        + ink_pine_cluster(cx, top + h * 0.25, h * 0.36, h * 0.16, color, 0.96)
        + ink_pine_cluster(cx - h * 0.10, top + h * 0.56, h * 0.44, h * 0.17, color, 0.88)
        + "</g>"
    )


def vermilion_seal(at: GlyphAtlas, x: float, y: float, size: float, chars: list[str], seal_bg: str, seal_fg: str) -> str:
    """Traditional square cinnabar seal stamp (朱印 / 白文印)."""
    inner = size - 4.0
    txt_parts = []
    if len(chars) == 2:
        # Classic vertical two-character seal stacking
        fs = size * 0.39
        txt_parts.append(at.text(chars[0], x + size * 0.5, y + size * 0.44, "cjk-serif-600", fs, seal_fg, anchor="middle"))
        txt_parts.append(at.text(chars[1], x + size * 0.5, y + size * 0.85, "cjk-serif-600", fs, seal_fg, anchor="middle"))
    else:
        fs = size * 0.44
        txt_parts.append(at.text(chars[0], x + size * 0.5, y + size * 0.67, "cjk-serif-600", fs, seal_fg, anchor="middle"))
    return (
        f'  <g>\n'
        f'    <rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="3.2" fill="{seal_bg}"/>\n'
        f'    <rect x="{x + 2:.1f}" y="{y + 2:.1f}" width="{inner:.1f}" height="{inner:.1f}" rx="2" fill="none" stroke="{seal_fg}" stroke-width="0.7" opacity="0.45"/>\n'
        f'    {"".join(txt_parts)}\n'
        f'  </g>'
    )


# ---------------------------------------------------------------------------
# Spread 1: 《林雨 · 水墨长卷》 Unboxed Ink-Wash Panorama (840 x 446)
# ---------------------------------------------------------------------------

def render_scroll(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"sc{s}_")
    username = data["username"]

    name_w = at.measure(username, "sans-600", 54.0, -0.032)
    seal_x = 12.0 + name_w + 14.0

    header_els = [
        at.text(username, 10, 62, "sans-600", 54.0, t["ink"], tracking=-0.032),
        at.text("林木多模态  ·  天气图像生成  ·  AI Agent", 12, 98, "cjk-serif-400", 16.0, t["ink_mid"], tracking=0.05),
        at.text("Vision under weather, agents under watch.", 830, 56, "serif-it", 15.0, t["ink_soft"], anchor="end"),
    ]
    seal_svg = vermilion_seal(at, seal_x, 22, 36, ["林", "雨"], t["seal"], t["seal_text"])

    # Ink-wash panoramic scroll (y = 114..440, softly feathered with NO hard box frame!)
    y0, h_sc = 114.0, 326.0
    river_y = 356.0

    # 4 layered Shui-Mo mountain silhouettes (墨分五色: 清墨 -> 淡墨 -> 重墨 -> 焦墨)
    m0 = "M-10,278 Q92,188 210,236 T455,198 T690,224 T850,248 L850,368 L-10,368 Z"
    m1 = "M-10,308 Q128,224 268,274 Q395,318 525,256 T760,238 L850,264 L850,368 L-10,368 Z"
    m2 = "M-10,334 Q146,272 288,318 Q390,348 484,322 Q620,282 746,294 L850,312 L850,368 L-10,368 Z"
    # Ma Yuan "one-corner" dramatic rocky cliffs framing left & right edges above the mist river
    cliff_l = "M-10,296 Q84,292 162,326 Q220,352 252,366 L-10,368 Z"
    cliff_r = "M604,366 Q674,326 754,312 Q806,304 850,316 L850,368 Z"

    # Traditional ink moss dots (点苔) along cliff shoulders
    moss_dots = [
        (46, 304, 4.5, 2.2), (68, 300, 3.6, 1.8), (94, 306, 5.0, 2.3), (118, 314, 3.8, 1.9),
        (146, 324, 4.2, 2.0), (176, 338, 3.5, 1.7),
        (676, 336, 4.0, 1.9), (704, 324, 4.6, 2.1), (734, 316, 3.8, 1.8), (766, 312, 4.8, 2.2),
    ]
    moss_svg = "\n".join(
        f'      <ellipse cx="{mx}" cy="{my}" rx="{rx}" ry="{ry}" fill="{t["pine_near"]}" opacity="0.65"/>'
        for mx, my, rx, ry in moss_dots
    )

    # Distant faint pine groves along mid-mountain shoulder
    far_pines = "\n".join(
        "      " + mini_ink_pine(px, py, ph, t["pine_far"], 0.42)
        for px, py, ph in [
            (226, 266, 16), (242, 270, 20), (258, 276, 15),
            (548, 264, 18), (566, 258, 22), (584, 262, 16), (602, 268, 14),
        ]
    )

    # Hero gnarled Song-dynasty calligraphic ink pines leaning over the river!
    pine_l_main = song_pine_tree(88, 328, scale=1.08, lean=1.0, color=t["pine_near"], opacity=0.95)
    pine_l_sub = song_pine_tree(34, 338, scale=0.76, lean=0.7, color=t["mtn_3"], opacity=0.82)
    pine_r_main = song_pine_tree(764, 334, scale=1.02, lean=-1.0, color=t["pine_near"], opacity=0.94)
    pine_r_sub = song_pine_tree(812, 342, scale=0.70, lean=-0.6, color=t["mtn_3"], opacity=0.80)

    # Poetic tiny lone ink sampan (一叶孤舟) floating quietly in the river liubai!
    boat_x, boat_y = 496.0, 392.0
    boat_svg = (
        f'      <g class="boat" transform="translate({boat_x},{boat_y})">\n'
        f'        <path d="M-24,0 Q-12,5.5 14,5 Q24,3.5 30,-2.5 Q18,1.5 -14,1.5 Z" fill="{t["pine_near"]}" opacity="0.88"/>\n'
        f'        <path d="M-6,1 Q0,-7 10,-6 Q12,-2 11,1 Z" fill="{t["pine_near"]}" opacity="0.72"/>\n'
        f'        <line x1="-15" y1="0" x2="-22" y2="-13" stroke="{t["pine_near"]}" stroke-width="1.05" stroke-linecap="round" opacity="0.78"/>\n'
        f'        <ellipse cx="2" cy="8.5" rx="22" ry="1.8" fill="{t["mtn_2"]}" opacity="0.22"/>\n'
        f'      </g>'
    )

    # Expanding calm raindrop ripples across the misty river
    ripples_svg = "\n".join(
        f'      <ellipse cx="{rx}" cy="{ry}" rx="20" ry="4.4" fill="none" stroke="{t["mtn_2"]}" stroke-width="0.9" class="rip" style="animation-delay:{-rd:.2f}s"/>'
        for rx, ry, rd in [(336, 384, 0.2), (432, 408, 1.7), (566, 388, 3.1), (288, 414, 2.4)]
    )

    # Silky fine slanting ink-rain threads (烟雨)
    rain_svg = []
    for i in range(24):
        rx = 34 + i * 33.5 + (i % 3) * 6
        ry = 104 - (i % 4) * 14
        ln = 18 + (i % 3) * 6
        cls = ("rn-a", "rn-b", "rn-c")[i % 3]
        delay = (i * 0.41) % 2.9
        sop = 0.16 + (i % 3) * 0.05 + (0.06 if dark else 0.0)
        rain_svg.append(
            f'      <line x1="{rx:.1f}" y1="{ry:.1f}" x2="{rx - ln * 0.24:.1f}" y2="{ry + ln:.1f}" '
            f'stroke="{t["rain"]}" stroke-width="0.85" stroke-linecap="round" '
            f'stroke-opacity="{sop:.2f}" class="{cls}" style="animation-delay:{-delay:.2f}s"/>'
        )

    # Subtle distant water ink reflections
    water_lines = "\n".join(
        f'      <line x1="{wx}" y1="{wy}" x2="{wx + wl}" y2="{wy}" stroke="{t["mtn_1"]}" stroke-width="0.85" opacity="{op:.2f}" stroke-linecap="round"/>'
        for wx, wy, wl, op in [
            (280, 368, 96, 0.30), (410, 374, 140, 0.24), (340, 396, 82, 0.22),
            (516, 404, 72, 0.20), (384, 420, 118, 0.16),
        ]
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="446" viewBox="0 0 840 446" role="img" aria-label="{esc(username)} — Chinese ink-wash profile scroll">
  <title>{esc(username)} · 林雨</title>
  <defs>
    <!-- Soft feathered horizontal & vertical edge masks so ink bleeds directly onto GitHub canvas -->
    <linearGradient id="sc-mh-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="11%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="89%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="sc-mv-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="12%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="86%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <mask id="sc-feather-{s}">
      <rect x="0" y="{y0}" width="840" height="{h_sc}" fill="url(#sc-mh-{s})"/>
    </mask>
    <mask id="sc-feather-v-{s}">
      <rect x="0" y="{y0}" width="840" height="{h_sc}" fill="url(#sc-mv-{s})"/>
    </mask>

    <linearGradient id="sc-sky-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["sky_2"]}" stop-opacity="0"/>
      <stop offset="32%" stop-color="{t["sky_1"]}" stop-opacity="0.72"/>
      <stop offset="76%" stop-color="{t["sky_0"]}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{t["sky_2"]}" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="sc-sun-{s}" cx="46%" cy="32%" r="28%">
      <stop offset="0%" stop-color="{t["sun_core"]}" stop-opacity="{"0.34" if dark else "0.28"}"/>
      <stop offset="46%" stop-color="{t["sun_halo"]}" stop-opacity="{"0.10" if dark else "0.14"}"/>
      <stop offset="100%" stop-color="{t["sun_halo"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sc-m0-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["mtn_0"]}" stop-opacity="0.72"/>
      <stop offset="78%" stop-color="{t["mtn_0"]}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{t["mtn_0"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="sc-m1-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["mtn_1"]}" stop-opacity="0.82"/>
      <stop offset="76%" stop-color="{t["mtn_1"]}" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="{t["mtn_1"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="sc-m2-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["mtn_2"]}" stop-opacity="0.86"/>
      <stop offset="78%" stop-color="{t["mtn_2"]}" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="{t["mtn_2"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="sc-cl-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["mtn_3"]}" stop-opacity="0.92"/>
      <stop offset="68%" stop-color="{t["mtn_3"]}" stop-opacity="0.62"/>
      <stop offset="100%" stop-color="{t["mtn_3"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="sc-mist-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["mist"]}" stop-opacity="0"/>
      <stop offset="28%" stop-color="{t["mist"]}" stop-opacity="{"0.16" if dark else "0.78"}"/>
      <stop offset="72%" stop-color="{t["mist"]}" stop-opacity="{"0.14" if dark else "0.74"}"/>
      <stop offset="100%" stop-color="{t["mist"]}" stop-opacity="0"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes rnFall {{
        0% {{ transform: translate(0px, 0px); opacity: 0; }}
        14% {{ opacity: 1; }}
        82% {{ opacity: 1; }}
        100% {{ transform: translate(-74px, 310px); opacity: 0; }}
      }}
      @keyframes cloudA {{ 0%, 100% {{ transform: translateX(-34px); }} 50% {{ transform: translateX(34px); }} }}
      @keyframes cloudB {{ 0%, 100% {{ transform: translateX(28px); }} 50% {{ transform: translateX(-28px); }} }}
      @keyframes ripOut {{ 0% {{ transform: scale(0.2); opacity: 0; }} 18% {{ opacity: 0.56; }} 100% {{ transform: scale(1.65); opacity: 0; }} }}
      @keyframes boatBob {{ 0%, 100% {{ transform: translate({boat_x}px, {boat_y}px); }} 50% {{ transform: translate({boat_x + 3:.1f}px, {boat_y - 2:.1f}px); }} }}
      .rn-a {{ animation: rnFall 1.9s linear infinite; }}
      .rn-b {{ animation: rnFall 2.4s linear infinite; }}
      .rn-c {{ animation: rnFall 3.0s linear infinite; }}
      .cl-a {{ animation: cloudA 19s ease-in-out infinite; }}
      .cl-b {{ animation: cloudB 24s ease-in-out infinite; }}
      .rip {{ transform-box: fill-box; transform-origin: center; animation: ripOut 4.8s ease-out infinite; }}
      .boat {{ animation: boatBob 7.5s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .rn-a, .rn-b, .rn-c, .cl-a, .cl-b, .rip, .boat {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Minimal sparse masthead with traditional cinnabar seal -->
  {chr(10).join("  " + h for h in header_els)}
{seal_svg}

  <!-- Borderless feathered Chinese Ink-Wash Landscape (水墨烟雨长卷) -->
  <g mask="url(#sc-feather-{s})">
    <g mask="url(#sc-feather-v-{s})">
      <rect x="0" y="{y0}" width="840" height="{h_sc}" fill="url(#sc-sky-{s})"/>
      <rect x="0" y="{y0}" width="840" height="{h_sc}" fill="url(#sc-sun-{s})"/>

      <!-- Vermilion sun (light) / pale ink moon (dark) -->
      <circle cx="388" cy="194" r="24" fill="{t["sun_core"]}" opacity="{"0.20" if dark else "0.22"}"/>
      <circle cx="388" cy="194" r="14.5" fill="{t["sun_core"]}" opacity="{"0.68" if dark else "0.78"}"/>

      <!-- Five-shade ink mountain ridges separated by drifting valley mist -->
      <path d="{m0}" fill="url(#sc-m0-{s})"/>
      <ellipse cx="350" cy="256" rx="310" ry="24" fill="url(#sc-mist-{s})" class="cl-a"/>
      <path d="{m1}" fill="url(#sc-m1-{s})"/>
{far_pines}
      <ellipse cx="520" cy="306" rx="340" ry="22" fill="url(#sc-mist-{s})" class="cl-b"/>
      <path d="{m2}" fill="url(#sc-m2-{s})"/>

      <!-- Calm misty river reflections, ripples & solitary ink sampan -->
{water_lines}
{ripples_svg}
{boat_svg}

      <!-- Foreground rocky cliffs softly dissolving into river mist, moss dots (点苔) & gnarled Song pines (苍松) -->
      <path d="{cliff_l}" fill="url(#sc-cl-{s})"/>
      <path d="{cliff_r}" fill="url(#sc-cl-{s})"/>
{moss_svg}
{pine_l_sub}
{pine_l_main}
{pine_r_sub}
{pine_r_main}

      <!-- Soft low river vapor & silky slanting ink rain -->
      <ellipse cx="420" cy="358" rx="380" ry="16" fill="url(#sc-mist-{s})" opacity="0.65"/>
{chr(10).join(rain_svg)}
    </g>
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 2: Focused Flagship Showcase — antigravity-codex-monitor (840 x 366)
# ---------------------------------------------------------------------------

def render_flagship(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"fg{s}_")
    fg = data["flagship"]

    tag = fg["latest_tag"]
    lic = fg["license"]
    stars = fmt_int(fg["stars"])
    forks = fmt_int(fg["forks"])
    rels = fmt_int(fg["releases"]) if fg["releases"] else "-"

    # Subtle Xuan paper distant ink mountain wash in lower-left corner
    bg_ink = (
        f'    <path d="M0,336 Q110,276 238,314 T440,308 L440,368 L0,368 Z" fill="{t["mtn_0"]}" opacity="{"0.10" if dark else "0.14"}"/>'
    )

    seal_main = vermilion_seal(at, 32, 22, 24, ["主"], t["seal"], t["seal_text"])

    els = [
        at.text("代表作品", 64, 39.5, "cjk-serif-600", 15.0, t["ink_mid"], tracking=0.08),
        at.rich_text(
            [
                (tag, "mono-600", 12.2, 0.02, t["seal"]),
                (f"  ·  {lic}  ·  {rels} releases", "mono-400", 11.8, 0.02, t["ink_soft"]),
            ],
            x=808, y=39, default_fill=t["ink_soft"], anchor="end",
        ),
        # Giant clean title
        at.text("antigravity-", 32, 108, "sans-600", 33.0, t["ink"], tracking=-0.03),
        at.text("codex-monitor", 32, 144, "sans-600", 33.0, t["ink"], tracking=-0.03),
        # Ultra-concise 2-line pitch only (zero filler!)
        at.text("Antigravity 原生 MCP App 监控面板，", 32, 188, "cjk-serif-400", 15.2, t["ink_deep"]),
        at.text("Codex / DSH 并发派单、盯盘与插队。", 32, 214, "cjk-serif-400", 15.2, t["ink_deep"]),
    ]

    # 3 big clean ink numerals
    for val, lbl, sx in [(stars, "Stars", 32), (forks, "Forks", 136), (rels, "Releases", 226)]:
        els.append(at.text(val, sx, 304, "sans-600", 35.0, t["ink"], tracking=-0.03))
        els.append(at.text(lbl, sx, 326, "mono-400", 11.8, t["ink_soft"]))
    for dx in (110, 200):
        els.append(at.text("/", dx, 300, "serif-it", 24.0, t["rule_strong"]))

    # Ink-harmonized overlapping dual-executor monitor showcase
    bx, by, bw, bh = 448.0, 66.0, 358.0, 192.0
    back_txt = [
        at.text("DSH · DeepSeek Harness", bx + 18, by + 23, "mono-500", 11.0, t["fx_back_ink"]),
        at.text("event-driven", bx + bw - 18, by + 23, "mono-400", 10.0, t["fx_back_accent"], anchor="end"),
        at.text("provider/model · subagents", bx + 18, by + 50, "mono-400", 10.0, t["fx_back_muted"]),
    ]

    fx, fy, fw, fh = 380.0, 140.0, 400.0, 204.0
    steer_str = "Steer mid-turn..."
    cur_x = fx + 24.0 + at.measure(steer_str, "mono-400", 11.0) + 4.0
    front_txt = [
        at.text("monitor.app", fx + 50, fy + 24, "mono-500", 11.2, t["ink_deep"]),
        at.text(tag, fx + 138, fy + 24, "mono-400", 10.2, t["ink_soft"]),
        at.text("Codex", fx + fw - 82, fy + 23.5, "mono-600", 10.2, t["seal"], anchor="middle"),
        at.text("DSH", fx + fw - 30, fy + 23.5, "mono-500", 10.2, t["mineral"], anchor="middle"),

        at.text("dispatch-042", fx + 26, fy + 80, "mono-600", 11.4, t["ink"]),
        at.text("RUNNING", fx + fw - 20, fy + 79.5, "mono-600", 10.0, t["bamboo"], anchor="end", tracking=0.05),

        at.text("$  pytest tests/test_dispatch.py", fx + 26, fy + 111, "mono-400", 10.6, t["ink_deep"]),
        at.text("PASS", fx + fw - 40, fy + 110.5, "mono-600", 9.4, t["bamboo"], anchor="middle"),

        at.text("~  plugin/mcp_server.py", fx + 26, fy + 135, "mono-400", 10.6, t["ink_deep"]),
        at.text("+48", fx + fw - 74, fy + 134.5, "mono-500", 9.4, t["bamboo"], anchor="middle"),
        at.text("-12", fx + fw - 36, fy + 134.5, "mono-500", 9.4, t["seal"], anchor="middle"),

        at.text(steer_str, fx + 24, fy + 178, "mono-400", 11.0, t["ink_soft"]),
        at.text("OPEN ↗", fx + fw - 44, fy + 177.5, "mono-600", 9.5, t["seal_text"], anchor="middle"),
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="366" viewBox="0 0 840 366" role="img" aria-label="Featured open-source project: antigravity-codex-monitor ({esc(tag)}, {stars} stars, {forks} forks, {rels} releases)">
  <title>antigravity-codex-monitor</title>
  <defs>
    <clipPath id="fg-sh-{s}"><rect x="4" y="2" width="832" height="362" rx="12"/></clipPath>
    <clipPath id="fg-bar-{s}"><rect x="{fx + 16:.1f}" y="{fy + 49:.1f}" width="{fw - 32:.1f}" height="5.5" rx="2.75"/></clipPath>
    <linearGradient id="fg-pc-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["seal"]}"/>
      <stop offset="100%" stop-color="{t["ochre"]}"/>
    </linearGradient>
    <linearGradient id="fg-gl-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.60"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes fgSw {{ 0% {{ transform: translateX(-100px); }} 100% {{ transform: translateX(390px); }} }}
      @keyframes fgCur {{ 0%, 49% {{ opacity: 0.92; }} 50%, 100% {{ opacity: 0; }} }}
      @keyframes fgDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.28; }} }}
      @keyframes fgEq {{ 0%, 100% {{ transform: scaleY(0.32); }} 50% {{ transform: scaleY(1); }} }}
      .fg-sweep {{ animation: fgSw 3.2s ease-in-out infinite; }}
      .fg-cur {{ animation: fgCur 1.1s steps(1) infinite; }}
      .fg-dot {{ animation: fgDot 1.9s ease-in-out infinite; }}
      .fg-eq {{ transform-box: fill-box; transform-origin: bottom; animation: fgEq 1.4s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .fg-sweep, .fg-cur, .fg-dot, .fg-eq {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#fg-sh-{s})">
    <rect x="4" y="2" width="832" height="362" fill="{t["paper"]}"/>
{bg_ink}
    <line x1="32" y1="54" x2="808" y2="54" stroke="{t["paper_border"]}" stroke-width="0.9"/>
    <line x1="32" y1="254" x2="342" y2="254" stroke="{t["paper_border"]}" stroke-width="0.9"/>

    <!-- Back dark-ink DSH pane -->
    <g>
      <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="10" fill="{t["fx_back_bg"]}" stroke="{t["fx_back_line"]}" stroke-width="1"/>
      <line x1="{bx:.1f}" y1="{by + 34:.1f}" x2="{bx + bw:.1f}" y2="{by + 34:.1f}" stroke="{t["fx_back_line"]}" stroke-width="0.9"/>
      <rect x="{bx + 18:.1f}" y="{by + 61:.1f}" width="212" height="4" rx="2" fill="#253538"/>
      <rect x="{bx + 18:.1f}" y="{by + 61:.1f}" width="146" height="4" rx="2" fill="{t["fx_back_accent"]}"/>
      <g fill="{t["fx_back_accent"]}" opacity="0.86">
        <rect x="{bx + bw - 48:.1f}" y="{by + 47:.1f}" width="2.8" height="15" rx="1" class="fg-eq" style="animation-delay:0.0s"/>
        <rect x="{bx + bw - 41:.1f}" y="{by + 47:.1f}" width="2.8" height="15" rx="1" class="fg-eq" style="animation-delay:0.22s"/>
        <rect x="{bx + bw - 34:.1f}" y="{by + 47:.1f}" width="2.8" height="15" rx="1" class="fg-eq" style="animation-delay:0.46s"/>
        <rect x="{bx + bw - 27:.1f}" y="{by + 47:.1f}" width="2.8" height="15" rx="1" class="fg-eq" style="animation-delay:0.14s"/>
        <rect x="{bx + bw - 20:.1f}" y="{by + 47:.1f}" width="2.8" height="15" rx="1" class="fg-eq" style="animation-delay:0.36s"/>
      </g>
      {"".join(back_txt)}
    </g>

    <!-- Soft shadow -->
    <rect x="{fx + 6:.1f}" y="{fy + 8:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="10" fill="{t["fx_shadow"]}" opacity="{"0.38" if dark else "0.08"}"/>

    <!-- Front Xuan-paper Codex monitor.app pane -->
    <g>
      <rect x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="10" fill="{t["fx_front_bg"]}" stroke="{t["fx_front_line"]}" stroke-width="1"/>
      <path d="M{fx:.1f},{fy + 10:.1f} Q{fx:.1f},{fy:.1f} {fx + 10:.1f},{fy:.1f} L{fx + fw - 10:.1f},{fy:.1f} Q{fx + fw:.1f},{fy:.1f} {fx + fw:.1f},{fy + 10:.1f} L{fx + fw:.1f},{fy + 38:.1f} L{fx:.1f},{fy + 38:.1f} Z" fill="{t["fx_front_bar"]}"/>
      <line x1="{fx:.1f}" y1="{fy + 38:.1f}" x2="{fx + fw:.1f}" y2="{fy + 38:.1f}" stroke="{t["fx_front_line"]}" stroke-width="0.9"/>
      <circle cx="{fx + 16:.1f}" cy="{fy + 19:.1f}" r="3.2" fill="{t["seal"]}" opacity="0.82"/>
      <circle cx="{fx + 27:.1f}" cy="{fy + 19:.1f}" r="3.2" fill="{t["ochre"]}" opacity="0.82"/>
      <circle cx="{fx + 38:.1f}" cy="{fy + 19:.1f}" r="3.2" fill="{t["bamboo"]}" opacity="0.82"/>

      <rect x="{fx + fw - 110:.1f}" y="{fy + 9:.1f}" width="56" height="20" rx="4" fill="{t["seal_soft"]}"/>
      <rect x="{fx + fw - 49:.1f}" y="{fy + 9:.1f}" width="38" height="20" rx="4" fill="{t["mineral_soft"]}"/>

      <!-- Cinnabar-ochre sweeping progress bar -->
      <rect x="{fx + 16:.1f}" y="{fy + 49:.1f}" width="{fw - 32:.1f}" height="5.5" rx="2.75" fill="{t["paper_alt"]}"/>
      <g clip-path="url(#fg-bar-{s})">
        <rect x="{fx + 16:.1f}" y="{fy + 49:.1f}" width="272" height="5.5" rx="2.75" fill="url(#fg-pc-{s})"/>
        <rect x="{fx + 16:.1f}" y="{fy + 49:.1f}" width="92" height="5.5" fill="url(#fg-gl-{s})" class="fg-sweep"/>
      </g>

      <line x1="{fx + 16:.1f}" y1="{fy + 66:.1f}" x2="{fx + 16:.1f}" y2="{fy + 144:.1f}" stroke="{t["seal"]}" stroke-width="2.6" stroke-linecap="round"/>
      <circle cx="{fx + fw - 79:.1f}" cy="{fy + 76:.1f}" r="2.7" fill="{t["bamboo"]}" class="fg-dot"/>
      <line x1="{fx + 26:.1f}" y1="{fy + 92:.1f}" x2="{fx + fw - 16:.1f}" y2="{fy + 92:.1f}" stroke="{t["fx_front_line"]}" stroke-width="0.85"/>

      <rect x="{fx + fw - 62:.1f}" y="{fy + 99:.1f}" width="44" height="16" rx="3.5" fill="{t["bamboo_soft"]}"/>
      <rect x="{fx + fw - 92:.1f}" y="{fy + 123:.1f}" width="35" height="16" rx="3.5" fill="{t["bamboo_soft"]}"/>
      <rect x="{fx + fw - 52:.1f}" y="{fy + 123:.1f}" width="34" height="16" rx="3.5" fill="{t["seal_soft"]}"/>

      <!-- Steer composer -->
      <rect x="{fx + 16:.1f}" y="{fy + 158:.1f}" width="{fw - 32:.1f}" height="32" rx="6" fill="{t["fx_front_inset"]}" stroke="{t["fx_front_line"]}" stroke-width="0.9"/>
      <rect x="{cur_x:.1f}" y="{fy + 167:.1f}" width="1.5" height="14" fill="{t["seal"]}" class="fg-cur"/>
      <rect x="{fx + fw - 72:.1f}" y="{fy + 162.5:.1f}" width="56" height="23" rx="4" fill="{t["seal"]}"/>

      {"".join(front_txt)}
    </g>

{seal_main}
    {chr(10).join("    " + e for e in els)}
  </g>
  <rect x="4" y="2" width="832" height="362" rx="12" fill="none" stroke="{t["paper_border"]}" stroke-width="1"/>
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 3: Ultra-Clean 2-Line Ink Footnote — dsh-tray & HRIG (840 x 106)
# ---------------------------------------------------------------------------

def render_works(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    at = GlyphAtlas(f"wk{s}_")
    by_name = {c["name"]: c for c in data["companions"]}

    lines, dots, els = [], [], []
    y0, rh = 8.0, 46.0
    for idx, sp in enumerate(COMPANION_REPOS):
        it = by_name.get(sp["name"], {})
        lang = it.get("language") or ("JavaScript" if idx == 0 else "Python")
        stars = int(it.get("stars", 0))
        tag = it.get("tag") or sp["tag_fallback"]
        pushed = it.get("pushed_at") or "2026-11"
        yt = y0 + idx * rh
        ym = yt + 28.0
        lcol = t["langs"].get(lang, t["langs"]["Other"])

        lines.append(f'  <line x1="8" y1="{yt:.1f}" x2="832" y2="{yt:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>')
        dots.append(f'  <circle cx="16" cy="{ym - 4.5:.1f}" r="3.2" fill="{t["mineral"] if idx == 0 else t["seal"]}"/>')
        els.append(at.text(sp["name"], 30, ym, "sans-600", 15.8, t["ink"], tracking=-0.015))
        els.append(at.text(sp["summary"], 298, ym, "cjk-serif-400", 14.0, t["ink_mid"]))

        meta = f"★ {stars}" if stars > 0 else (tag if idx == 0 else pushed)
        dots.append(f'  <circle cx="678" cy="{ym - 4.2:.1f}" r="3.2" fill="{lcol}"/>')
        els.append(at.text(lang, 688, ym, "sans-500", 12.6, t["ink_mid"]))
        els.append(at.text(f"{meta} ↗", 830, ym, "mono-400", 12.0, t["ink_soft"], anchor="end"))

    lines.append(f'  <line x1="8" y1="{y0 + len(COMPANION_REPOS) * rh:.1f}" x2="832" y2="{y0 + len(COMPANION_REPOS) * rh:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="106" viewBox="0 0 840 106" role="img" aria-label="Additional works: dsh-tray-restart-on-update and HRIG">
  <title>Additional Works</title>
  <defs>
{at.defs_xml()}
  </defs>
{chr(10).join(lines)}
{chr(10).join(dots)}
  {chr(10).join("  " + e for e in els)}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 4: 《墨迹 · 五十三周山峦》 Ink Stats + Language + Topography + Colophon
# (840 x 430)
# ---------------------------------------------------------------------------

def render_ink_pulse(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"ip{s}_")
    m = data["metrics"]
    weeks = data["calendar_weeks"][-53:]
    n_weeks = len(weeks)

    els: list[str] = []

    # Top 4 giant ink numerals (sparse, huge, calm!)
    streak_v = f"{m['current_streak']}d" if m["current_streak"] > 0 else f"{m['longest_streak']}d"
    stat_cols = [
        (fmt_int(m["contributions_total"]), "贡献", t["ink"]),
        (fmt_int(m["commits"]) if m["commits"] is not None else "-", "提交", t["ink"]),
        (fmt_int(m["stars"]), "星标", t["ink"]),
        (streak_v, "连击", t["seal"]),
    ]
    step = 824.0 / len(stat_cols)
    for i, (val, lbl, vcol) in enumerate(stat_cols):
        cx = 8.0 + i * step + step * 0.5
        els.append(at.text(val, cx, 44, "sans-600", 38.0, vcol, anchor="middle", tracking=-0.03))
        els.append(at.text(lbl, cx, 68, "cjk-serif-400", 13.5, t["ink_soft"], anchor="middle", tracking=0.14))
        if i > 0:
            sx = 8.0 + i * step
            els.append(at.text("/", sx, 41, "serif-it", 24.0, t["rule_strong"], anchor="middle"))

    # Minimal ink-wash Language Spectrum strip (y=96..132)
    total_bytes = int(data["languages"]["total_bytes"])
    raw_items = data["languages"]["items"]
    if total_bytes > 0 and raw_items:
        if len(raw_items) <= 5:
            langs = [(it["name"], it["bytes"] * 100.0 / total_bytes) for it in raw_items]
        else:
            langs = [(it["name"], it["bytes"] * 100.0 / total_bytes) for it in raw_items[:4]]
            rest = sum(it["bytes"] for it in raw_items[4:])
            langs.append(("Other", rest * 100.0 / total_bytes))
    else:
        langs = [("Python", 100.0)]

    bx, by, bw, bh = 8.0, 96.0, 824.0, 7.5
    seg_gap = 2.5
    usable = bw - seg_gap * max(0, len(langs) - 1)
    cx = bx
    lang_segs = []
    for i, (lname, pct) in enumerate(langs):
        col = t["langs"].get(lname, t["langs"]["Other"])
        sw = (bx + bw - cx) if i == len(langs) - 1 else max(6.0, usable * pct / 100.0)
        lang_segs.append(f'    <rect x="{cx:.2f}" y="{by:.1f}" width="{sw:.2f}" height="{bh:.1f}" fill="{col}"/>')
        cx += sw + seg_gap

    lang_dots = []
    lx = 10.0
    for lname, pct in langs[:5]:
        col = t["langs"].get(lname, t["langs"]["Other"])
        lang_dots.append(f'  <circle cx="{lx + 3.5:.1f}" cy="121.5" r="3.5" fill="{col}"/>')
        els.append(
            at.rich_text(
                [
                    (f"{lname} ", "sans-500", 12.6, -0.01, t["ink_deep"]),
                    (f"{pct:.1f}%", "mono-400", 11.4, 0.0, t["ink_soft"]),
                ],
                x=lx + 12.0, y=126, default_fill=t["ink_deep"],
            )
        )
        lx += at.measure(f"{lname} {pct:.1f}%", "sans-500", 12.6) + 32.0

    # 53-week Living Ink-Wash Mountain & Ink-Droplet Landscape (y=152..362)
    grid_x = 44.0
    grid_y = 248.0
    cell = 11.4
    gap = 3.6
    pitch = cell + gap
    grid_w = max(1, n_weeks) * pitch - gap
    grid_right = grid_x + grid_w

    sky_top = 152.0
    sky_base = 216.0
    sky_h = sky_base - sky_top

    weekly_sums = [sum(d["count"] for d in w) for w in weeks]
    max_week = max(max(weekly_sums, default=1), 1)

    ridge_pts: list[tuple[float, float]] = []
    echo_pts: list[tuple[float, float]] = []
    pines_svg: list[str] = []
    for wi, wsum in enumerate(weekly_sums):
        cx = grid_x + wi * pitch + cell * 0.5
        foothill = 3.0 + math.sin(wi * 0.30 + 0.5) * 1.8 + math.cos(wi * 0.62) * 0.9
        norm = math.sqrt(wsum / max_week) if wsum > 0 else 0.0
        elev = foothill + norm * (sky_h - 10.0)
        py = sky_base - elev
        ridge_pts.append((cx, py))
        echo_pts.append((cx, sky_base - (foothill * 1.5 + norm * (sky_h - 18.0) * 0.60)))
        if wsum > 0:
            ph = 9.0 + norm * 14.0
            pcol = t["seal"] if wsum >= max_week * 0.65 else t["ink_deep"]
            pines_svg.append("    " + mini_ink_pine(cx, py + 0.6, ph, pcol, 0.58 + norm * 0.36))

    ridge_line = smooth_path(ridge_pts)
    echo_line = smooth_path(echo_pts)
    ridge_area = f"{ridge_line} L{ridge_pts[-1][0]:.1f},{sky_base:.1f} L{ridge_pts[0][0]:.1f},{sky_base:.1f} Z" if ridge_pts else ""
    echo_area = f"{echo_line} L{echo_pts[-1][0]:.1f},{sky_base:.1f} L{echo_pts[0][0]:.1f},{sky_base:.1f} Z" if echo_pts else ""

    # Peak vermilion blossom callout
    peak_svg = ""
    if m["peak_count"] > 0 and ridge_pts:
        pwi = min(max(0, m["peak_week_idx"]), len(ridge_pts) - 1)
        pkx, pky = ridge_pts[pwi]
        p_note = f"peak {m['peak_count']} · {fmt_md(m['peak_date'])}"
        if pkx > grid_right - 160:
            tx, anchor, lx_end = pkx - 22.0, "end", pkx - 16.0
        else:
            tx, anchor, lx_end = pkx + 22.0, "start", pkx + 16.0
        els.append(at.text(p_note, tx, 165, "serif-it", 13.5, t["seal"], anchor=anchor))
        peak_svg = (
            f'  <line x1="{pkx:.1f}" y1="{pky:.1f}" x2="{pkx:.1f}" y2="{sky_base:.1f}" stroke="{t["seal"]}" stroke-width="0.95" stroke-dasharray="2 2.5" opacity="0.62"/>\n'
            f'  <line x1="{lx_end:.1f}" y1="161.5" x2="{pkx + (-5 if anchor == "end" else 5):.1f}" y2="{pky:.1f}" stroke="{t["seal"]}" stroke-width="0.85" opacity="0.58"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="6" fill="none" stroke="{t["seal"]}" stroke-width="1" class="pk-ring"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="3" fill="{t["seal"]}"/>'
        )

    # Month & weekday labels
    last_m, last_mx = "", -100.0
    for wi, w in enumerate(weeks):
        if not w:
            continue
        ym = w[0]["date"][:7]
        if ym != last_m:
            mx = grid_x + wi * pitch
            if mx - last_mx >= 40.0 and mx <= grid_right - 18.0:
                els.append(at.text(MONTH_ABBR[int(ym[5:7])], mx, 237.5, "mono-400", 10.6, t["ink_soft"]))
                last_mx = mx
            last_m = ym

    for row_idx, wd in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        wy = grid_y + row_idx * pitch + cell * 0.78
        els.append(at.text(wd, 36, wy, "mono-400", 10.0, t["ink_soft"], anchor="end"))

    # 53 x 7 Round Ink-Droplet Matrix (墨分五色 + 朱砂峰点)
    empty_els, active_els, active_pts = [], [], []
    sweep_dur = 12.5
    rad = cell * 0.5
    for wi, w in enumerate(weeks):
        cx0 = grid_x + wi * pitch + rad
        for d in w:
            d_obj = dt.date.fromisoformat(d["date"])
            slot = (d_obj.weekday() + 1) % 7
            cy0 = grid_y + slot * pitch + rad
            lvl = max(0, min(4, int(d["level"])))
            cnt = int(d["count"])
            if cnt == 0:
                empty_els.append(f'<circle cx="{cx0:.1f}" cy="{cy0:.1f}" r="{rad - 0.5:.1f}"/>')
            else:
                delay = (wi / max(1, n_weeks)) * sweep_dur + slot * 0.05
                active_els.append(
                    f'    <circle cx="{cx0:.1f}" cy="{cy0:.1f}" r="{rad - 0.2:.1f}" '
                    f'fill="{t["levels"][lvl]}" class="ink-dot" style="animation-delay:{delay:.2f}s"/>'
                )
                active_pts.append((cx0, cy0))

    trail_svg = ""
    if len(active_pts) >= 2:
        pts = active_pts
        if len(pts) > 40:
            step_i = (len(pts) - 1) / 39.0
            pts = [pts[int(round(i * step_i))] for i in range(40)]
        trail_d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        orb_dur = max(8.0, min(14.5, len(pts) * 0.44))
        trail_svg = (
            f'  <path d="{trail_d}" fill="none" stroke="{t["seal"]}" stroke-width="0.9" '
            f'stroke-dasharray="1.8 4.4" opacity="{"0.30" if dark else "0.24"}"/>\n'
            f'  <g class="ffly">\n'
            f'    <circle r="8.5" fill="{t["seal"]}" opacity="0.22"/>\n'
            f'    <circle r="3.4" fill="{t["seal"]}"/>\n'
            f'    <circle r="1.4" fill="#FFFFFF" opacity="0.94"/>\n'
            f'    <animateMotion dur="{orb_dur:.1f}s" repeatCount="indefinite" path="{trail_d}"/>\n'
            f'    <animate attributeName="opacity" values="0;1;1;1;0" keyTimes="0;0.06;0.5;0.94;1" dur="{orb_dur:.1f}s" repeatCount="indefinite"/>\n'
            f'  </g>'
        )

    # Sparse ink legend
    els.append(at.text(f"{m['active_days']} active days · synced {data['synced_date']}", 44, 372, "mono-400", 11.0, t["ink_soft"]))
    els.append(at.text("淡", 724, 372, "cjk-serif-400", 11.4, t["ink_soft"], anchor="end"))
    leg_dots = []
    for i, lc in enumerate(t["levels"]):
        lx = 738 + i * 15.0
        st = f' stroke="{t["l0_stroke"]}" stroke-width="0.6"' if i == 0 else ""
        leg_dots.append(f'  <circle cx="{lx:.1f}" cy="367.5" r="4.8" fill="{lc}"{st}/>')
    els.append(at.text("浓", 826, 372, "cjk-serif-400", 11.4, t["ink_soft"], anchor="end"))

    # Traditional painting inscription (落款 + 小朱印)
    els.append(at.text("林境观雨，静察智行", 10, 418, "cjk-serif-400", 14.2, t["ink_mid"], tracking=0.14))
    colophon_seal = vermilion_seal(at, 808, 400, 22, ["林"], t["seal"], t["seal_text"])
    els.append(at.text(f"@{data['username']}", 798, 416, "mono-400", 11.4, t["ink_soft"], anchor="end"))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="430" viewBox="0 0 840 430" role="img" aria-label="GitHub ink-wash activity scroll: {fmt_int(m['contributions_total'])} contributions across 53 weeks">
  <title>墨迹 · 五十三周山峦</title>
  <defs>
    <clipPath id="ip-bar-{s}"><rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3.75"/></clipPath>
    <linearGradient id="ip-r-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["ink_deep"]}" stop-opacity="{"0.30" if dark else "0.26"}"/>
      <stop offset="100%" stop-color="{t["ink_deep"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ip-e-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["mtn_1"]}" stop-opacity="{"0.24" if dark else "0.22"}"/>
      <stop offset="100%" stop-color="{t["mtn_1"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ip-sw-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["mtn_2"]}" stop-opacity="0"/>
      <stop offset="76%" stop-color="{t["mtn_2"]}" stop-opacity="{"0.12" if dark else "0.08"}"/>
      <stop offset="100%" stop-color="{t["ink_mid"]}" stop-opacity="{"0.26" if dark else "0.18"}"/>
    </linearGradient>
    <clipPath id="ip-cl-{s}"><rect x="{grid_x:.1f}" y="144" width="{grid_w:.1f}" height="214"/></clipPath>
{at.defs_xml()}
    <style>
      @keyframes ipSw {{ 0% {{ transform: translateX(-68px); opacity: 0; }} 5% {{ opacity: 1; }} 92% {{ opacity: 1; }} 100% {{ transform: translateX({grid_w + 18:.1f}px); opacity: 0; }} }}
      @keyframes inkP {{ 0%, 100% {{ opacity: 0.90; }} 8% {{ opacity: 1; }} 22% {{ opacity: 0.85; }} }}
      @keyframes pkR {{ 0%, 100% {{ transform: scale(1); opacity: 0.72; }} 50% {{ transform: scale(1.95); opacity: 0; }} }}
      .ip-sweep {{ animation: ipSw {sweep_dur:.1f}s linear -2.8s infinite; }}
      .ink-dot {{ animation: inkP {sweep_dur:.1f}s ease-in-out infinite; }}
      .pk-ring {{ transform-box: fill-box; transform-origin: center; animation: pkR 2.9s ease-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .ip-sweep, .ink-dot, .pk-ring {{ animation: none !important; }}
        .ffly {{ display: none; }}
      }}
    </style>
  </defs>

  <!-- Language ink bar -->
  <g clip-path="url(#ip-bar-{s})">
{chr(10).join(lang_segs)}
  </g>
{chr(10).join(lang_dots)}

  <!-- Subtle ink mountain baseline -->
  <line x1="{grid_x:.1f}" y1="{sky_base:.1f}" x2="{grid_right:.1f}" y2="{sky_base:.1f}" stroke="{t["rule_strong"]}" stroke-width="0.8"/>

  <!-- 53-week ink-wash mountain skyline -->
  <path d="{echo_area}" fill="url(#ip-e-{s})"/>
  <path d="{echo_line}" fill="none" stroke="{t["mtn_1"]}" stroke-width="0.9" opacity="0.52"/>
  <path d="{ridge_area}" fill="url(#ip-r-{s})"/>
  <g>
{chr(10).join(pines_svg)}
  </g>
  <path d="{ridge_line}" fill="none" stroke="{t["ink_deep"]}" stroke-width="1.5" stroke-linecap="round"/>
{peak_svg}

  <!-- 53 x 7 Round ink-droplet calendar -->
  <g fill="{t["levels"][0]}" stroke="{t["l0_stroke"]}" stroke-width="0.55">
    {"".join(empty_els)}
  </g>
  <g>
{chr(10).join(active_els)}
  </g>

  <!-- Gentle rain-mist sweep across the ink landscape -->
  <g clip-path="url(#ip-cl-{s})">
    <g class="ip-sweep">
      <rect x="{grid_x:.1f}" y="144" width="60" height="214" fill="url(#ip-sw-{s})"/>
      <line x1="{grid_x + 60:.1f}" y1="144" x2="{grid_x + 60:.1f}" y2="356" stroke="{t["ink_mid"]}" stroke-width="0.85" opacity="0.34"/>
      <line x1="{grid_x + 42:.1f}" y1="158" x2="{grid_x + 38:.1f}" y2="171" stroke="{t["rain"]}" stroke-width="0.8" stroke-opacity="0.34" stroke-linecap="round"/>
      <line x1="{grid_x + 24:.1f}" y1="184" x2="{grid_x + 20:.1f}" y2="196" stroke="{t["rain"]}" stroke-width="0.8" stroke-opacity="0.28" stroke-linecap="round"/>
    </g>
  </g>

{trail_svg}
{chr(10).join(leg_dots)}

  <!-- Closing ink rule & traditional inscription seal -->
  <line x1="8" y1="392" x2="832" y2="392" stroke="{t["rule"]}" stroke-width="0.85"/>
{colophon_seal}

  {chr(10).join("  " + e for e in els)}
</svg>
"""


def write_all_assets(data: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    renderers = [
        ("scroll", render_scroll),
        ("flagship", render_flagship),
        ("works", render_works),
        ("ink-pulse", render_ink_pulse),
    ]
    written: list[Path] = []
    for base, fn in renderers:
        for mode in ("light", "dark"):
            out_path = ASSETS_DIR / f"{base}-{mode}.svg"
            out_path.write_text(fn(data, mode), encoding="utf-8", newline="\n")
            written.append(out_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Lyl101010 Chinese ink-wash GitHub profile SVGs.")
    parser.add_argument("--username", default=os.environ.get("GITHUB_USERNAME", DEFAULT_USERNAME))
    parser.add_argument("--from-snapshot", action="store_true")
    parser.add_argument("--force-date", action="store_true")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if args.from_snapshot:
        if not SNAPSHOT_PATH.exists():
            print(f"Snapshot not found: {SNAPSHOT_PATH}", file=sys.stderr)
            return 1
        data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    else:
        fresh = fetch_profile_data(args.username, token=token)
        if SNAPSHOT_PATH.exists() and not args.force_date:
            prev = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
            if canonical_payload(prev) == canonical_payload(fresh):
                fresh["synced_date"] = prev.get("synced_date", fresh["synced_date"])
        data = fresh
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_PATH.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    written = write_all_assets(data)
    m = data["metrics"]
    fg = data["flagship"]
    print(
        f"Rendered {len(written)} ink-wash SVGs for @{data['username']} "
        f"(stars={m['stars']}, forks={m['forks']}, repos={m['public_repos']}, "
        f"contribs={m['contributions_total']}, flagship={fg['latest_tag']} / {fg['stars']}★, "
        f"synced={data['synced_date']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

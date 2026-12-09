#!/usr/bin/env python3
"""Build dual-theme (light/dark) open-canvas editorial SVG spreads for Lyl101010.

Fetches live public GitHub data via REST & GraphQL APIs (stdlib only) and outlines
open-source SIL OFL 1.1 typography into deduplicated SVG vector paths via fontTools
so every browser/OS renders identical typography despite raw.githubusercontent.com's
strict Content-Security-Policy.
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
        "kind": "Original",
        "accent": "slate_teal",
        "tag_fallback": "v0.1.0",
        "summary": "Windows 托盘重启插件 · 更新前自动恢复菜单，支持 SHA-256 备份与回退",
    },
    {
        "name": "IntrinsicWeather",
        "kind": "Fork · Patch",
        "accent": "emerald",
        "tag_fallback": "CVPR '26",
        "summary": "CVPR '26 本征空间天气编辑 · 补充 512px 预训练渲染器推理校验与守护脚本",
    },
    {
        "name": "HRIG",
        "kind": "Fork · Patch",
        "accent": "terracotta",
        "tag_fallback": "Rain Synth",
        "summary": "可控极端降雨图像合成 · 修复实景推理随机种子、计时与掩码路径处理",
    },
]

# Open-canvas editorial palettes designed directly over GitHub Light (#FFFFFF)
# and GitHub Dark (#0D1117 / #22272E dimmed) — no nested box soup.
THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "suffix": "l",
        "ink": "#191E1B",
        "ink_body": "#36413B",
        "ink_muted": "#66716A",
        "ink_faint": "#969F98",
        "rule": "#E1DCD1",
        "rule_strong": "#CBC4B5",
        # Single tactile paper sheet (Flagship showcase + tiny floating tags)
        "sheet": "#F5F1E8",
        "sheet_alt": "#EFE9DC",
        "sheet_border": "#DDD6C7",
        "tag_bg": "#FBF9F4",
        # Accents (botanical moss, warm Anthropic-like terracotta, rain slate)
        "emerald": "#25664C",
        "emerald_soft": "#DDECE4",
        "terracotta": "#C45B37",
        "terracotta_soft": "#F6E3DB",
        "slate_teal": "#2F6578",
        "slate_teal_soft": "#DDEAF0",
        "amber": "#A7761F",
        # Arch botanical portal colors
        "sky_top": "#D8E4DD",
        "sky_mid": "#E9ECE6",
        "sky_bot": "#F6F1E6",
        "orb_core": "#F9E5BE",
        "orb_glow": "#E5B572",
        "mtn_0": "#C2D1C8",
        "mtn_1": "#9CB3A6",
        "mtn_2": "#729081",
        "tree_far": "#7D9B8D",
        "tree_mid": "#466B5A",
        "tree_near": "#214033",
        "mist": "#F9F6EE",
        "rain": "#2F6578",
        "beam": "#FFF6E3",
        "beam_edge": "#25664C",
        "contour": "#6E7F75",
        # Flagship dual-pane vignette (front = warm paper Codex, back = dark slate DSH)
        "fx_front_bg": "#FCFBF8",
        "fx_front_bar": "#F1ECE2",
        "fx_front_line": "#DFD8C9",
        "fx_front_inset": "#F3EFE6",
        "fx_front_shadow": "#191E1B",
        "fx_back_bg": "#152126",
        "fx_back_bar": "#1B2A30",
        "fx_back_line": "#2B4049",
        "fx_back_ink": "#DCE9EE",
        "fx_back_muted": "#7FA0AD",
        "fx_back_accent": "#66BDD4",
        "fx_add_bg": "#DCECE4",
        "fx_del_bg": "#F6E2DA",
        # Contribution raindrop pebble levels (L0..L4)
        "levels": ["#ECE7DC", "#BBDCCB", "#6FB496", "#2B7A5C", "#C45B37"],
        "l0_stroke": "#E0D9CA",
        # Language ribbon colors
        "langs": {
            "Python": "#25664C",
            "TypeScript": "#2F6578",
            "JavaScript": "#B88424",
            "CSS": "#C45B37",
            "PowerShell": "#517E8B",
            "Shell": "#5B8A61",
            "HTML": "#B55D4C",
            "Other": "#909792",
        },
    },
    "dark": {
        "suffix": "d",
        "ink": "#F0F2EC",
        "ink_body": "#B3BFB7",
        "ink_muted": "#7C8B82",
        "ink_faint": "#4F5E55",
        "rule": "#232E29",
        "rule_strong": "#33423B",
        # Single tactile dark paper sheet
        "sheet": "#141C18",
        "sheet_alt": "#1A241F",
        "sheet_border": "#26342D",
        "tag_bg": "#111915",
        # Accents
        "emerald": "#52CC9B",
        "emerald_soft": "#153428",
        "terracotta": "#EB8661",
        "terracotta_soft": "#341F18",
        "slate_teal": "#6AC0D8",
        "slate_teal_soft": "#152F38",
        "amber": "#E8BC66",
        # Arch botanical portal colors
        "sky_top": "#07100E",
        "sky_mid": "#0E1D19",
        "sky_bot": "#1A322B",
        "orb_core": "#E0F2E9",
        "orb_glow": "#52CC9B",
        "mtn_0": "#1A322B",
        "mtn_1": "#132620",
        "mtn_2": "#0D1B17",
        "tree_far": "#203F35",
        "tree_mid": "#152D25",
        "tree_near": "#091712",
        "mist": "#88B9A6",
        "rain": "#7ECDE2",
        "beam": "#52CC9B",
        "beam_edge": "#52CC9B",
        "contour": "#5F7E70",
        # Flagship dual-pane vignette
        "fx_front_bg": "#101815",
        "fx_front_bar": "#17231E",
        "fx_front_line": "#2A3B33",
        "fx_front_inset": "#1A2722",
        "fx_front_shadow": "#000000",
        "fx_back_bg": "#142229",
        "fx_back_bar": "#1A2D36",
        "fx_back_line": "#2B4653",
        "fx_back_ink": "#DCEBF0",
        "fx_back_muted": "#7FA2B0",
        "fx_back_accent": "#6AC0D8",
        "fx_add_bg": "#153529",
        "fx_del_bg": "#362019",
        # Contribution raindrop pebble levels (L0..L4)
        "levels": ["#19221E", "#1A4B38", "#297A5C", "#45B58A", "#EB8661"],
        "l0_stroke": "#223029",
        # Language ribbon colors
        "langs": {
            "Python": "#52CC9B",
            "TypeScript": "#6AC0D8",
            "JavaScript": "#E8BC66",
            "CSS": "#EB8661",
            "PowerShell": "#81A9C9",
            "Shell": "#78C28B",
            "HTML": "#E08475",
            "Other": "#687C72",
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


def fmt_bytes(size: int) -> str:
    if size >= 1_000_000:
        return f"{size / 1_000_000:.2f} MB"
    if size >= 1_000:
        return f"{size / 1_000:.0f} KB"
    return f"{size} B"


def fmt_ym(iso_str: str | None) -> str:
    if not iso_str or len(iso_str) < 7:
        return "-"
    return iso_str[:7]


def fmt_md(iso_str: str | None) -> str:
    if not iso_str or len(iso_str) < 10:
        return ""
    m = int(iso_str[5:7])
    d = int(iso_str[8:10])
    return f"{MONTH_ABBR[m]} {d:02d}"


# ---------------------------------------------------------------------------
# Vector Typography Engine (SIL OFL 1.1 fonts -> deduplicated SVG <path>+<use>)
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
    """Compact float coordinates inside SVG path strings to clean integers."""
    def _repl(m: re.Match[str]) -> str:
        val = float(m.group(0))
        iv = int(round(val))
        return str(iv)
    return re.sub(r"-?\d+\.\d+", _repl, d)


class LoadedFont:
    def __init__(self, key: str, path: Path) -> None:
        self.key = key
        self.tt = TTFont(str(path))
        self.upem = int(self.tt["head"].unitsPerEm)
        self.cmap: dict[int, str] = self.tt.getBestCmap() or {}
        self.hmtx = self.tt["hmtx"].metrics
        self.glyph_set = self.tt.getGlyphSet()
        self.path_cache: dict[str, str] = {}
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
        # Collect PairPos subtables referenced by kern feature (if available)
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
                    # Keep class-based pair lookup compact via direct resolver below
                    pass
        self._gpos_class_tables = []
        for li in kern_lookups:
            if li >= len(gpos.LookupList.Lookup):
                continue
            lookup = gpos.LookupList.Lookup[li]
            for st in lookup.SubTable:
                if getattr(st, "LookupType", lookup.LookupType) == 9:
                    st = st.ExtSubTable
                if getattr(st, "Format", None) == 2 and hasattr(st, "Class1Record"):
                    cov = set(st.Coverage.glyphs)
                    self._gpos_class_tables.append(
                        (cov, st.ClassDef1.classDefs, st.ClassDef2.classDefs, st.Class1Record)
                    )
        return pairs

    def kern(self, g1: str, g2: str) -> int:
        v = self.kern_pairs.get((g1, g2))
        if v is not None:
            return v
        for cov, cd1, cd2, c1recs in getattr(self, "_gpos_class_tables", ()):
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
    "cjk-400": "NotoSansSC-Regular.ttf",
    "cjk-500": "NotoSansSC-Medium.ttf",
}

_FONT_CACHE: dict[str, LoadedFont] = {}


def get_font(key: str) -> LoadedFont:
    f = _FONT_CACHE.get(key)
    if f is None:
        p = FONTS_DIR / FONT_FILES[key]
        f = LoadedFont(key, p)
        _FONT_CACHE[key] = f
    return f


def _cjk_pair_for(font_key: str) -> str:
    if font_key in ("sans-500", "sans-600", "sans-700", "mono-500", "mono-600"):
        return "cjk-500"
    return "cjk-400"


class GlyphAtlas:
    """Per-SVG deduplicated glyph path registry and mixed-script typesetter."""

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
        """Layout mixed spans -> (total_width, [(gid, fkey, x_px, scale, ch, y_off, fill)])."""
        placed: list[tuple[str, str, float, float, str, float, str | None]] = []
        cursor = 0.0
        for text, base_key, size_px, track_em, span_fill in spans:
            prev_font: LoadedFont | None = None
            prev_gname: str | None = None
            for ch in text:
                cp = ord(ch)
                use_key = _cjk_pair_for(base_key) if _is_cjk_char(ch) else base_key
                font = get_font(use_key)
                gname = font.cmap.get(cp)
                if gname is None:
                    # Fallback between Latin and CJK weights cleanly
                    alt_key = _cjk_pair_for(base_key) if use_key == base_key else "sans-400"
                    alt_font = get_font(alt_key)
                    gname = alt_font.cmap.get(cp)
                    if gname is not None:
                        font = alt_font
                        use_key = alt_key
                    else:
                        # Unknown character safety fallback (narrow space advance)
                        cursor += size_px * 0.45
                        prev_font = None
                        prev_gname = None
                        continue

                # Slight optical normalization for Noto Sans SC alongside Instrument Sans
                eff_size = size_px * (0.94 if use_key.startswith("cjk-") else 1.0)
                scale = eff_size / font.upem
                y_off = size_px * (-0.015 if use_key.startswith("cjk-") else 0.0)

                if prev_font is font and prev_gname is not None:
                    cursor += font.kern(prev_gname, gname) * scale

                gid = self._register(font, gname)
                if gid is not None:
                    placed.append((gid, use_key, cursor, scale, ch, y_off, span_fill))

                adv = font.advance(gname) * scale
                cursor += adv + (size_px * track_em if not use_key.startswith("cjk-") else size_px * max(0.0, track_em * 0.4))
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
            x=x,
            y=y,
            default_fill=fill,
            anchor=anchor,
            cls=cls,
            opacity=opacity,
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

        # Group contiguous glyphs sharing identical (scale, y_off, fill) to minimize SVG bytes
        subgroups: list[str] = []
        i = 0
        n = len(placed)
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
    headers = {
        "User-Agent": "lyl101010-profile-sync",
        "Accept": accept,
    }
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

    total = sum(v[0] for v in days_by_date.values())
    return {
        "total": total,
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
            weeks: list[list[dict[str, Any]]] = []
            for w in cal["weeks"]:
                weeks.append(
                    [
                        {
                            "date": d["date"],
                            "count": int(d["contributionCount"]),
                            "level": level_map.get(d["contributionLevel"], 0),
                        }
                        for d in w["contributionDays"]
                    ]
                )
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
    peak_week_idx = 0
    for wi, w in enumerate(weeks):
        if any(d["date"] == peak_day["date"] for d in w):
            peak_week_idx = wi
            break
    longest = 0
    run = 0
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
        if str(repo.get("name", "")).lower() == username.lower():
            continue
        if int(repo.get("size", 0)) <= 0:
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
        if spec["kind"] == "Original":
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
                "accent": spec["accent"],
                "tag": latest_item_tag,
                "language": raw.get("language") or "Python",
                "stars": int(raw.get("stargazers_count", 0)),
                "forks": int(raw.get("forks_count", 0)),
                "pushed_at": fmt_ym(raw.get("pushed_at")),
            }
        )

    contributions = fetch_contributions(username, token=token)
    cal_stats = compute_calendar_stats(contributions["weeks"])
    created_year = str(user.get("created_at") or "2026")[:4]
    today_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    return {
        "username": user.get("login") or username,
        "since_year": created_year,
        "synced_date": today_utc,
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
# Botanical & Editorial Vector Geometry Helpers
# ---------------------------------------------------------------------------

def smooth_path(points: list[tuple[float, float]], clamp_baseline: bool = True) -> str:
    if not points:
        return ""
    if len(points) == 1:
        return f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    parts = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    n = len(points)
    for i in range(n - 1):
        p0 = points[max(0, i - 1)]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[min(n - 1, i + 2)]
        k = 0.22
        c1x = p1[0] + (p2[0] - p0[0]) * k
        c1y = p1[1] + (p2[1] - p0[1]) * k
        c2x = p2[0] - (p3[0] - p1[0]) * k
        c2y = p2[1] - (p3[1] - p1[1]) * k
        if clamp_baseline:
            lo, hi = min(p1[1], p2[1]), max(p1[1], p2[1])
            c1y = min(hi, max(lo - 2.0, c1y))
            c2y = min(hi, max(lo - 2.0, c2y))
        parts.append(f"C{c1x:.1f},{c1y:.1f} {c2x:.1f},{c2y:.1f} {p2[0]:.1f},{p2[1]:.1f}")
    return " ".join(parts)


def ink_conifer(cx: float, base_y: float, h: float, w: float, color: str, opacity: float = 1.0) -> str:
    """Graceful 4-tier stylized cypress/cedar silhouette."""
    top = base_y - h
    b1 = top + h * 0.30
    b2 = top + h * 0.52
    b3 = top + h * 0.74
    b4 = base_y - h * 0.08
    w1, w2, w3, w4 = w * 0.21, w * 0.33, w * 0.44, w * 0.54
    tw = max(0.8, w * 0.055)
    d = (
        f"M{cx:.1f},{top:.1f} "
        f"L{cx + w1:.1f},{b1:.1f} L{cx + w1 * 0.48:.1f},{b1 - h * 0.03:.1f} "
        f"L{cx + w2:.1f},{b2:.1f} L{cx + w2 * 0.50:.1f},{b2 - h * 0.03:.1f} "
        f"L{cx + w3:.1f},{b3:.1f} L{cx + w3 * 0.54:.1f},{b3 - h * 0.03:.1f} "
        f"L{cx + w4:.1f},{b4:.1f} "
        f"L{cx + tw:.1f},{b4:.1f} L{cx + tw:.1f},{base_y:.1f} "
        f"L{cx - tw:.1f},{base_y:.1f} L{cx - tw:.1f},{b4:.1f} "
        f"L{cx - w4:.1f},{b4:.1f} "
        f"L{cx - w3 * 0.54:.1f},{b3 - h * 0.03:.1f} L{cx - w3:.1f},{b3:.1f} "
        f"L{cx - w2 * 0.50:.1f},{b2 - h * 0.03:.1f} L{cx - w2:.1f},{b2:.1f} "
        f"L{cx - w1 * 0.48:.1f},{b1 - h * 0.03:.1f} L{cx - w1:.1f},{b1:.1f} Z"
    )
    op = f' opacity="{opacity:.2f}"' if opacity < 0.99 else ""
    return f'<path d="{d}" fill="{color}"{op}/>'


def mini_pine(cx: float, base_y: float, h: float, w: float, color: str, opacity: float = 0.85) -> str:
    """Delicate 2-tier miniature conifer for the contribution skyline."""
    top = base_y - h
    b1 = top + h * 0.54
    b2 = base_y + 0.8
    w1, w2 = w * 0.34, w * 0.52
    d = (
        f"M{cx:.1f},{top:.1f} "
        f"L{cx + w1:.1f},{b1:.1f} L{cx + w1 * 0.45:.1f},{b1 - h * 0.05:.1f} "
        f"L{cx + w2:.1f},{b2:.1f} L{cx - w2:.1f},{b2:.1f} "
        f"L{cx - w1 * 0.45:.1f},{b1 - h * 0.05:.1f} L{cx - w1:.1f},{b1:.1f} Z"
    )
    return f'<path d="{d}" fill="{color}" opacity="{opacity:.2f}"/>'


def arch_path(x: float, y: float, w: float, h: float, bottom_r: float = 14.0) -> str:
    """Classical tall botanical studio arch (semicircular crown, softly rounded base)."""
    r = w * 0.5
    br = bottom_r
    return (
        f"M{x:.1f},{y + r:.1f} "
        f"A{r:.1f},{r:.1f} 0 0 1 {x + w:.1f},{y + r:.1f} "
        f"L{x + w:.1f},{y + h - br:.1f} "
        f"Q{x + w:.1f},{y + h:.1f} {x + w - br:.1f},{y + h:.1f} "
        f"L{x + br:.1f},{y + h:.1f} "
        f"Q{x:.1f},{y + h:.1f} {x:.1f},{y + h - br:.1f} Z"
    )


# ---------------------------------------------------------------------------
# Spread 1: Open-Canvas Cover — "After the Rain" (920 x 398, TRANSPARENT)
# ---------------------------------------------------------------------------

def render_cover(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"cv{s}_")
    username = data["username"]
    since = data["since_year"]

    # Top masthead folio line
    txt_blocks = [
        at.text(username.lower(), 12, 22, "mono-500", 10.2, t["ink_muted"], tracking=0.06),
        at.text(f"vol. 01  ·  est. {since}", 908, 22, "mono-400", 9.8, t["ink_faint"], anchor="end", tracking=0.05),
        # Kicker (Newsreader italic in warm terracotta)
        at.text("After the rain — field notes & open source", 12, 92, "serif-it", 14.5, t["terracotta"]),
        # Monumental wordmark (Instrument Sans SemiBold + subtle terracotta period)
        at.rich_text(
            [
                (username, "sans-600", 58.0, -0.034, t["ink"]),
                (".", "serif-disp", 60.0, 0.0, t["terracotta"]),
            ],
            x=10,
            y=158,
            default_fill=t["ink"],
        ),
        # Mixed sans + editorial italic serif thesis (Claude editorial signature)
        at.rich_text(
            [
                ("Vision ", "sans-400", 25.5, -0.015, t["ink"]),
                ("under weather,", "serif-disp", 27.5, -0.005, t["emerald"]),
            ],
            x=12,
            y=204,
            default_fill=t["ink"],
        ),
        at.rich_text(
            [
                ("agents ", "sans-400", 25.5, -0.015, t["ink"]),
                ("under observation.", "serif-disp", 27.5, -0.005, t["ink_body"]),
            ],
            x=12,
            y=236,
            default_fill=t["ink"],
        ),
        # Serene bilingual paragraph (Noto Sans SC)
        at.text("研究森林多模态数据与天气图像生成，", 12, 279, "sans-400", 13.8, t["ink_body"]),
        at.text("也在空闲时把多智能体协作工具打磨顺手。", 12, 302, "sans-400", 13.8, t["ink_body"]),
        # Quiet unboxed editorial tag stream (no rounded pill boxes!)
        at.rich_text(
            [
                ("Multimodal CV", "mono-500", 10.0, 0.02, t["ink_muted"]),
                ("   /   ", "mono-400", 10.0, 0.0, t["ink_faint"]),
                ("Weather Synthesis", "mono-500", 10.0, 0.02, t["ink_muted"]),
                ("   /   ", "mono-400", 10.0, 0.0, t["ink_faint"]),
                ("AI Agents", "mono-500", 10.0, 0.02, t["ink_muted"]),
                ("   /   ", "mono-400", 10.0, 0.0, t["ink_faint"]),
                ("Open Source", "mono-500", 10.0, 0.02, t["ink_muted"]),
            ],
            x=12,
            y=344,
            default_fill=t["ink_muted"],
        ),
    ]

    # Arch portal coordinates (breaking effortlessly in open negative space)
    ax, ay, aw, ah = 594.0, 48.0, 286.0, 300.0
    arch_d = arch_path(ax, ay, aw, ah, bottom_r=14.0)
    arch_offset_d = arch_path(ax + 10.0, ay + 8.0, aw, ah, bottom_r=14.0)

    # Organic topographic contour arcs radiating & bleeding OUTSIDE the arch
    outer_contours = []
    for i in range(5):
        r_x = 165 + i * 24
        r_y = 148 + i * 19
        cy_o = 212 + i * 5
        d = (
            f"M{738 - r_x:.1f},{cy_o + 55:.1f} "
            f"C{738 - r_x:.1f},{cy_o - r_y * 0.78:.1f} {738 + r_x * 0.92:.1f},{cy_o - r_y * 0.88:.1f} {738 + r_x:.1f},{cy_o + 38:.1f}"
        )
        op = (0.14 if dark else 0.13) * (1.0 - i * 0.15)
        outer_contours.append(f'  <path d="{d}" fill="none" stroke="{t["contour"]}" stroke-width="0.9" opacity="{op:.3f}"/>')

    # Layered forest scene inside the arch (absolute coords within ax..ax+aw, ay..ay+ah)
    r0 = f"M{ax - 10},{ay + 184} Q{ax + 68},{ay + 146} {ax + 145},{ay + 168} T{ax + aw + 10},{ay + 154} L{ax + aw + 10},{ay + ah + 10} L{ax - 10},{ay + ah + 10} Z"
    r1 = f"M{ax - 10},{ay + 214} Q{ax + 86},{ay + 180} {ax + 168},{ay + 202} T{ax + aw + 10},{ay + 188} L{ax + aw + 10},{ay + ah + 10} L{ax - 10},{ay + ah + 10} Z"
    r2 = f"M{ax - 10},{ay + 248} Q{ax + 98},{ay + 228} {ax + 190},{ay + 242} T{ax + aw + 10},{ay + 234} L{ax + aw + 10},{ay + ah + 10} L{ax - 10},{ay + ah + 10} Z"

    trees_far = [
        (20, 212, 42, 16), (44, 204, 52, 20), (74, 200, 44, 17),
        (104, 206, 48, 18), (138, 210, 56, 21), (174, 204, 46, 17),
        (208, 196, 58, 21), (240, 201, 48, 18), (268, 208, 44, 17),
    ]
    trees_mid = [
        (12, 248, 72, 28), (42, 242, 86, 33), (76, 246, 68, 26),
        (112, 239, 94, 35), (148, 247, 74, 28), (186, 240, 88, 33),
        (222, 244, 78, 29), (254, 238, 90, 34), (278, 246, 66, 25),
    ]
    trees_near = [
        (4, 304, 112, 44), (38, 306, 86, 35), (84, 304, 124, 48),
        (134, 306, 82, 33), (180, 305, 108, 42), (232, 304, 128, 49),
        (274, 306, 98, 38),
    ]
    tree_svg = []
    for tx, ty, th, tw in trees_far:
        tree_svg.append("    " + ink_conifer(ax + tx, ay + ty, th, tw, t["tree_far"], 0.72))
    for tx, ty, th, tw in trees_mid:
        tree_svg.append("    " + ink_conifer(ax + tx, ay + ty, th, tw, t["tree_mid"], 0.90))
    for tx, ty, th, tw in trees_near:
        tree_svg.append("    " + ink_conifer(ax + tx, ay + ty, th, tw, t["tree_near"], 0.98))

    # Silky diagonal rain threads (negative animation-delay so frame 0 is already alive!)
    rain_specs = [
        (36, -18, 20, "rn-a", 0.20, 0.28), (74, -26, 26, "rn-b", 0.95, 0.24),
        (112, -16, 18, "rn-c", 1.55, 0.20), (148, -32, 28, "rn-a", 0.65, 0.30),
        (186, -22, 22, "rn-b", 1.35, 0.25), (222, -28, 24, "rn-a", 1.15, 0.28),
        (258, -18, 19, "rn-c", 0.45, 0.22), (56, -42, 17, "rn-c", 1.90, 0.18),
        (130, -38, 22, "rn-b", 0.35, 0.24), (204, -44, 21, "rn-c", 1.10, 0.20),
        (242, -36, 25, "rn-b", 1.75, 0.26), (92, -30, 23, "rn-a", 1.45, 0.26),
        (168, -26, 18, "rn-c", 2.15, 0.19), (278, -24, 21, "rn-a", 0.82, 0.24),
    ]
    rain_svg = []
    for rx, ry, ln, cls, delay, sop in rain_specs:
        dx = -ln * 0.27
        rain_svg.append(
            f'    <line x1="{ax + rx:.1f}" y1="{ay + ry:.1f}" x2="{ax + rx + dx:.1f}" y2="{ay + ry + ln:.1f}" '
            f'stroke="{t["rain"]}" stroke-width="0.95" stroke-linecap="round" '
            f'stroke-opacity="{sop + (0.06 if dark else 0.04):.2f}" class="{cls}" style="animation-delay:{-delay:.2f}s"/>'
        )

    # Tiny rising atmospheric spores / fireflies inside canopy
    spores = [
        (ax + 86, ay + 228, 2.0, 0.0),
        (ax + 164, ay + 216, 1.7, 2.1),
        (ax + 224, ay + 234, 2.1, 4.0),
    ]
    spore_svg = "\n".join(
        f'    <circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr}" fill="{t["terracotta"]}" class="spore" style="animation-delay:{-sd:.1f}s"/>'
        for sx, sy, sr, sd in spores
    )

    # Faint stars in dark sky
    stars_svg = ""
    if dark:
        spts = [
            (72, 68, 1.0, 0.50), (118, 42, 1.2, 0.62), (168, 56, 0.85, 0.40),
            (218, 48, 1.0, 0.48), (144, 86, 0.8, 0.34), (96, 98, 0.9, 0.36),
            (242, 92, 0.95, 0.42),
        ]
        stars_svg = "\n".join(
            f'    <circle cx="{ax + sx:.1f}" cy="{ay + sy:.1f}" r="{sr}" fill="#E6F4EC" opacity="{sop}"/>'
            for sx, sy, sr, sop in spts
        )

    # Overlapping floating paper slip breaking lower-left edge of arch (editorial depth!)
    slip_x, slip_y, slip_w, slip_h = 528.0, 314.0, 260.0, 28.0
    cap_texts = [
        at.text("forest.multimodal  ·  rgb / depth", slip_x + 26, slip_y + 17.5, "mono-400", 9.0, t["ink_body"], cls="cap-1"),
        at.text("weather.synthesis  ·  rain / intrinsic", slip_x + 26, slip_y + 17.5, "mono-400", 9.0, t["ink_body"], cls="cap-2"),
        at.text("agent.monitor  ·  codex / dsh / mcp", slip_x + 26, slip_y + 17.5, "mono-400", 9.0, t["ink_body"], cls="cap-3"),
    ]

    # Delicate sweeping topographic bottom horizon line
    hor_pts = []
    for i in range(47):
        u = i / 46.0
        hx = 10.0 + u * 900.0
        bump = (
            math.exp(-((u - 0.18) / 0.045) ** 2) * 5.0
            + math.exp(-((u - 0.56) / 0.06) ** 2) * 7.5
            + math.exp(-((u - 0.83) / 0.05) ** 2) * 4.5
        )
        hor_pts.append((hx, 386.0 - bump))
    horizon_d = smooth_path(hor_pts)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="398" viewBox="0 0 920 398" role="img" aria-label="{esc(username)} — Vision under weather, agents under observation">
  <title>{esc(username)} — Canopy &amp; Signal</title>
  <defs>
    <linearGradient id="cv-sky-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["sky_top"]}"/>
      <stop offset="56%" stop-color="{t["sky_mid"]}"/>
      <stop offset="100%" stop-color="{t["sky_bot"]}"/>
    </linearGradient>
    <radialGradient id="cv-orb-{s}" cx="64%" cy="34%" r="42%">
      <stop offset="0%" stop-color="{t["orb_core"]}" stop-opacity="{"0.42" if dark else "0.90"}"/>
      <stop offset="36%" stop-color="{t["orb_glow"]}" stop-opacity="{"0.16" if dark else "0.28"}"/>
      <stop offset="100%" stop-color="{t["orb_glow"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="cv-mist-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["mist"]}" stop-opacity="0"/>
      <stop offset="30%" stop-color="{t["mist"]}" stop-opacity="{"0.18" if dark else "0.56"}"/>
      <stop offset="70%" stop-color="{t["mist"]}" stop-opacity="{"0.16" if dark else "0.52"}"/>
      <stop offset="100%" stop-color="{t["mist"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="cv-beam-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["beam"]}" stop-opacity="0"/>
      <stop offset="72%" stop-color="{t["beam"]}" stop-opacity="{"0.11" if dark else "0.28"}"/>
      <stop offset="100%" stop-color="{t["beam_edge"]}" stop-opacity="{"0.24" if dark else "0.09"}"/>
    </linearGradient>
    <clipPath id="cv-arch-{s}">
      <path d="{arch_d}"/>
    </clipPath>
{at.defs_xml()}
    <style>
      @keyframes rnFall {{
        0% {{ transform: translate(0px, 0px); opacity: 0; }}
        12% {{ opacity: 1; }}
        84% {{ opacity: 1; }}
        100% {{ transform: translate(-84px, 310px); opacity: 0; }}
      }}
      @keyframes mistDriftA {{
        0%, 100% {{ transform: translateX(-26px); }}
        50% {{ transform: translateX(26px); }}
      }}
      @keyframes mistDriftB {{
        0%, 100% {{ transform: translateX(22px); }}
        50% {{ transform: translateX(-22px); }}
      }}
      @keyframes beamGlide {{
        0% {{ transform: translateX(-90px); opacity: 0; }}
        8% {{ opacity: 1; }}
        88% {{ opacity: 1; }}
        96%, 100% {{ transform: translateX(310px); opacity: 0; }}
      }}
      @keyframes sporeRise {{
        0% {{ transform: translate(0px, 12px); opacity: 0; }}
        25% {{ opacity: 0.78; }}
        75% {{ opacity: 0.62; }}
        100% {{ transform: translate(8px, -38px); opacity: 0; }}
      }}
      @keyframes capA {{ 0%, 29% {{ opacity: 1; }} 33%, 96% {{ opacity: 0; }} 100% {{ opacity: 1; }} }}
      @keyframes capB {{ 0%, 31% {{ opacity: 0; }} 35%, 62% {{ opacity: 1; }} 66%, 100% {{ opacity: 0; }} }}
      @keyframes capC {{ 0%, 64% {{ opacity: 0; }} 68%, 94% {{ opacity: 1; }} 98%, 100% {{ opacity: 0; }} }}
      .rn-a {{ animation: rnFall 1.85s linear infinite; }}
      .rn-b {{ animation: rnFall 2.35s linear infinite; }}
      .rn-c {{ animation: rnFall 2.95s linear infinite; }}
      .mist-a {{ animation: mistDriftA 16s ease-in-out infinite; }}
      .mist-b {{ animation: mistDriftB 21s ease-in-out infinite; }}
      .beam-g {{ animation: beamGlide 11s ease-in-out -3.8s infinite; }}
      .spore {{ animation: sporeRise 6.2s ease-in-out infinite; }}
      .cap-1 {{ animation: capA 10.8s ease-in-out infinite; }}
      .cap-2 {{ animation: capB 10.8s ease-in-out infinite; }}
      .cap-3 {{ animation: capC 10.8s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .rn-a, .rn-b, .rn-c, .mist-a, .mist-b, .beam-g, .spore, .cap-2, .cap-3 {{ animation: none !important; }}
        .cap-1 {{ animation: none !important; opacity: 1 !important; }}
        .cap-2, .cap-3 {{ opacity: 0 !important; }}
      }}
    </style>
  </defs>

  <!-- Quiet opening folio rule & centered micro conifer emblem -->
  <line x1="12" y1="34" x2="442" y2="34" stroke="{t["rule"]}" stroke-width="0.9"/>
  <line x1="478" y1="34" x2="908" y2="34" stroke="{t["rule"]}" stroke-width="0.9"/>
  <g transform="translate(460, 26)">
    <path d="M0,0 L4.5,6.5 L-4.5,6.5 Z" fill="{t["emerald"]}" opacity="0.85"/>
    <path d="M0,4 L6,11 L-6,11 Z" fill="{t["slate_teal"]}" opacity="0.58"/>
    <circle cx="0" cy="-2" r="1.4" fill="{t["terracotta"]}"/>
  </g>

  <!-- Radiating topographic contours bleeding outside the botanical arch -->
{chr(10).join(outer_contours)}

  <!-- Editorial offset lithograph shadow-rule arch -->
  <path d="{arch_offset_d}" fill="none" stroke="{t["rule_strong"]}" stroke-width="0.9" stroke-dasharray="3 3" opacity="0.72"/>

  <!-- Botanical arched rain-forest viewport -->
  <g clip-path="url(#cv-arch-{s})">
    <rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" fill="url(#cv-sky-{s})"/>
    <rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" fill="url(#cv-orb-{s})"/>
{stars_svg}
    <circle cx="{ax + 184:.1f}" cy="{ay + 104:.1f}" r="22" fill="{t["orb_core"]}" opacity="{"0.24" if dark else "0.78"}"/>
    <circle cx="{ax + 184:.1f}" cy="{ay + 104:.1f}" r="13" fill="{t["orb_core"]}" opacity="{"0.52" if dark else "0.96"}"/>

    <path d="{r0}" fill="{t["mtn_0"]}" opacity="0.88"/>
    <path d="{r1}" fill="{t["mtn_1"]}" opacity="0.92"/>
    <ellipse cx="{ax + 140}" cy="{ay + 206}" rx="175" ry="18" fill="url(#cv-mist-{s})" class="mist-a"/>

{chr(10).join(tree_svg)}

    <path d="{r2}" fill="{t["mtn_2"]}" opacity="0.28"/>
    <ellipse cx="{ax + 152}" cy="{ay + 252}" rx="190" ry="19" fill="url(#cv-mist-{s})" class="mist-b"/>

{chr(10).join(rain_svg)}
{spore_svg}

    <!-- Sweeping sunlit / spectral vertical shaft -->
    <g class="beam-g">
      <rect x="{ax}" y="{ay}" width="66" height="{ah}" fill="url(#cv-beam-{s})"/>
      <line x1="{ax + 66}" y1="{ay}" x2="{ax + 66}" y2="{ay + ah}" stroke="{t["beam_edge"]}" stroke-width="0.75" opacity="{"0.36" if dark else "0.14"}"/>
    </g>
  </g>
  <path d="{arch_d}" fill="none" stroke="{t["rule_strong"]}" stroke-width="1"/>

  <!-- Overlapping floating paper caption breaking arch boundary -->
  <rect x="{slip_x + 2:.1f}" y="{slip_y + 3:.1f}" width="{slip_w:.1f}" height="{slip_h:.1f}" rx="4" fill="{t["fx_front_shadow"]}" opacity="{"0.30" if dark else "0.06"}"/>
  <rect x="{slip_x:.1f}" y="{slip_y:.1f}" width="{slip_w:.1f}" height="{slip_h:.1f}" rx="4" fill="{t["tag_bg"]}" stroke="{t["sheet_border"]}" stroke-width="1"/>
  <circle cx="{slip_x + 14:.1f}" cy="{slip_y + 14:.1f}" r="2.7" fill="{t["emerald"]}" class="cap-1"/>
  <circle cx="{slip_x + 14:.1f}" cy="{slip_y + 14:.1f}" r="2.7" fill="{t["slate_teal"]}" class="cap-2"/>
  <circle cx="{slip_x + 14:.1f}" cy="{slip_y + 14:.1f}" r="2.7" fill="{t["terracotta"]}" class="cap-3"/>
  {"".join(cap_texts)}

  <!-- Left editorial typography (outlined SIL OFL glyphs) -->
  {chr(10).join("  " + b for b in txt_blocks)}

  <!-- Delicate organic topographic divider -->
  <path d="{horizon_d}" fill="none" stroke="{t["rule"]}" stroke-width="1"/>
  {mini_pine(525.0, 378.8, 7.5, 4.8, t["emerald"], 0.55)}
  {mini_pine(532.0, 380.2, 5.5, 3.8, t["slate_teal"], 0.45)}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 2: Open Editorial Focus Index & Medium / Language Spectrum (920 x 266)
# ---------------------------------------------------------------------------

def render_craft(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    at = GlyphAtlas(f"cr{s}_")

    els: list[str] = [
        # Left column heading (italic serif + calm CJK)
        at.rich_text(
            [
                ("Focus & Research", "serif-it", 14.0, 0.0, t["ink_muted"]),
                ("  ·  关注与研究", "sans-400", 11.4, 0.0, t["ink_faint"]),
            ],
            x=12, y=22, default_fill=t["ink_muted"],
        ),
        # Right column heading
        at.rich_text(
            [
                ("Medium & Stack", "serif-it", 14.0, 0.0, t["ink_muted"]),
                ("  ·  工具与语言", "sans-400", 11.4, 0.0, t["ink_faint"]),
            ],
            x=564, y=22, default_fill=t["ink_muted"],
        ),
    ]

    # 4 airy hairline-divided editorial index rows (Roman numeral italics, zero boxes!)
    rows = [
        ("i.", "Forest Multimodal", "森林多模态数据", "多源林地感知、特征融合与跨模态表征", t["emerald"]),
        ("ii.", "Weather Synthesis", "天气图像生成与合成", "极端降雨合成与本征空间天气编辑", t["slate_teal"]),
        ("iii.", "Deep Learning & CV", "深度学习与计算机视觉", "可控视觉生成、复现实验与评测", t["amber"]),
        ("iv.", "AI Agent Tooling", "智能体协作与工具", "多执行器编排、MCP 协议与效率工具", t["terracotta"]),
    ]
    rule_lines: list[str] = []
    ry0 = 40.0
    row_h = 54.0
    for idx, (num, en, zh, desc, acc) in enumerate(rows):
        y_top = ry0 + idx * row_h
        rule_lines.append(f'  <line x1="12" y1="{y_top:.1f}" x2="508" y2="{y_top:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>')
        els.append(at.text(num, 14, y_top + 24, "serif-it", 14.5, acc))
        els.append(
            at.rich_text(
                [
                    (en, "sans-600", 14.2, -0.015, t["ink"]),
                    (f"   {zh}", "sans-400", 11.8, 0.0, t["ink_muted"]),
                ],
                x=46, y=y_top + 23.5, default_fill=t["ink"],
            )
        )
        els.append(at.text(desc, 46, y_top + 42.5, "sans-400", 11.4, t["ink_muted"]))
    rule_lines.append(f'  <line x1="12" y1="{ry0 + 4 * row_h:.1f}" x2="508" y2="{ry0 + 4 * row_h:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>')

    # Right column: Pure typographic toolkit lines (NO capsule badge clutter!)
    rule_lines.append(f'  <line x1="564" y1="40" x2="908" y2="40" stroke="{t["rule"]}" stroke-width="0.9"/>')
    stack_groups = [
        ("CODE", 62, [("Python", True), ("TypeScript", True), ("JavaScript", False), ("PowerShell", False), ("Shell", False), ("CSS", False)]),
        ("AGENTS", 104, [("MCP Apps", True), ("Codex CLI", True), ("DeepSeek Harness", False), ("Node.js", False)]),
        ("PRACTICE", 146, [("Deep Learning", True), ("Computer Vision", False), ("CUDA", False), ("GitHub Actions", False)]),
    ]
    for grp_lbl, gy, items in stack_groups:
        els.append(at.text(grp_lbl, 564, gy, "mono-500", 8.6, t["ink_faint"], tracking=0.11))
        spans: list[tuple[str, str, float, float, str | None]] = []
        for ii, (name, strong) in enumerate(items):
            if ii > 0:
                spans.append(("  ·  ", "sans-400", 11.5, 0.0, t["ink_faint"]))
            spans.append((name, "sans-600" if strong else "sans-400", 12.2, -0.01, t["ink"] if strong else t["ink_body"]))
        els.append(at.rich_text(spans, x=564, y=gy + 19, default_fill=t["ink_body"]))

    # Live language spectrum ribbon integrated directly into the Medium column!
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

    rule_lines.append(f'  <line x1="564" y1="184" x2="908" y2="184" stroke="{t["rule"]}" stroke-width="0.9"/>')
    els.append(at.text("LANGUAGE SPECTRUM", 564, 203, "mono-500", 8.6, t["ink_faint"], tracking=0.10))
    els.append(at.text(f"{fmt_bytes(total_bytes)} code", 908, 203, "mono-400", 8.8, t["ink_faint"], anchor="end"))

    bx, by, bw, bh = 564.0, 213.0, 344.0, 7.0
    seg_gap = 2.0
    usable = bw - seg_gap * max(0, len(langs) - 1)
    cx = bx
    segs: list[str] = []
    for i, (lname, pct) in enumerate(langs):
        col = t["langs"].get(lname, t["langs"]["Other"])
        sw = (bx + bw - cx) if i == len(langs) - 1 else max(4.0, usable * pct / 100.0)
        segs.append(f'    <rect x="{cx:.2f}" y="{by:.1f}" width="{sw:.2f}" height="{bh:.1f}" fill="{col}"/>')
        cx += sw + seg_gap

    # Compact two-row crisp legend below the ribbon
    leg_dots: list[str] = []
    lx = 564.0
    ly = 238.0
    for i, (lname, pct) in enumerate(langs[:5]):
        col = t["langs"].get(lname, t["langs"]["Other"])
        short_lbl = f"{lname} {pct:.1f}%"
        est_w = at.measure(short_lbl, "mono-400", 9.0, 0.0) + 22.0
        if lx + est_w > 914.0 and i > 0:
            lx = 564.0
            ly += 17.0
        leg_dots.append(f'  <circle cx="{lx + 3:.1f}" cy="{ly - 3.1:.1f}" r="2.8" fill="{col}"/>')
        els.append(
            at.rich_text(
                [
                    (f"{lname} ", "sans-500", 9.8, 0.0, t["ink_body"]),
                    (f"{pct:.1f}%", "mono-400", 8.8, 0.0, t["ink_muted"]),
                ],
                x=lx + 10.0, y=ly, default_fill=t["ink_body"],
            )
        )
        lx += est_w + 10.0

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="266" viewBox="0 0 920 266" role="img" aria-label="Research focus areas, toolkit, and live language composition">
  <title>Focus &amp; Medium</title>
  <defs>
    <clipPath id="cr-bar-{s}">
      <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3.5"/>
    </clipPath>
    <linearGradient id="cr-sheen-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.40"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes crSweep {{
        0% {{ transform: translateX(-80px); opacity: 0; }}
        14% {{ opacity: 1; }}
        44% {{ transform: translateX(370px); opacity: 0; }}
        100% {{ transform: translateX(370px); opacity: 0; }}
      }}
      .cr-sheen {{ animation: crSweep 8.5s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .cr-sheen {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Quiet vertical center spine -->
  <line x1="536" y1="12" x2="536" y2="254" stroke="{t["rule"]}" stroke-width="0.9" stroke-dasharray="2 4"/>

{chr(10).join(rule_lines)}

  <g clip-path="url(#cr-bar-{s})">
{chr(10).join(segs)}
    <rect x="{bx:.1f}" y="{by:.1f}" width="68" height="{bh:.1f}" fill="url(#cr-sheen-{s})" class="cr-sheen"/>
  </g>
{chr(10).join(leg_dots)}

  {chr(10).join("  " + e for e in els)}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 3: Flagship Warm Paper Editorial Plate (920 x 354)
# — The SINGLE filled tactile sheet on the page so it commands focal weight!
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

    # Subtle paper contour decoration in lower-left corner (whisper opacity)
    bg_waves = []
    for i in range(4):
        pts = [(x, 268 + i * 22 + math.sin(x * 0.014 + i * 0.7) * 8) for x in range(0, 480, 40)]
        bg_waves.append(f'    <path d="{smooth_path(pts, False)}" fill="none" stroke="{t["contour"]}" stroke-width="0.8" opacity="{0.065 - i * 0.012:.3f}"/>')

    els = [
        # Top folio strip inside the warm tactile sheet
        at.rich_text(
            [
                ("Featured Open Source", "serif-it", 13.5, 0.0, t["terracotta"]),
                ("  ·  代表作品", "sans-400", 11.0, 0.0, t["ink_muted"]),
            ],
            x=38, y=34, default_fill=t["terracotta"],
        ),
        at.rich_text(
            [
                (tag, "mono-600", 10.2, 0.02, t["terracotta"]),
                (f"   /   {lic}   /   {rels} releases", "mono-400", 9.8, 0.02, t["ink_muted"]),
            ],
            x=882, y=34, default_fill=t["ink_muted"], anchor="end",
        ),
        # Main title
        at.text("antigravity-codex-monitor", 38, 96, "sans-600", 29.0, t["ink"], tracking=-0.028),
        # Editorial italic hook
        at.text("Stop guessing what background CLIs are doing.", 38, 126, "serif-it", 15.6, t["ink_body"]),
        # Calm Chinese summary (2 clean lines, generous breathing room)
        at.text("在 Google Antigravity 右侧栏实时调度、盯盘并插队纠偏", 38, 160, "sans-400", 12.6, t["ink_body"]),
        at.text("Codex CLI 与 DeepSeek Harness，原生 MCP App，零 CDP 注入。", 38, 182, "sans-400", 12.6, t["ink_body"]),
        # Quiet technical spec line (plain text, zero boxes)
        at.text("Dual Executor  ·  Mid-Turn Steer  ·  Zero Extra Quota  ·  No ASAR Patch", 38, 214, "mono-400", 9.1, t["ink_muted"], tracking=0.01),
    ]

    # Oversized bare editorial stat numerals (NO mini rounded boxes!)
    stats = [
        (stars, "stars", 38, t["ink"]),
        (forks, "forks", 142, t["ink"]),
        (rels, "releases", 232, t["ink"]),
        ("0.8s", "live sync", 342, t["emerald"]),
    ]
    for val, lbl, sx, vcol in stats:
        els.append(at.text(val, sx, 287, "sans-600", 30.0, vcol, tracking=-0.03))
        els.append(at.text(lbl, sx, 306, "mono-400", 9.3, t["ink_muted"], tracking=0.04))
    for div_x in (118, 208, 316):
        els.append(at.text("/", div_x, 283, "serif-it", 22.0, t["ink_faint"] if dark else t["rule_strong"]))

    # Back overlapping pane (DeepSeek Harness cool dark slate vignette — positioned cleanly above front pane)
    bx, by, bw, bh = 556.0, 58.0, 326.0, 178.0
    back_txt = [
        at.text("DSH · DeepSeek Harness", bx + 16, by + 20, "mono-500", 8.6, t["fx_back_ink"]),
        at.text("event-driven", bx + bw - 16, by + 20, "mono-400", 7.6, t["fx_back_accent"], anchor="end"),
        at.text("provider/model · subagents on", bx + 16, by + 44, "mono-400", 7.6, t["fx_back_muted"]),
    ]

    # Front overlapping pane (Codex warm monitor side-pane)
    fx, fy, fw, fh = 488.0, 126.0, 368.0, 204.0
    steer_prompt = "Steer mid-turn instruction"
    steer_cur_x = fx + 26.0 + at.measure(steer_prompt, "mono-400", 8.2) + 4.0
    front_txt = [
        at.text("monitor.app", fx + 48, fy + 21.5, "mono-500", 9.0, t["ink_body"]),
        at.text(tag, fx + 122, fy + 21.5, "mono-400", 8.0, t["ink_faint"]),
        at.text("Codex", fx + fw - 72, fy + 21.0, "mono-600", 8.0, t["terracotta"], anchor="middle"),
        at.text("DSH", fx + fw - 28, fy + 21.0, "mono-500", 8.0, t["slate_teal"], anchor="middle"),
        at.text("dispatch-042", fx + 26, fy + 74, "mono-600", 9.0, t["ink"]),
        at.text("write  ·  high", fx + 110, fy + 74, "mono-400", 7.9, t["ink_muted"]),
        at.text("RUNNING", fx + fw - 20, fy + 73.5, "mono-600", 7.6, t["emerald"], anchor="end", tracking=0.06),
        at.text("$  pytest tests/test_dispatch.py -q", fx + 26, fy + 101, "mono-400", 8.2, t["ink_body"]),
        at.text("PASS", fx + fw - 36, fy + 100.5, "mono-600", 7.2, t["emerald"], anchor="middle"),
        at.text("~  plugin/mcp_server.py", fx + 26, fy + 120, "mono-400", 8.2, t["ink_body"]),
        at.text("+48", fx + fw - 66, fy + 119.5, "mono-500", 7.2, t["emerald"], anchor="middle"),
        at.text("-12", fx + fw - 33, fy + 119.5, "mono-500", 7.2, t["terracotta"], anchor="middle"),
        at.text("~  ui-src/monitor_pane.ts", fx + 26, fy + 139, "mono-400", 8.2, t["ink_body"], cls="fg-pulse"),
        at.text("+21", fx + fw - 66, fy + 138.5, "mono-500", 7.2, t["emerald"], anchor="middle", cls="fg-pulse"),
        at.text("-4", fx + fw - 33, fy + 138.5, "mono-500", 7.2, t["terracotta"], anchor="middle", cls="fg-pulse"),
        at.text(steer_prompt, fx + 26, fy + 180, "mono-400", 8.2, t["ink_muted"]),
        at.text("OPEN ↗", fx + fw - 38, fy + 179.5, "mono-600", 7.3, "#FFFFFF", anchor="middle"),
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="354" viewBox="0 0 920 354" role="img" aria-label="Featured open-source project: antigravity-codex-monitor ({esc(tag)}, {stars} stars, {forks} forks, {rels} releases)">
  <title>antigravity-codex-monitor</title>
  <defs>
    <clipPath id="fg-sheet-{s}">
      <rect x="4" y="2" width="912" height="350" rx="14"/>
    </clipPath>
    <clipPath id="fg-bar-c-{s}">
      <rect x="{fx + 16:.1f}" y="{fy + 45:.1f}" width="{fw - 32:.1f}" height="5" rx="2.5"/>
    </clipPath>
    <linearGradient id="fg-prog-c-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["terracotta"]}"/>
      <stop offset="100%" stop-color="{t["amber"]}"/>
    </linearGradient>
    <linearGradient id="fg-gloss-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.62"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes fgBar {{ 0% {{ transform: translateX(-90px); }} 100% {{ transform: translateX(350px); }} }}
      @keyframes fgBlink {{ 0%, 49% {{ opacity: 0.92; }} 50%, 100% {{ opacity: 0; }} }}
      @keyframes fgDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.28; }} }}
      @keyframes fgEq {{ 0%, 100% {{ transform: scaleY(0.32); }} 50% {{ transform: scaleY(1); }} }}
      @keyframes fgRow {{ 0%, 100% {{ opacity: 0.62; }} 50% {{ opacity: 1; }} }}
      .fg-sweep {{ animation: fgBar 3.1s ease-in-out infinite; }}
      .fg-cur {{ animation: fgBlink 1.1s steps(1) infinite; }}
      .fg-dot {{ animation: fgDot 1.9s ease-in-out infinite; }}
      .fg-eq {{ transform-box: fill-box; transform-origin: bottom; animation: fgEq 1.35s ease-in-out infinite; }}
      .fg-pulse {{ animation: fgRow 3.2s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .fg-sweep, .fg-cur, .fg-dot, .fg-eq, .fg-pulse {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Single tactile paper exhibition sheet -->
  <g clip-path="url(#fg-sheet-{s})">
    <rect x="4" y="2" width="912" height="350" fill="{t["sheet"]}"/>
{chr(10).join(bg_waves)}

    <line x1="38" y1="48" x2="882" y2="48" stroke="{t["sheet_border"]}" stroke-width="0.9"/>
    <line x1="38" y1="242" x2="438" y2="242" stroke="{t["sheet_border"]}" stroke-width="0.9"/>

    <!-- Back overlapping pane: Cool Dark DSH executor -->
    <g>
      <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="10" fill="{t["fx_back_bg"]}" stroke="{t["fx_back_line"]}" stroke-width="1"/>
      <path d="M{bx:.1f},{by + 30:.1f} L{bx + bw:.1f},{by + 30:.1f}" stroke="{t["fx_back_line"]}" stroke-width="0.9"/>
      <rect x="{bx + 16:.1f}" y="{by + 53:.1f}" width="188" height="3.5" rx="1.75" fill="#233740"/>
      <rect x="{bx + 16:.1f}" y="{by + 53:.1f}" width="126" height="3.5" rx="1.75" fill="{t["fx_back_accent"]}"/>
      <g fill="{t["fx_back_accent"]}" opacity="0.86">
        <rect x="{bx + bw - 38:.1f}" y="{by + 41:.1f}" width="2.4" height="12" rx="1" class="fg-eq" style="animation-delay:0.0s"/>
        <rect x="{bx + bw - 33:.1f}" y="{by + 41:.1f}" width="2.4" height="12" rx="1" class="fg-eq" style="animation-delay:0.24s"/>
        <rect x="{bx + bw - 28:.1f}" y="{by + 41:.1f}" width="2.4" height="12" rx="1" class="fg-eq" style="animation-delay:0.48s"/>
        <rect x="{bx + bw - 23:.1f}" y="{by + 41:.1f}" width="2.4" height="12" rx="1" class="fg-eq" style="animation-delay:0.15s"/>
        <rect x="{bx + bw - 18:.1f}" y="{by + 41:.1f}" width="2.4" height="12" rx="1" class="fg-eq" style="animation-delay:0.38s"/>
      </g>
      {"".join(back_txt)}
    </g>

    <!-- Soft layered offset shadow under front Codex pane -->
    <rect x="{fx + 6:.1f}" y="{fy + 8:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="10" fill="{t["fx_front_shadow"]}" opacity="{"0.36" if dark else "0.08"}"/>
    <rect x="{fx + 2:.1f}" y="{fy + 3:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="10" fill="{t["fx_front_shadow"]}" opacity="{"0.24" if dark else "0.05"}"/>

    <!-- Front active pane: Warm Codex monitor side-pane -->
    <g>
      <rect x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="10" fill="{t["fx_front_bg"]}" stroke="{t["fx_front_line"]}" stroke-width="1"/>
      <path d="M{fx:.1f},{fy + 10:.1f} Q{fx:.1f},{fy:.1f} {fx + 10:.1f},{fy:.1f} L{fx + fw - 10:.1f},{fy:.1f} Q{fx + fw:.1f},{fy:.1f} {fx + fw:.1f},{fy + 10:.1f} L{fx + fw:.1f},{fy + 34:.1f} L{fx:.1f},{fy + 34:.1f} Z" fill="{t["fx_front_bar"]}"/>
      <line x1="{fx:.1f}" y1="{fy + 34:.1f}" x2="{fx + fw:.1f}" y2="{fy + 34:.1f}" stroke="{t["fx_front_line"]}" stroke-width="0.9"/>
      <circle cx="{fx + 15:.1f}" cy="{fy + 17:.1f}" r="3.1" fill="{t["terracotta"]}" opacity="0.82"/>
      <circle cx="{fx + 26:.1f}" cy="{fy + 17:.1f}" r="3.1" fill="{t["amber"]}" opacity="0.82"/>
      <circle cx="{fx + 37:.1f}" cy="{fy + 17:.1f}" r="3.1" fill="{t["emerald"]}" opacity="0.82"/>

      <!-- Executor underline highlight -->
      <rect x="{fx + fw - 96:.1f}" y="{fy + 8:.1f}" width="48" height="18" rx="4" fill="{t["terracotta_soft"]}"/>
      <rect x="{fx + fw - 44:.1f}" y="{fy + 8:.1f}" width="32" height="18" rx="4" fill="{t["slate_teal_soft"]}"/>

      <!-- Signature sweeping sticky progress bar -->
      <rect x="{fx + 16:.1f}" y="{fy + 45:.1f}" width="{fw - 32:.1f}" height="5" rx="2.5" fill="{t["sheet_alt"]}"/>
      <g clip-path="url(#fg-bar-c-{s})">
        <rect x="{fx + 16:.1f}" y="{fy + 45:.1f}" width="252" height="5" rx="2.5" fill="url(#fg-prog-c-{s})"/>
        <rect x="{fx + 16:.1f}" y="{fy + 45:.1f}" width="80" height="5" fill="url(#fg-gloss-{s})" class="fg-sweep"/>
      </g>

      <!-- Active dispatch stream -->
      <line x1="{fx + 16:.1f}" y1="{fy + 60:.1f}" x2="{fx + 16:.1f}" y2="{fy + 148:.1f}" stroke="{t["terracotta"]}" stroke-width="2.4" stroke-linecap="round"/>
      <circle cx="{fx + fw - 66:.1f}" cy="{fy + 70.8:.1f}" r="2.4" fill="{t["emerald"]}" class="fg-dot"/>
      <line x1="{fx + 26:.1f}" y1="{fy + 84:.1f}" x2="{fx + fw - 16:.1f}" y2="{fy + 84:.1f}" stroke="{t["fx_front_line"]}" stroke-width="0.8"/>

      <rect x="{fx + fw - 56:.1f}" y="{fy + 92:.1f}" width="40" height="12.5" rx="3" fill="{t["fx_add_bg"]}"/>
      <rect x="{fx + fw - 81:.1f}" y="{fy + 111:.1f}" width="30" height="12.5" rx="3" fill="{t["fx_add_bg"]}"/>
      <rect x="{fx + fw - 47:.1f}" y="{fy + 111:.1f}" width="28" height="12.5" rx="3" fill="{t["fx_del_bg"]}"/>
      <rect x="{fx + fw - 81:.1f}" y="{fy + 130:.1f}" width="30" height="12.5" rx="3" fill="{t["fx_add_bg"]}" class="fg-pulse"/>
      <rect x="{fx + fw - 47:.1f}" y="{fy + 130:.1f}" width="28" height="12.5" rx="3" fill="{t["fx_del_bg"]}" class="fg-pulse"/>

      <!-- Mid-turn steer composer -->
      <rect x="{fx + 16:.1f}" y="{fy + 162:.1f}" width="{fw - 32:.1f}" height="28" rx="6" fill="{t["fx_front_inset"]}" stroke="{t["fx_front_line"]}" stroke-width="0.9"/>
      <rect x="{steer_cur_x:.1f}" y="{fy + 170:.1f}" width="1.3" height="12" fill="{t["terracotta"]}" class="fg-cur"/>
      <rect x="{fx + fw - 62:.1f}" y="{fy + 166:.1f}" width="48" height="20" rx="4" fill="{t["terracotta"]}"/>

      {"".join(front_txt)}
    </g>

    {chr(10).join("    " + e for e in els)}
  </g>
  <rect x="4" y="2" width="912" height="350" rx="14" fill="none" stroke="{t["sheet_border"]}" stroke-width="1"/>
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 4: Newspaper Archive Ledger for Companion & Fork Works (920 x 182)
# ---------------------------------------------------------------------------

def render_works(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    at = GlyphAtlas(f"wk{s}_")
    spec_map = {sp["name"]: sp for sp in COMPANION_REPOS}

    els = [
        at.rich_text(
            [
                ("Archive & Patches", "serif-it", 14.0, 0.0, t["ink_muted"]),
                ("  ·  其他项目与复现", "sans-400", 11.4, 0.0, t["ink_faint"]),
            ],
            x=12, y=22, default_fill=t["ink_muted"],
        ),
        at.text("original & upstream forks clearly noted", 908, 22, "mono-400", 8.9, t["ink_faint"], anchor="end"),
    ]
    lines = []
    dots = []
    y0 = 38.0
    rh = 46.0
    for idx, item in enumerate(data["companions"]):
        sp = spec_map.get(item["name"], {})
        yt = y0 + idx * rh
        ym = yt + 28.0
        col = t[item["accent"]]
        lang_col = t["langs"].get(item["language"], t["langs"]["Other"])
        lines.append(f'  <line x1="12" y1="{yt:.1f}" x2="908" y2="{yt:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>')
        dots.append(f'  <rect x="12" y="{yt + 16:.1f}" width="2.6" height="14" rx="1.3" fill="{col}"/>')

        # Left column: repo name + honest minimal inline label
        kind_lbl = sp.get("kind", item["kind"])
        els.append(at.text(item["name"], 24, ym - 4.5, "sans-600", 13.6, t["ink"], tracking=-0.015))
        els.append(at.text(kind_lbl, 24, ym + 10.5, "mono-500", 8.2, col, tracking=0.05))

        # Middle column: generous uncrowded summary
        summary = sp.get("summary", "")
        els.append(at.text(summary, 272, ym + 1.5, "sans-400", 11.8, t["ink_body"]))

        # Right column: language dot + dynamic stars/tag/date + arrow
        dots.append(f'  <circle cx="742" cy="{ym - 2.0:.1f}" r="3.0" fill="{lang_col}"/>')
        els.append(at.text(item["language"], 751, ym + 1.5, "sans-400", 10.6, t["ink_muted"]))
        is_orig = kind_lbl.lower() == "original"
        meta_r = f"★ {item['stars']}  ↗" if item["stars"] > 0 else f"{item['tag'] if is_orig else item['pushed_at']}  ↗"
        els.append(at.text(meta_r, 908, ym + 1.5, "mono-400", 9.6, t["ink_muted"], anchor="end"))

    lines.append(f'  <line x1="12" y1="{y0 + len(data["companions"]) * rh:.1f}" x2="908" y2="{y0 + len(data["companions"]) * rh:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="182" viewBox="0 0 920 182" role="img" aria-label="Selected companion tool and weather synthesis research patches">
  <title>Archive &amp; Patches</title>
  <defs>
{at.defs_xml()}
  </defs>
{chr(10).join(lines)}
{chr(10).join(dots)}
  {chr(10).join("  " + e for e in els)}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 5: Open-Canvas Telemetry + Living Canopy Landscape + Colophon (920 x 392)
# ---------------------------------------------------------------------------

def render_pulse(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"pl{s}_")
    m = data["metrics"]
    weeks = data["calendar_weeks"][-53:]
    n_weeks = len(weeks)

    els: list[str] = []

    # Top monumental typographic stat bar (bare numerals + slender italic slashes!)
    streak_val = f"{m['current_streak']}d" if m["current_streak"] > 0 else f"{m['longest_streak']}d"
    streak_lbl = "streak" if m["current_streak"] > 0 else "best streak"
    stat_cols = [
        (fmt_int(m["contributions_total"]), "contributions", t["emerald"]),
        (fmt_int(m["commits"]) if m["commits"] is not None else "-", "commits", t["ink"]),
        (fmt_int(m["prs"]) if m["prs"] is not None else "-", "pull requests", t["ink"]),
        (fmt_int(m["stars"]), "stars", t["amber"]),
        (fmt_int(m["forks"]), "forks", t["ink"]),
        (fmt_int(m["public_repos"]), "public repos", t["ink"]),
        (streak_val, streak_lbl, t["terracotta"]),
    ]
    col_step = 896.0 / len(stat_cols)
    for i, (val, lbl, vcol) in enumerate(stat_cols):
        cx = 12.0 + i * col_step + col_step * 0.5
        els.append(at.text(val, cx, 42, "sans-600", 29.0, vcol, anchor="middle", tracking=-0.03))
        els.append(at.text(lbl, cx, 60, "mono-400", 8.7, t["ink_muted"], anchor="middle", tracking=0.04))
        if i > 0:
            sx = 12.0 + i * col_step
            els.append(at.text("/", sx, 39, "serif-it", 21.0, t["rule_strong"], anchor="middle"))

    # Section caption above contribution landscape
    els.append(
        at.rich_text(
            [
                ("Canopy Topography", "serif-it", 14.0, 0.0, t["ink_muted"]),
                ("  ·  近一年贡献地形图", "sans-400", 11.4, 0.0, t["ink_faint"]),
            ],
            x=12, y=104, default_fill=t["ink_muted"],
        )
    )
    els.append(at.text(f"synced {data['synced_date']} utc", 908, 104, "mono-400", 8.8, t["ink_faint"], anchor="end"))

    # Landscape geometry: spans x=40..908 (53 weeks!)
    grid_x = 40.0
    grid_y = 204.0
    cell = 12.2
    gap = 4.1
    pitch = cell + gap
    grid_w = max(1, n_weeks) * pitch - gap  # 53 * 16.3 - 4.1 = 859.8 -> right = 899.8
    grid_right = grid_x + grid_w

    sky_top = 124.0
    sky_base = 179.0
    sky_h = sky_base - sky_top

    weekly_sums = [sum(d["count"] for d in w) for w in weeks]
    max_week = max(max(weekly_sums, default=1), 1)

    ridge_pts: list[tuple[float, float]] = []
    echo_pts: list[tuple[float, float]] = []
    pines_svg: list[str] = []

    for wi, wsum in enumerate(weekly_sums):
        cx = grid_x + wi * pitch + cell * 0.5
        foothill = 2.4 + math.sin(wi * 0.31 + 0.6) * 1.4 + math.cos(wi * 0.64) * 0.7
        norm = math.sqrt(wsum / max_week) if wsum > 0 else 0.0
        elev = foothill + norm * (sky_h - 10.0)
        py = sky_base - elev
        ridge_pts.append((cx, py))
        echo_pts.append((cx, sky_base - (foothill * 1.45 + norm * (sky_h - 18.0) * 0.58)))
        if wsum > 0:
            ph = 7.5 + norm * 14.5
            pw = 5.6 + norm * 4.8
            pcol = t["terracotta"] if wsum >= max_week * 0.65 else t["emerald"]
            pines_svg.append("    " + mini_pine(cx, py + 0.5, ph, pw, pcol, 0.58 + norm * 0.36))

    ridge_line = smooth_path(ridge_pts)
    echo_line = smooth_path(echo_pts)
    ridge_area = f"{ridge_line} L{ridge_pts[-1][0]:.1f},{sky_base:.1f} L{ridge_pts[0][0]:.1f},{sky_base:.1f} Z" if ridge_pts else ""
    echo_area = f"{echo_line} L{echo_pts[-1][0]:.1f},{sky_base:.1f} L{echo_pts[0][0]:.1f},{sky_base:.1f} Z" if echo_pts else ""

    # Editorial peak annotation (no chunky badge — fine hand-drafted leader line + italic note!)
    peak_svg = ""
    if m["peak_count"] > 0 and ridge_pts:
        pwi = min(max(0, m["peak_week_idx"]), len(ridge_pts) - 1)
        pkx, pky = ridge_pts[pwi]
        p_note = f"peak {m['peak_count']}/d · {fmt_md(m['peak_date'])}"
        if pkx > grid_right - 130:
            tx = pkx - 20.0
            anchor = "end"
            lx_end = tx + 5.0
        else:
            tx = pkx + 20.0
            anchor = "start"
            lx_end = tx - 5.0
        els.append(at.text(p_note, tx, 132, "serif-it", 11.2, t["terracotta"], anchor=anchor))
        peak_svg = (
            f'  <line x1="{pkx:.1f}" y1="{pky:.1f}" x2="{pkx:.1f}" y2="{sky_base:.1f}" stroke="{t["terracotta"]}" stroke-width="0.9" stroke-dasharray="2 2.5" opacity="0.62"/>\n'
            f'  <line x1="{lx_end:.1f}" y1="129.0" x2="{pkx + (-4 if anchor == "end" else 4):.1f}" y2="{pky:.1f}" stroke="{t["terracotta"]}" stroke-width="0.8" opacity="0.58"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="5.5" fill="none" stroke="{t["terracotta"]}" stroke-width="1" class="pk-ring"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="2.6" fill="{t["terracotta"]}"/>'
        )

    # Month axis
    last_m = ""
    last_mx = -100.0
    for wi, w in enumerate(weeks):
        if not w:
            continue
        ym = w[0]["date"][:7]
        if ym != last_m:
            mx = grid_x + wi * pitch
            if mx - last_mx >= 34.0 and mx <= grid_right - 14.0:
                els.append(at.text(MONTH_ABBR[int(ym[5:7])], mx, 195.5, "mono-400", 8.5, t["ink_muted"]))
                last_mx = mx
            last_m = ym

    # Weekday axis
    for row_idx, wd in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        wy = grid_y + row_idx * pitch + cell * 0.76
        els.append(at.text(wd, 33, wy, "mono-400", 7.9, t["ink_faint"], anchor="end"))

    # 53 x 7 organic rounded-pebble / raindrop contribution mosaic (rx=4.5!)
    empty_els: list[str] = []
    active_els: list[str] = []
    active_pts: list[tuple[float, float]] = []
    sweep_dur = 12.0
    pebble_r = 4.6
    for wi, w in enumerate(weeks):
        cx0 = grid_x + wi * pitch
        for d in w:
            d_obj = dt.date.fromisoformat(d["date"])
            slot = (d_obj.weekday() + 1) % 7
            cy0 = grid_y + slot * pitch
            lvl = max(0, min(4, int(d["level"])))
            cnt = int(d["count"])
            if cnt == 0:
                empty_els.append(f'<rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell}" height="{cell}" rx="{pebble_r}"/>')
            else:
                delay = (wi / max(1, n_weeks)) * sweep_dur + slot * 0.05
                active_els.append(
                    f'    <rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell}" height="{cell}" rx="{pebble_r}" '
                    f'fill="{t["levels"][lvl]}" class="pb-act" style="animation-delay:{delay:.2f}s"/>'
                )
                active_pts.append((cx0 + cell * 0.5, cy0 + cell * 0.5))

    # Chronological glowing firefly along real active contribution nodes
    trail_svg = ""
    if len(active_pts) >= 2:
        pts = active_pts
        if len(pts) > 40:
            step = (len(pts) - 1) / 39.0
            pts = [pts[int(round(i * step))] for i in range(40)]
        trail_d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        orb_dur = max(8.0, min(14.5, len(pts) * 0.44))
        trail_svg = (
            f'  <path d="{trail_d}" fill="none" stroke="{t["terracotta"]}" stroke-width="0.9" '
            f'stroke-dasharray="1.8 4.2" opacity="{"0.30" if dark else "0.24"}"/>\n'
            f'  <g class="ffly">\n'
            f'    <circle r="8" fill="{t["terracotta"]}" opacity="0.22"/>\n'
            f'    <circle r="3.2" fill="{t["terracotta"]}"/>\n'
            f'    <circle r="1.3" fill="#FFFFFF" opacity="0.94"/>\n'
            f'    <animateMotion dur="{orb_dur:.1f}s" repeatCount="indefinite" path="{trail_d}"/>\n'
            f'    <animate attributeName="opacity" values="0;1;1;1;0" keyTimes="0;0.06;0.5;0.94;1" dur="{orb_dur:.1f}s" repeatCount="indefinite"/>\n'
            f'  </g>'
        )

    # Bottom caption & pebble legend
    foot_note = f"{m['active_days']} active days  ·  {m['own_repos']} own / {m['fork_repos']} forks  ·  followers {m['followers']}  ·  auto-synced daily"
    els.append(at.text(foot_note, 40, 332, "mono-400", 8.8, t["ink_muted"]))
    els.append(at.text("quiet", 783, 331.5, "mono-400", 8.2, t["ink_faint"], anchor="end"))
    leg_pebbles = []
    for i, lc in enumerate(t["levels"]):
        lx = 791 + i * 14.5
        st = f' stroke="{t["l0_stroke"]}" stroke-width="0.6"' if i == 0 else ""
        leg_pebbles.append(f'  <rect x="{lx:.1f}" y="323" width="10.2" height="10.2" rx="4" fill="{lc}"{st}/>')
    els.append(at.text("surge", 900, 331.5, "mono-400", 8.2, t["ink_faint"], anchor="end"))

    # Printed book colophon
    els.append(at.text("“Vision under weather. Agents under observation.”", 12, 378, "serif-it", 11.6, t["ink_muted"]))
    els.append(at.text(f"@{data['username']}  ·  欢迎交流多模态视觉、天气生成与 AI Agent 工具", 908, 378, "sans-400", 10.6, t["ink_faint"], anchor="end"))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="392" viewBox="0 0 920 392" role="img" aria-label="GitHub activity summary and 53-week canopy contribution topography: {fmt_int(m['contributions_total'])} contributions">
  <title>Telemetry &amp; Canopy Topography</title>
  <defs>
    <linearGradient id="pl-ridge-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="{"0.34" if dark else "0.24"}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="pl-echo-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["slate_teal"]}" stop-opacity="{"0.22" if dark else "0.14"}"/>
      <stop offset="100%" stop-color="{t["slate_teal"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="pl-sweep-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="0"/>
      <stop offset="76%" stop-color="{t["emerald"]}" stop-opacity="{"0.11" if dark else "0.075"}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="{"0.30" if dark else "0.20"}"/>
    </linearGradient>
    <clipPath id="pl-clip-{s}">
      <rect x="{grid_x:.1f}" y="114" width="{grid_w:.1f}" height="202"/>
    </clipPath>
{at.defs_xml()}
    <style>
      @keyframes plSweep {{
        0% {{ transform: translateX(-68px); opacity: 0; }}
        5% {{ opacity: 1; }}
        92% {{ opacity: 1; }}
        100% {{ transform: translateX({grid_w + 18:.1f}px); opacity: 0; }}
      }}
      @keyframes pbPulse {{
        0%, 100% {{ opacity: 0.88; }}
        8% {{ opacity: 1; }}
        22% {{ opacity: 0.85; }}
      }}
      @keyframes pkRing {{
        0%, 100% {{ transform: scale(1); opacity: 0.72; }}
        50% {{ transform: scale(1.95); opacity: 0; }}
      }}
      .pl-sweep {{ animation: plSweep {sweep_dur:.1f}s linear -2.6s infinite; }}
      .pb-act {{ animation: pbPulse {sweep_dur:.1f}s ease-in-out infinite; }}
      .pk-ring {{ transform-box: fill-box; transform-origin: center; animation: pkRing 2.9s ease-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .pl-sweep, .pb-act, .pk-ring {{ animation: none !important; }}
        .ffly {{ display: none; }}
      }}
    </style>
  </defs>

  <!-- Stat bar framing hairlines -->
  <line x1="12" y1="74" x2="908" y2="74" stroke="{t["rule"]}" stroke-width="0.9"/>

  <!-- Subtle elevation guidelines -->
  <line x1="{grid_x:.1f}" y1="142" x2="{grid_right:.1f}" y2="142" stroke="{t["rule"]}" stroke-width="0.7" stroke-dasharray="2 5"/>
  <line x1="{grid_x:.1f}" y1="{sky_base:.1f}" x2="{grid_right:.1f}" y2="{sky_base:.1f}" stroke="{t["rule_strong"]}" stroke-width="0.8"/>

  <!-- Echo & main 53-week mountain ridges + miniature conifers -->
  <path d="{echo_area}" fill="url(#pl-echo-{s})"/>
  <path d="{echo_line}" fill="none" stroke="{t["slate_teal"]}" stroke-width="0.9" opacity="0.42"/>
  <path d="{ridge_area}" fill="url(#pl-ridge-{s})"/>
  <g>
{chr(10).join(pines_svg)}
  </g>
  <path d="{ridge_line}" fill="none" stroke="{t["emerald"]}" stroke-width="1.6" stroke-linecap="round"/>
{peak_svg}

  <!-- 53 x 7 organic raindrop pebble mosaic -->
  <g fill="{t["levels"][0]}" stroke="{t["l0_stroke"]}" stroke-width="0.55">
    {"".join(empty_els)}
  </g>
  <g>
{chr(10).join(active_els)}
  </g>

  <!-- Synchronized atmospheric rain-curtain sweep -->
  <g clip-path="url(#pl-clip-{s})">
    <g class="pl-sweep">
      <rect x="{grid_x:.1f}" y="114" width="60" height="202" fill="url(#pl-sweep-{s})"/>
      <line x1="{grid_x + 60:.1f}" y1="114" x2="{grid_x + 60:.1f}" y2="315" stroke="{t["emerald"]}" stroke-width="0.95" opacity="0.44"/>
      <line x1="{grid_x + 42:.1f}" y1="126" x2="{grid_x + 38:.1f}" y2="139" stroke="{t["rain"]}" stroke-width="0.85" stroke-opacity="0.38" stroke-linecap="round"/>
      <line x1="{grid_x + 24:.1f}" y1="149" x2="{grid_x + 20:.1f}" y2="161" stroke="{t["rain"]}" stroke-width="0.85" stroke-opacity="0.30" stroke-linecap="round"/>
      <line x1="{grid_x + 49:.1f}" y1="158" x2="{grid_x + 45:.1f}" y2="170" stroke="{t["rain"]}" stroke-width="0.85" stroke-opacity="0.35" stroke-linecap="round"/>
    </g>
  </g>

{trail_svg}
{chr(10).join(leg_pebbles)}

  <!-- Colophon horizon rule with centered tiny pine flourish -->
  <line x1="12" y1="358" x2="440" y2="358" stroke="{t["rule"]}" stroke-width="0.8"/>
  <line x1="480" y1="358" x2="908" y2="358" stroke="{t["rule"]}" stroke-width="0.8"/>
  {mini_pine(452.0, 360.0, 6.0, 4.0, t["slate_teal"], 0.55)}
  {mini_pine(460.0, 360.0, 8.8, 5.4, t["emerald"], 0.80)}
  {mini_pine(468.0, 360.0, 6.0, 4.0, t["slate_teal"], 0.55)}

  {chr(10).join("  " + e for e in els)}
</svg>
"""


def write_all_assets(data: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    renderers = [
        ("cover", render_cover),
        ("craft", render_craft),
        ("flagship", render_flagship),
        ("works", render_works),
        ("pulse", render_pulse),
    ]
    written: list[Path] = []
    for base, fn in renderers:
        for mode in ("light", "dark"):
            out_path = ASSETS_DIR / f"{base}-{mode}.svg"
            out_path.write_text(fn(data, mode), encoding="utf-8", newline="\n")
            written.append(out_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Lyl101010 open-canvas editorial profile SVGs.")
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
        f"Rendered {len(written)} SVG spreads for @{data['username']} "
        f"(stars={m['stars']}, forks={m['forks']}, repos={m['public_repos']}, "
        f"contribs={m['contributions_total']}, flagship={fg['latest_tag']} / {fg['stars']}★, "
        f"synced={data['synced_date']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

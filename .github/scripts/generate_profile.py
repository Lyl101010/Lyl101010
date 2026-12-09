#!/usr/bin/env python3
"""Build visual-first, dual-theme (light/dark) SVG spreads for Lyl101010's GitHub profile.

Uses official GitHub REST & GraphQL APIs (stdlib only) and outlines SIL OFL 1.1
open-source typography via fontTools into deduplicated SVG glyph paths so every
platform renders crisp, identical typography despite GitHub's strict SVG CSP.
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
        "line1": "DeepSeek Harness 托盘重启插件",
        "line2": "更新前恢复菜单 · SHA-256 备份回退",
    },
    {
        "name": "HRIG",
        "kind": "Fork · Patch",
        "accent": "terracotta",
        "tag_fallback": "Rain Synth",
        "line1": "极端降雨图像合成复现与补丁",
        "line2": "修复实景推理种子、计时与掩码",
    },
]

# Calibrated open-canvas palettes sitting natively on GitHub Light (#FFFFFF)
# and GitHub Dark (#0D1117 / #22272E).
THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "suffix": "l",
        "ink": "#181E1B",
        "ink_body": "#36423C",
        "ink_muted": "#5E6B64",
        "ink_faint": "#8C9690",
        "rule": "#E0DAD0",
        "rule_strong": "#C7C0B1",
        "sheet": "#F5F1E8",
        "sheet_alt": "#ECE6D9",
        "sheet_border": "#DCD5C6",
        "art_bg": "#F3EFE6",
        "art_bg_2": "#EAE6DC",
        "art_border": "#DDD6C7",
        "tag_bg": "#FCFBF7",
        "emerald": "#23664C",
        "emerald_mid": "#3D8E6F",
        "emerald_soft": "#DCECE4",
        "terracotta": "#C45B37",
        "terracotta_soft": "#F6E2DA",
        "slate_teal": "#2D6477",
        "slate_teal_soft": "#DCEAF0",
        "amber": "#A7761F",
        # Panoramic forest & lake colors
        "sky_0": "#CBE0D7",
        "sky_1": "#E6EBE4",
        "sky_2": "#F6E9D2",
        "sun_core": "#FFF4DA",
        "sun_halo": "#E7B46E",
        "mtn_0": "#BCCDC4",
        "mtn_1": "#97B0A3",
        "mtn_2": "#6B8B7B",
        "mtn_3": "#406554",
        "tree_far": "#779788",
        "tree_mid": "#416856",
        "tree_near": "#1F3F32",
        "lake_0": "#B8CDC6",
        "lake_1": "#CFDCD6",
        "lake_2": "#E5ECE8",
        "mist": "#FAF7F0",
        "rain": "#2C6376",
        "scan": "#23664C",
        "scan_wash": "#FFF8E8",
        "contour": "#687D72",
        # Flagship dual-pane vignette
        "fx_front_bg": "#FCFBF8",
        "fx_front_bar": "#F1ECE2",
        "fx_front_line": "#DFD8C9",
        "fx_front_inset": "#F3EFE6",
        "fx_shadow": "#181E1B",
        "fx_back_bg": "#152127",
        "fx_back_line": "#2B414B",
        "fx_back_ink": "#DCEAF0",
        "fx_back_muted": "#83A3B0",
        "fx_back_accent": "#66BDD4",
        "fx_add_bg": "#DCECE4",
        "fx_del_bg": "#F6E2DA",
        # Works mini-vignette dark scene
        "road_sky": "#26363D",
        "road_bot": "#141F24",
        "road_beam": "#F5D79B",
        "tray_bg": "#FFFFFF",
        "tray_hi": "#E6F0EC",
        # Contribution raindrop pebble palette (L0..L4)
        "levels": ["#ECE7DC", "#BBDCCB", "#6FB496", "#2A7A5C", "#C45B37"],
        "l0_stroke": "#DFD8C9",
        "langs": {
            "Python": "#23664C",
            "TypeScript": "#2D6477",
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
        "ink_body": "#B8C4BC",
        "ink_muted": "#829288",
        "ink_faint": "#55665C",
        "rule": "#232F2A",
        "rule_strong": "#36473F",
        "sheet": "#141D19",
        "sheet_alt": "#1A2621",
        "sheet_border": "#273730",
        "art_bg": "#111A16",
        "art_bg_2": "#16231D",
        "art_border": "#25362F",
        "tag_bg": "#101815",
        "emerald": "#52CC9B",
        "emerald_mid": "#31956E",
        "emerald_soft": "#143428",
        "terracotta": "#EB8661",
        "terracotta_soft": "#341F18",
        "slate_teal": "#6AC0D8",
        "slate_teal_soft": "#152F38",
        "amber": "#E8BC66",
        # Panoramic forest & lake colors
        "sky_0": "#060F0D",
        "sky_1": "#0D1E1A",
        "sky_2": "#19332C",
        "sun_core": "#E7F6EF",
        "sun_halo": "#52CC9B",
        "mtn_0": "#1B342C",
        "mtn_1": "#142822",
        "mtn_2": "#0E1E19",
        "mtn_3": "#091511",
        "tree_far": "#214237",
        "tree_mid": "#152E25",
        "tree_near": "#091712",
        "lake_0": "#0B1B18",
        "lake_1": "#112824",
        "lake_2": "#183630",
        "mist": "#88B9A6",
        "rain": "#7ECDE2",
        "scan": "#52CC9B",
        "scan_wash": "#52CC9B",
        "contour": "#5D7F70",
        # Flagship dual-pane vignette
        "fx_front_bg": "#101815",
        "fx_front_bar": "#17231E",
        "fx_front_line": "#2B3D35",
        "fx_front_inset": "#1A2722",
        "fx_shadow": "#000000",
        "fx_back_bg": "#14232B",
        "fx_back_line": "#2C4856",
        "fx_back_ink": "#DCEBF0",
        "fx_back_muted": "#82A6B4",
        "fx_back_accent": "#6AC0D8",
        "fx_add_bg": "#153629",
        "fx_del_bg": "#362019",
        # Works mini-vignette dark scene
        "road_sky": "#0E1A1F",
        "road_bot": "#070E11",
        "road_beam": "#E8BC66",
        "tray_bg": "#16211D",
        "tray_hi": "#1D362D",
        # Contribution raindrop pebble palette (L0..L4)
        "levels": ["#19231F", "#1A4B38", "#297A5C", "#45B58A", "#EB8661"],
        "l0_stroke": "#22312A",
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
    "cjk-400": "NotoSansSC-Regular.ttf",
    "cjk-500": "NotoSansSC-Medium.ttf",
}

_FONT_CACHE: dict[str, LoadedFont] = {}


def get_font(key: str) -> LoadedFont:
    f = _FONT_CACHE.get(key)
    if f is None:
        f = LoadedFont(key, FONTS_DIR / FONT_FILES[key])
        _FONT_CACHE[key] = f
    return f


def _cjk_pair_for(font_key: str) -> str:
    if font_key in ("sans-500", "sans-600", "sans-700", "mono-500", "mono-600"):
        return "cjk-500"
    return "cjk-400"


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
                use_key = _cjk_pair_for(base_key) if _is_cjk_char(ch) else base_key
                font = get_font(use_key)
                gname = font.cmap.get(cp)
                if gname is None:
                    alt_key = _cjk_pair_for(base_key) if use_key == base_key else "sans-400"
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

                eff_size = size_px * (0.94 if use_key.startswith("cjk-") else 1.0)
                scale = eff_size / font.upem
                y_off = size_px * (-0.015 if use_key.startswith("cjk-") else 0.0)

                if prev_font is font and prev_gname is not None:
                    cursor += font.kern(prev_gname, gname) * scale

                gid = self._register(font, gname)
                if gid is not None:
                    placed.append((gid, use_key, cursor, scale, ch, y_off, span_fill))

                adv = font.advance(gname) * scale
                cursor += adv + (size_px * track_em if not use_key.startswith("cjk-") else size_px * max(0.0, track_em * 0.35))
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
        if spec["kind"].lower() == "original":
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
# Botanical & Illustration Geometry Helpers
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


def ink_conifer(cx: float, base_y: float, h: float, w: float, color: str, opacity: float = 1.0) -> str:
    top = base_y - h
    b1, b2, b3, b4 = top + h * 0.28, top + h * 0.50, top + h * 0.72, base_y - h * 0.08
    w1, w2, w3, w4 = w * 0.20, w * 0.32, w * 0.43, w * 0.54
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
    top = base_y - h
    b1 = top + h * 0.52
    b2 = base_y + 0.8
    w1, w2 = w * 0.34, w * 0.52
    d = (
        f"M{cx:.1f},{top:.1f} "
        f"L{cx + w1:.1f},{b1:.1f} L{cx + w1 * 0.45:.1f},{b1 - h * 0.05:.1f} "
        f"L{cx + w2:.1f},{b2:.1f} L{cx - w2:.1f},{b2:.1f} "
        f"L{cx - w1 * 0.45:.1f},{b1 - h * 0.05:.1f} L{cx - w1:.1f},{b1:.1f} Z"
    )
    return f'<path d="{d}" fill="{color}" opacity="{opacity:.2f}"/>'


# ---------------------------------------------------------------------------
# Spread 1: Panoramic Forest-Lake-Rain Hero (840 x 476, 1:1 with GitHub)
# ---------------------------------------------------------------------------

def render_cover(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"cv{s}_")
    username = data["username"]
    since = data["since_year"]

    # Large, bold, clean open-canvas editorial masthead above the full-width panorama
    header_els = [
        at.rich_text(
            [
                (username, "sans-600", 54.0, -0.034, t["ink"]),
                (".", "serif-disp", 56.0, 0.0, t["terracotta"]),
            ],
            x=4, y=68, default_fill=t["ink"],
        ),
        at.rich_text(
            [
                ("Vision ", "sans-400", 25.5, -0.015, t["ink"]),
                ("under weather,", "serif-disp", 27.5, -0.005, t["emerald"]),
                ("  agents ", "sans-400", 25.5, -0.015, t["ink"]),
                ("under watch.", "serif-disp", 27.5, -0.005, t["ink_body"]),
            ],
            x=6, y=114, default_fill=t["ink"],
        ),
        at.text("森林多模态 · 天气图像生成 · AI Agent 工具", 836, 56, "sans-500", 15.0, t["ink_body"], anchor="end"),
        at.text(f"github.com/{username} · est. {since}", 836, 80, "mono-400", 12.0, t["ink_muted"], anchor="end"),
    ]

    # Full-width panoramic painting viewport: x=4..836 (w=832), y=144..468 (h=324)
    px, py, pw, ph = 4.0, 144.0, 832.0, 324.0
    lake_y = py + 236.0  # y = 380

    # 4 atmospheric mountain ranges framing a calm central lake
    mtn0 = f"M{px - 10},{py + 168} Q{px + 125},{py + 106} {px + 258},{py + 144} T{px + 545},{py + 126} T{px + pw + 10},{py + 148} L{px + pw + 10},{lake_y + 10} L{px - 10},{lake_y + 10} Z"
    mtn1 = f"M{px - 10},{py + 196} Q{px + 168},{py + 142} {px + 336},{py + 186} Q{px + 448},{py + 212} {px + 540},{py + 178} T{px + pw + 10},{py + 170} L{px + pw + 10},{lake_y + 10} L{px - 10},{lake_y + 10} Z"
    # Left & right forested headlands + foreground dark riverbanks grounding the near pines
    shore_l = f"M{px - 10},{py + 212} Q{px + 150},{py + 206} {px + 286},{lake_y + 2} L{px - 10},{lake_y + 2} Z"
    shore_r = f"M{px + 556},{lake_y + 2} Q{px + 694},{py + 202} {px + pw + 10},{py + 208} L{px + pw + 10},{lake_y + 2} Z"
    bank_l = f"M{px - 10},{py + 252} Q{px + 96},{py + 254} {px + 194},{py + 272} Q{px + 110},{py + 278} {px - 10},{py + 276} Z"
    bank_r = f"M{px + pw + 10},{py + 250} Q{px + 736},{py + 254} {px + 654},{py + 272} Q{px + 742},{py + 278} {px + pw + 10},{py + 276} Z"

    # Left & right shan-shui pine groves (leaving luminous sun-lake reflection open in center!)
    far_trees = [
        (26, 206, 46, 18), (54, 198, 56, 21), (86, 195, 48, 19), (120, 202, 54, 21),
        (158, 208, 46, 18), (196, 214, 40, 16), (234, 222, 34, 14),
        (596, 218, 38, 15), (632, 208, 48, 18), (668, 200, 56, 21), (704, 194, 60, 22),
        (742, 198, 52, 20), (776, 192, 58, 22), (808, 200, 48, 19),
    ]
    mid_trees = [
        (16, 232, 82, 31), (52, 226, 98, 36), (92, 230, 76, 29), (134, 228, 88, 33),
        (178, 234, 68, 26), (222, 238, 54, 21),
        (618, 238, 56, 22), (656, 234, 72, 28), (696, 226, 94, 35), (738, 230, 84, 32),
        (778, 224, 102, 38), (814, 232, 78, 30),
    ]
    near_trees = [
        (8, 264, 118, 46), (48, 268, 92, 37), (98, 262, 128, 50), (150, 268, 84, 34),
        (706, 266, 96, 38), (756, 262, 132, 50), (806, 266, 112, 44),
    ]
    tree_svg = []
    for tx, ty, th, tw in far_trees:
        tree_svg.append("      " + ink_conifer(px + tx, py + ty, th, tw, t["tree_far"], 0.72))
    for tx, ty, th, tw in mid_trees:
        tree_svg.append("      " + ink_conifer(px + tx, py + ty, th, tw, t["tree_mid"], 0.90))
    for tx, ty, th, tw in near_trees:
        tree_svg.append("      " + ink_conifer(px + tx, py + ty, th, tw, t["tree_near"], 0.98))

    # Shimmering sun / moon water reflection column centered at cx = 428
    sun_x, sun_y = px + 424.0, py + 94.0
    reflections = []
    for idx, (rw, dy, op) in enumerate([
        (64, 10, 0.52), (48, 20, 0.42), (76, 31, 0.34), (40, 42, 0.28),
        (60, 54, 0.22), (32, 66, 0.18), (44, 77, 0.13),
    ]):
        reflections.append(
            f'      <rect x="{sun_x - rw / 2:.1f}" y="{lake_y + dy:.1f}" width="{rw}" height="2.4" rx="1.2" '
            f'fill="{t["sun_core"]}" opacity="{op:.2f}" class="shimmer" style="animation-delay:{idx * 0.42:.2f}s"/>'
        )

    # Expanding concentric raindrop ripples on the calm lake!
    ripple_specs = [
        (px + 332, lake_y + 34, 0.0),
        (px + 482, lake_y + 52, 1.45),
        (px + 394, lake_y + 68, 2.85),
        (px + 558, lake_y + 28, 3.90),
    ]
    ripples_svg = []
    for rx, ry, rd in ripple_specs:
        ripples_svg.append(
            f'      <ellipse cx="{rx:.1f}" cy="{ry:.1f}" rx="18" ry="4.5" fill="none" stroke="{t["sun_core"] if dark else t["rain"]}" '
            f'stroke-width="1" class="ripple" style="animation-delay:{-rd:.2f}s"/>'
        )

    # Right headland delicate multimodal elevation contour arcs (poetic sensing fusion!)
    sensing_contours = []
    for i in range(4):
        cr = 58 + i * 26
        sensing_contours.append(
            f'      <path d="M{px + 688 - cr},{py + 216} A{cr},{cr * 0.56:.1f} 0 0 1 {px + 688 + cr},{py + 216}" '
            f'fill="none" stroke="{t["scan"]}" stroke-width="0.85" stroke-dasharray="3 4" opacity="{0.28 - i * 0.05:.2f}"/>'
        )

    # Optical sensor tags appearing softly as scan beam glides
    pin_txt = []
    pin_geo = []
    for lx, ly, label, delay, pcol, pw_b in [
        (px + 178, py + 152, "RGB", 1.8, t["emerald"], 42),
        (px + 522, py + 148, "RAIN", 6.1, t["slate_teal"], 46),
        (px + 678, py + 132, "LIDAR", 8.0, t["terracotta"], 52),
    ]:
        pin_geo.append(
            f'      <g class="pin-p" style="animation-delay:{delay:.1f}s">\n'
            f'        <circle cx="{lx:.1f}" cy="{ly:.1f}" r="9" fill="none" stroke="{pcol}" stroke-width="1" opacity="0.6"/>\n'
            f'        <circle cx="{lx:.1f}" cy="{ly:.1f}" r="2.8" fill="{pcol}"/>\n'
            f'        <line x1="{lx + 6:.1f}" y1="{ly - 6:.1f}" x2="{lx + 15:.1f}" y2="{ly - 15:.1f}" stroke="{pcol}" stroke-width="1" opacity="0.8"/>\n'
            f'        <rect x="{lx + 15:.1f}" y="{ly - 27:.1f}" width="{pw_b}" height="17" rx="4" fill="{t["tag_bg"]}" opacity="0.88" stroke="{pcol}" stroke-width="0.7" stroke-opacity="0.5"/>\n'
            f'        {at.text(label, lx + 15 + pw_b * 0.5, ly - 15.2, "mono-600", 10.2, t["ink"], anchor="middle")}\n'
            f'      </g>'
        )

    # Full-width silky translucent slanted rainfall
    rain_svg = []
    for i in range(26):
        rx = 26 + i * 32.5 + (i % 3) * 7
        ry = -26 - (i % 4) * 14
        ln = 18 + (i % 3) * 6
        cls = ("rn-a", "rn-b", "rn-c")[i % 3]
        delay = (i * 0.37) % 2.9
        sop = 0.22 + (i % 3) * 0.06 + (0.06 if dark else 0.03)
        rain_svg.append(
            f'      <line x1="{px + rx:.1f}" y1="{py + ry:.1f}" x2="{px + rx - ln * 0.28:.1f}" y2="{py + ry + ln:.1f}" '
            f'stroke="{t["rain"]}" stroke-width="0.95" stroke-linecap="round" '
            f'stroke-opacity="{sop:.2f}" class="{cls}" style="animation-delay:{-delay:.2f}s"/>'
        )

    # Slowly rising terracotta atmospheric spores
    spores_svg = "\n".join(
        f'      <circle cx="{px + sx:.1f}" cy="{py + sy:.1f}" r="{sr}" fill="{t["terracotta"]}" class="spore" style="animation-delay:{-sd:.1f}s"/>'
        for sx, sy, sr, sd in [(112, 224, 2.2, 0.3), (254, 218, 1.8, 2.4), (638, 222, 2.1, 4.1), (748, 214, 1.9, 1.5)]
    )

    stars_svg = ""
    if dark:
        spts = [
            (74, 46, 1.1, 0.55), (148, 28, 1.3, 0.65), (236, 54, 0.9, 0.42),
            (318, 36, 1.1, 0.52), (534, 32, 1.2, 0.58), (628, 52, 0.9, 0.40),
            (714, 26, 1.2, 0.60), (784, 48, 1.0, 0.48), (192, 82, 0.85, 0.32),
            (584, 78, 0.9, 0.36),
        ]
        stars_svg = "\n".join(
            f'      <circle cx="{px + sx:.1f}" cy="{py + sy:.1f}" r="{sr}" fill="#E6F4EC" opacity="{sop}"/>'
            for sx, sy, sr, sop in spts
        )

    # Bottom-left floating translucent status pill inside the panorama (crisp 12px mono!)
    pill_x, pill_y, pill_w, pill_h = px + 18.0, py + ph - 42.0, 328.0, 28.0
    pill_caps = [
        at.text("01  forest.multimodal  ·  rgb / depth", pill_x + 26, pill_y + 18.0, "mono-500", 11.4, t["ink"], cls="cap-1"),
        at.text("02  weather.synthesis  ·  rain / mist", pill_x + 26, pill_y + 18.0, "mono-500", 11.4, t["ink"], cls="cap-2"),
        at.text("03  agent.monitor  ·  codex / dsh", pill_x + 26, pill_y + 18.0, "mono-500", 11.4, t["ink"], cls="cap-3"),
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="476" viewBox="0 0 840 476" role="img" aria-label="{esc(username)} — Vision under weather, agents under watch">
  <title>{esc(username)} — Canopy &amp; Signal</title>
  <defs>
    <linearGradient id="cv-sky-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["sky_0"]}"/>
      <stop offset="56%" stop-color="{t["sky_1"]}"/>
      <stop offset="100%" stop-color="{t["sky_2"]}"/>
    </linearGradient>
    <radialGradient id="cv-sun-{s}" cx="51%" cy="30%" r="42%">
      <stop offset="0%" stop-color="{t["sun_core"]}" stop-opacity="{"0.46" if dark else "0.95"}"/>
      <stop offset="32%" stop-color="{t["sun_halo"]}" stop-opacity="{"0.18" if dark else "0.34"}"/>
      <stop offset="100%" stop-color="{t["sun_halo"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="cv-lake-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["lake_0"]}"/>
      <stop offset="52%" stop-color="{t["lake_1"]}"/>
      <stop offset="100%" stop-color="{t["lake_2"]}"/>
    </linearGradient>
    <linearGradient id="cv-mist-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["mist"]}" stop-opacity="0"/>
      <stop offset="28%" stop-color="{t["mist"]}" stop-opacity="{"0.16" if dark else "0.52"}"/>
      <stop offset="72%" stop-color="{t["mist"]}" stop-opacity="{"0.14" if dark else "0.48"}"/>
      <stop offset="100%" stop-color="{t["mist"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="cv-scan-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["scan_wash"]}" stop-opacity="0"/>
      <stop offset="74%" stop-color="{t["scan_wash"]}" stop-opacity="{"0.11" if dark else "0.24"}"/>
      <stop offset="100%" stop-color="{t["scan"]}" stop-opacity="{"0.28" if dark else "0.10"}"/>
    </linearGradient>
    <clipPath id="cv-pan-{s}">
      <rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="20"/>
    </clipPath>
{at.defs_xml()}
    <style>
      @keyframes rnFall {{
        0% {{ transform: translate(0px, 0px); opacity: 0; }}
        10% {{ opacity: 1; }}
        86% {{ opacity: 1; }}
        100% {{ transform: translate(-92px, 336px); opacity: 0; }}
      }}
      @keyframes mistA {{ 0%, 100% {{ transform: translateX(-36px); }} 50% {{ transform: translateX(36px); }} }}
      @keyframes mistB {{ 0%, 100% {{ transform: translateX(30px); }} 50% {{ transform: translateX(-30px); }} }}
      @keyframes rippleOut {{
        0% {{ transform: scale(0.18); opacity: 0; }}
        15% {{ opacity: 0.65; }}
        100% {{ transform: scale(1.65); opacity: 0; }}
      }}
      @keyframes shimmer {{
        0%, 100% {{ opacity: 0.25; transform: scaleX(0.92); }}
        50% {{ opacity: 0.68; transform: scaleX(1.06); }}
      }}
      @keyframes scanPan {{
        0% {{ transform: translateX(-96px); opacity: 0; }}
        6% {{ opacity: 1; }}
        90% {{ opacity: 1; }}
        100% {{ transform: translateX({pw + 24:.1f}px); opacity: 0; }}
      }}
      @keyframes pinPop {{
        0%, 100% {{ opacity: 0.18; }}
        10% {{ opacity: 0.98; }}
        28% {{ opacity: 0.26; }}
      }}
      @keyframes sporeUp {{
        0% {{ transform: translate(0px, 14px); opacity: 0; }}
        25% {{ opacity: 0.80; }}
        75% {{ opacity: 0.60; }}
        100% {{ transform: translate(10px, -44px); opacity: 0; }}
      }}
      @keyframes capA {{ 0%, 29% {{ opacity: 1; }} 33%, 96% {{ opacity: 0; }} 100% {{ opacity: 1; }} }}
      @keyframes capB {{ 0%, 31% {{ opacity: 0; }} 35%, 62% {{ opacity: 1; }} 66%, 100% {{ opacity: 0; }} }}
      @keyframes capC {{ 0%, 64% {{ opacity: 0; }} 68%, 94% {{ opacity: 1; }} 98%, 100% {{ opacity: 0; }} }}
      .rn-a {{ animation: rnFall 1.85s linear infinite; }}
      .rn-b {{ animation: rnFall 2.35s linear infinite; }}
      .rn-c {{ animation: rnFall 2.95s linear infinite; }}
      .mist-a {{ animation: mistA 17s ease-in-out infinite; }}
      .mist-b {{ animation: mistB 22s ease-in-out infinite; }}
      .ripple {{ transform-box: fill-box; transform-origin: center; animation: rippleOut 4.4s ease-out infinite; }}
      .shimmer {{ transform-box: fill-box; transform-origin: center; animation: shimmer 4.2s ease-in-out infinite; }}
      .scan-pan {{ animation: scanPan 11.5s linear -3.4s infinite; }}
      .pin-p {{ animation: pinPop 11.5s ease-in-out infinite; }}
      .spore {{ animation: sporeUp 6.4s ease-in-out infinite; }}
      .cap-1 {{ animation: capA 10.5s ease-in-out infinite; }}
      .cap-2 {{ animation: capB 10.5s ease-in-out infinite; }}
      .cap-3 {{ animation: capC 10.5s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .rn-a, .rn-b, .rn-c, .mist-a, .mist-b, .ripple, .shimmer, .scan-pan, .pin-p, .spore, .cap-2, .cap-3 {{ animation: none !important; }}
        .cap-1 {{ animation: none !important; opacity: 1 !important; }}
        .cap-2, .cap-3 {{ opacity: 0 !important; }}
      }}
    </style>
  </defs>

  <!-- Open-canvas editorial header -->
  {chr(10).join("  " + h for h in header_els)}

  <!-- Centerpiece Full-Width Panoramic Forest & Rain Lake Painting -->
  <g clip-path="url(#cv-pan-{s})">
    <rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{lake_y - py + 4:.1f}" fill="url(#cv-sky-{s})"/>
    <rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="url(#cv-sun-{s})"/>
{stars_svg}
    <!-- Luminous dawn sun / twilight moon -->
    <circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="36" fill="{t["sun_core"]}" opacity="{"0.14" if dark else "0.42"}"/>
    <circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="22" fill="{t["sun_core"]}" opacity="{"0.28" if dark else "0.78"}"/>
    <circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="13.5" fill="{t["sun_core"]}" opacity="{"0.68" if dark else "0.98"}"/>

    <!-- Layered misty mountains -->
    <path d="{mtn0}" fill="{t["mtn_0"]}" opacity="0.88"/>
    <ellipse cx="{px + 290}" cy="{py + 166}" rx="280" ry="20" fill="url(#cv-mist-{s})" class="mist-a"/>
    <path d="{mtn1}" fill="{t["mtn_1"]}" opacity="0.92"/>

    <!-- Calm reflective forest lake -->
    <rect x="{px:.1f}" y="{lake_y:.1f}" width="{pw:.1f}" height="{py + ph - lake_y:.1f}" fill="url(#cv-lake-{s})"/>
    <line x1="{px:.1f}" y1="{lake_y:.1f}" x2="{px + pw:.1f}" y2="{lake_y:.1f}" stroke="{t["sun_core"]}" stroke-width="0.9" opacity="{"0.22" if dark else "0.55"}"/>
{chr(10).join(reflections)}
{chr(10).join(ripples_svg)}

    <!-- Forested headlands & layered shan-shui pine groves -->
    <path d="{shore_l}" fill="{t["mtn_2"]}" opacity="0.92"/>
    <path d="{shore_r}" fill="{t["mtn_2"]}" opacity="0.92"/>
{chr(10).join(sensing_contours)}
{chr(10).join(tree_svg)}
    <path d="{bank_l}" fill="{t["tree_near"]}" opacity="0.96"/>
    <path d="{bank_r}" fill="{t["tree_near"]}" opacity="0.96"/>
    <ellipse cx="{px + 540}" cy="{lake_y - 6}" rx="340" ry="18" fill="url(#cv-mist-{s})" class="mist-b"/>

    <!-- Atmospheric rainfall & rising spores -->
{chr(10).join(rain_svg)}
{spores_svg}

    <!-- Sweeping spectral / sunlit veil across panorama -->
    <g class="scan-pan">
      <rect x="{px:.1f}" y="{py:.1f}" width="84" height="{ph:.1f}" fill="url(#cv-scan-{s})"/>
      <line x1="{px + 84:.1f}" y1="{py:.1f}" x2="{px + 84:.1f}" y2="{py + ph:.1f}" stroke="{t["scan"]}" stroke-width="0.9" opacity="{"0.38" if dark else "0.14"}"/>
    </g>

    <!-- Optical modality callouts -->
{chr(10).join(pin_geo)}

    <!-- Bottom-left translucent status ribbon -->
    <rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w:.1f}" height="{pill_h:.1f}" rx="8" fill="{t["tag_bg"]}" opacity="{"0.82" if dark else "0.86"}" stroke="{t["art_border"]}" stroke-width="0.8"/>
    <circle cx="{pill_x + 14:.1f}" cy="{pill_y + 14:.1f}" r="3.1" fill="{t["emerald"]}" class="cap-1"/>
    <circle cx="{pill_x + 14:.1f}" cy="{pill_y + 14:.1f}" r="3.1" fill="{t["slate_teal"]}" class="cap-2"/>
    <circle cx="{pill_x + 14:.1f}" cy="{pill_y + 14:.1f}" r="3.1" fill="{t["terracotta"]}" class="cap-3"/>
    {"".join(pill_caps)}
  </g>
  <rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="20" fill="none" stroke="{t["art_border"]}" stroke-width="1"/>
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 2: 3 Illustrated Visual Pillars + Large-Type Language Bar (840 x 346)
# ---------------------------------------------------------------------------

def render_pillars(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"pi{s}_")

    # 3 visual pillar cards: x = 4, 288, 572 (each w=264, gap=20 -> 572+264 = 836)
    w_p, h_art = 264.0, 168.0
    xs = [4.0, 288.0, 572.0]

    # --- Artwork 1: Forest Multimodal (RGB Conifer <-> Spectral/LiDAR Contour Split) ---
    x1, y1 = xs[0], 10.0
    cx1 = x1 + 132.0
    # Left natural pine + right LiDAR contour pine clipped by an animated scanning divider!
    art1 = f"""  <g clip-path="url(#pi-c1-{s})">
    <rect x="{x1}" y="{y1}" width="{w_p}" height="{h_art}" fill="{t["art_bg"]}"/>
    <!-- Subtle terrain contours -->
    <path d="M{x1 - 8},{y1 + 146} Q{x1 + 88},{y1 + 124} {x1 + 178},{y1 + 142} T{x1 + w_p + 8},{y1 + 134} L{x1 + w_p + 8},{y1 + h_art + 4} L{x1 - 8},{y1 + h_art + 4} Z" fill="{t["mtn_0"]}" opacity="{"0.45" if dark else "0.52"}"/>
    <path d="M{x1 - 8},{y1 + 158} Q{x1 + 112},{y1 + 142} {x1 + 268},{y1 + 154} L{x1 + w_p + 8},{y1 + h_art + 4} L{x1 - 8},{y1 + h_art + 4} Z" fill="{t["mtn_1"]}" opacity="{"0.50" if dark else "0.42"}"/>

    <!-- Background subtle pines -->
    {ink_conifer(x1 + 64, y1 + 152, 62, 26, t["tree_far"], 0.45)}
    {ink_conifer(x1 + 206, y1 + 150, 68, 28, t["tree_far"], 0.42)}

    <!-- Left natural botanical half of hero cedar -->
    <g clip-path="url(#pi-left-{s})">
      {ink_conifer(cx1, y1 + 154, 118, 58, t["emerald"], 0.94)}
    </g>

    <!-- Right spectral/LiDAR half: contour rings + wireframe slices + thermal canopy nodes -->
    <g clip-path="url(#pi-right-{s})">
      <rect x="{x1}" y="{y1}" width="{w_p}" height="{h_art}" fill="{t["art_bg_2"]}" opacity="0.55"/>
      {ink_conifer(cx1, y1 + 154, 118, 58, t["slate_teal"], 0.18)}
      <!-- Elevation wireframe slices across tree crown -->
      <g stroke="{t["slate_teal"]}" stroke-width="1" opacity="0.78">
        <line x1="{cx1}" y1="{y1 + 48}" x2="{cx1 + 12}" y2="{y1 + 48}"/>
        <line x1="{cx1}" y1="{y1 + 62}" x2="{cx1 + 19}" y2="{y1 + 62}"/>
        <line x1="{cx1}" y1="{y1 + 76}" x2="{cx1 + 24}" y2="{y1 + 76}"/>
        <line x1="{cx1}" y1="{y1 + 90}" x2="{cx1 + 29}" y2="{y1 + 90}"/>
        <line x1="{cx1}" y1="{y1 + 104}" x2="{cx1 + 33}" y2="{y1 + 104}"/>
        <line x1="{cx1}" y1="{y1 + 118}" x2="{cx1 + 37}" y2="{y1 + 118}"/>
        <line x1="{cx1}" y1="{y1 + 132}" x2="{cx1 + 41}" y2="{y1 + 132}"/>
      </g>
      <!-- Point-cloud thermal canopy dots -->
      <circle cx="{cx1 + 8}" cy="{y1 + 48}" r="2.6" fill="{t["terracotta"]}" class="pi-dot"/>
      <circle cx="{cx1 + 17}" cy="{y1 + 68}" r="2.4" fill="{t["amber"]}"/>
      <circle cx="{cx1 + 26}" cy="{y1 + 92}" r="2.8" fill="{t["terracotta"]}" class="pi-dot" style="animation-delay:0.9s"/>
      <circle cx="{cx1 + 22}" cy="{y1 + 116}" r="2.3" fill="{t["emerald"]}"/>
      <circle cx="{cx1 + 35}" cy="{y1 + 132}" r="2.5" fill="{t["slate_teal"]}"/>
      <circle cx="{cx1 + 24}" cy="{y1 + 92}" r="20" fill="none" stroke="{t["terracotta"]}" stroke-width="0.9" stroke-dasharray="3 3" opacity="0.48"/>
      <circle cx="{cx1 + 24}" cy="{y1 + 92}" r="36" fill="none" stroke="{t["slate_teal"]}" stroke-width="0.8" stroke-dasharray="2 4" opacity="0.36"/>
    </g>

    <!-- Animated scanning spectral plane dividing RGB & LiDAR -->
    <g class="pi-scan">
      <line x1="{cx1}" y1="{y1 + 16}" x2="{cx1}" y2="{y1 + h_art - 10}" stroke="{t["terracotta"]}" stroke-width="1.3" opacity="0.88"/>
      <circle cx="{cx1}" cy="{y1 + 36}" r="3" fill="{t["terracotta"]}"/>
    </g>
    {at.text("RGB  /  LIDAR", x1 + 14, y1 + 24, "mono-500", 10.5, t["ink_muted"])}
  </g>
  <rect x="{x1}" y="{y1}" width="{w_p}" height="{h_art}" rx="14" fill="none" stroke="{t["art_border"]}" stroke-width="1"/>"""

    # --- Artwork 2: Weather Synthesis (Sunlit Clear Horizon Split via Optical Prism into Rain) ---
    x2, y2 = xs[1], 10.0
    p2_rain = "\n".join(
        f'      <line x1="{x2 + rx:.1f}" y1="{y2 + ry:.1f}" x2="{x2 + rx - 6.5:.1f}" y2="{y2 + ry + 20:.1f}" '
        f'stroke="{t["rain"]}" stroke-width="1.1" stroke-linecap="round" stroke-opacity="0.52" class="p2-rn" style="animation-delay:{-rd:.2f}s"/>'
        for rx, ry, rd in [(136, 12, 0.1), (162, 4, 0.7), (188, 18, 1.3), (214, 8, 0.4), (240, 16, 1.0), (150, 44, 1.6), (200, 38, 0.9), (228, 48, 1.4)]
    )
    art2 = f"""  <g clip-path="url(#pi-c2-{s})">
    <!-- Left clear golden dawn / right moody rain sky -->
    <rect x="{x2}" y="{y2}" width="{w_p}" height="{h_art}" fill="url(#pi-w-clear-{s})"/>
    <polygon points="{x2 + 158},{y2} {x2 + w_p},{y2} {x2 + w_p},{y2 + h_art} {x2 + 100},{y2 + h_art}" fill="url(#pi-w-rain-{s})"/>

    <!-- Warm sun on clear side -->
    <circle cx="{x2 + 68}" cy="{y2 + 62}" r="24" fill="{t["sun_core"]}" opacity="{"0.24" if dark else "0.75"}"/>
    <circle cx="{x2 + 68}" cy="{y2 + 62}" r="12" fill="{t["terracotta"] if not dark else t["amber"]}" opacity="0.82"/>

    <!-- Minimal sculpted horizon hills -->
    <path d="M{x2 - 6},{y2 + 124} Q{x2 + 68},{y2 + 96} {x2 + 148},{y2 + 120} T{x2 + w_p + 6},{y2 + 114} L{x2 + w_p + 6},{y2 + h_art + 4} L{x2 - 6},{y2 + h_art + 4} Z" fill="{t["mtn_1"]}" opacity="0.65"/>
    <path d="M{x2 - 6},{y2 + 142} Q{x2 + 110},{y2 + 126} {x2 + w_p + 6},{y2 + 138} L{x2 + w_p + 6},{y2 + h_art + 4} L{x2 - 6},{y2 + h_art + 4} Z" fill="{t["mtn_2"]}" opacity="0.52"/>

    <!-- Animated controlled rainfall & puddle ripples on right side -->
    <g clip-path="url(#pi-w-mask-{s})">
{p2_rain}
      <ellipse cx="{x2 + 194}" cy="{y2 + 148}" rx="18" ry="4" fill="none" stroke="{t["slate_teal"]}" stroke-width="1" class="p2-rip"/>
      <ellipse cx="{x2 + 156}" cy="{y2 + 156}" rx="14" ry="3.2" fill="none" stroke="{t["slate_teal"]}" stroke-width="0.9" class="p2-rip" style="animation-delay:-1.7s"/>
    </g>

    <!-- Diagonal luminous optical prism boundary -->
    <line x1="{x2 + 158}" y1="{y2}" x2="{x2 + 100}" y2="{y2 + h_art}" stroke="{t["tag_bg"]}" stroke-width="2" opacity="0.82"/>
    <circle cx="{x2 + 129}" cy="{y2 + 84}" r="11" fill="{t["tag_bg"]}" stroke="{t["slate_teal"]}" stroke-width="1.2"/>
    <path d="M{x2 + 124.5},{y2 + 84} L{x2 + 133.5},{y2 + 84} M{x2 + 130.5},{y2 + 80.5} L{x2 + 134},{y2 + 84} L{x2 + 130.5},{y2 + 87.5}" fill="none" stroke="{t["slate_teal"]}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
    {at.text("CLEAR  →  RAIN", x2 + 14, y2 + 24, "mono-500", 10.5, t["ink_muted"])}
  </g>
  <rect x="{x2}" y="{y2}" width="{w_p}" height="{h_art}" rx="14" fill="none" stroke="{t["art_border"]}" stroke-width="1"/>"""

    # --- Artwork 3: AI Agent Tooling (Kinetic Dual-Executor Signal Orbit) ---
    x3, y3 = xs[2], 10.0
    hcx, hcy = x3 + 78.0, y3 + 96.0
    c_nx, c_ny = x3 + 206.0, y3 + 56.0
    d_nx, d_ny = x3 + 206.0, y3 + 132.0
    path_c = f"M{hcx + 16:.1f},{hcy - 5:.1f} Q{x3 + 142:.1f},{y3 + 54:.1f} {c_nx - 16:.1f},{c_ny:.1f}"
    path_d = f"M{hcx + 16:.1f},{hcy + 5:.1f} Q{x3 + 142:.1f},{y3 + 136:.1f} {d_nx - 16:.1f},{d_ny:.1f}"
    art3 = f"""  <g clip-path="url(#pi-c3-{s})">
    <rect x="{x3}" y="{y3}" width="{w_p}" height="{h_art}" fill="{t["art_bg"]}"/>
    <!-- Drafting concentric rings around Host hub -->
    <circle cx="{hcx}" cy="{hcy}" r="42" fill="none" stroke="{t["rule_strong"]}" stroke-width="0.8" stroke-dasharray="2 4" opacity="0.65"/>
    <circle cx="{hcx}" cy="{hcy}" r="68" fill="none" stroke="{t["rule"]}" stroke-width="0.8" opacity="0.65"/>
    <line x1="{hcx - 52}" y1="{hcy}" x2="{hcx + 52}" y2="{hcy}" stroke="{t["rule"]}" stroke-width="0.7" opacity="0.55"/>
    <line x1="{hcx}" y1="{hcy - 52}" x2="{hcx}" y2="{hcy + 52}" stroke="{t["rule"]}" stroke-width="0.7" opacity="0.55"/>

    <!-- Curved dispatch signal tracks -->
    <path d="{path_c}" fill="none" stroke="{t["terracotta"]}" stroke-width="1.4" stroke-dasharray="4 4" class="ag-dash"/>
    <path d="{path_d}" fill="none" stroke="{t["slate_teal"]}" stroke-width="1.4" stroke-dasharray="4 4" class="ag-dash"/>

    <!-- Live traveling telemetry packets -->
    <circle r="3.4" fill="{t["terracotta"]}" class="ag-pkt">
      <animateMotion dur="2.6s" repeatCount="indefinite" path="{path_c}"/>
    </circle>
    <circle r="3.4" fill="{t["slate_teal"]}" class="ag-pkt">
      <animateMotion dur="3.1s" begin="0.8s" repeatCount="indefinite" path="{path_d}"/>
    </circle>

    <!-- Host hub -->
    <circle cx="{hcx}" cy="{hcy}" r="22" fill="none" stroke="{t["emerald"]}" stroke-width="1.1" class="ag-ring"/>
    <circle cx="{hcx}" cy="{hcy}" r="18" fill="{t["tag_bg"]}" stroke="{t["emerald"]}" stroke-width="1.6"/>
    <circle cx="{hcx}" cy="{hcy}" r="5.5" fill="{t["emerald"]}"/>
    {at.text("HOST", hcx, hcy + 32, "mono-600", 10.0, t["emerald"], anchor="middle")}

    <!-- Codex node -->
    <rect x="{c_nx - 32}" y="{c_ny - 16}" width="64" height="32" rx="9" fill="{t["tag_bg"]}" stroke="{t["terracotta"]}" stroke-width="1.3"/>
    <circle cx="{c_nx - 20}" cy="{c_ny}" r="3" fill="{t["terracotta"]}"/>
    {at.text("Codex", c_nx + 5, c_ny + 3.8, "mono-600", 10.6, t["ink"], anchor="middle")}

    <!-- DSH node -->
    <rect x="{d_nx - 32}" y="{d_ny - 16}" width="64" height="32" rx="9" fill="{t["tag_bg"]}" stroke="{t["slate_teal"]}" stroke-width="1.3"/>
    <circle cx="{d_nx - 17}" cy="{d_ny}" r="3" fill="{t["slate_teal"]}"/>
    {at.text("DSH", d_nx + 5, d_ny + 3.8, "mono-600", 10.6, t["ink"], anchor="middle")}

    {at.text("MCP  ·  DUAL LOOP", x3 + 14, y3 + 24, "mono-500", 10.5, t["ink_muted"])}
  </g>
  <rect x="{x3}" y="{y3}" width="{w_p}" height="{h_art}" rx="14" fill="none" stroke="{t["art_border"]}" stroke-width="1"/>"""

    # Large, clean, open-canvas captions beneath each of the 3 artworks
    titles_svg = [
        at.text("Forest Multimodal", xs[0] + 2, 206, "sans-600", 18.0, t["ink"], tracking=-0.02),
        at.text("森林多模态数据感知与融合", xs[0] + 2, 229, "sans-400", 13.8, t["ink_muted"]),

        at.text("Weather Synthesis", xs[1] + 2, 206, "sans-600", 18.0, t["ink"], tracking=-0.02),
        at.text("可控降雨与大气图像生成", xs[1] + 2, 229, "sans-400", 13.8, t["ink_muted"]),

        at.text("AI Agent Tooling", xs[2] + 2, 206, "sans-600", 18.0, t["ink"], tracking=-0.02),
        at.text("多智能体编排与开发工具", xs[2] + 2, 229, "sans-400", 13.8, t["ink_muted"]),
    ]

    # Live Language Spectrum bar + large readable breakdown + toolkit line (y=254..340)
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

    bx, by, bw, bh = 4.0, 272.0, 832.0, 9.5
    seg_gap = 2.5
    usable = bw - seg_gap * max(0, len(langs) - 1)
    cx = bx
    segs = []
    for i, (lname, pct) in enumerate(langs):
        col = t["langs"].get(lname, t["langs"]["Other"])
        sw = (bx + bw - cx) if i == len(langs) - 1 else max(6.0, usable * pct / 100.0)
        segs.append(f'    <rect x="{cx:.2f}" y="{by:.1f}" width="{sw:.2f}" height="{bh:.1f}" fill="{col}"/>')
        cx += sw + seg_gap

    leg_dots = []
    lx = 6.0
    for lname, pct in langs[:5]:
        col = t["langs"].get(lname, t["langs"]["Other"])
        leg_dots.append(f'  <circle cx="{lx + 4:.1f}" cy="300.5" r="3.8" fill="{col}"/>')
        titles_svg.append(
            at.rich_text(
                [
                    (f"{lname} ", "sans-600", 13.0, -0.01, t["ink"]),
                    (f"{pct:.1f}%", "mono-400", 11.8, 0.0, t["ink_muted"]),
                ],
                x=lx + 13.0, y=305, default_fill=t["ink"],
            )
        )
        lx += at.measure(f"{lname} {pct:.1f}%", "sans-600", 13.0) + 34.0

    titles_svg.append(at.text(f"{fmt_bytes(total_bytes)} code", 836, 305, "mono-400", 11.8, t["ink_faint"], anchor="end"))
    titles_svg.append(
        at.rich_text(
            [
                ("Toolkit  ", "serif-it", 13.8, 0.0, t["ink_muted"]),
                ("MCP Apps · Codex CLI · DeepSeek Harness · Node.js · CUDA · GitHub Actions", "mono-400", 11.8, 0.0, t["ink_body"]),
            ],
            x=6, y=334, default_fill=t["ink_body"],
        )
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="346" viewBox="0 0 840 346" role="img" aria-label="Three core focus pillars (Forest Multimodal, Weather Synthesis, AI Agent Tooling) and live code language spectrum">
  <title>Core Pillars &amp; Language Spectrum</title>
  <defs>
    <clipPath id="pi-c1-{s}"><rect x="{xs[0]}" y="10" width="{w_p}" height="{h_art}" rx="14"/></clipPath>
    <clipPath id="pi-c2-{s}"><rect x="{xs[1]}" y="10" width="{w_p}" height="{h_art}" rx="14"/></clipPath>
    <clipPath id="pi-c3-{s}"><rect x="{xs[2]}" y="10" width="{w_p}" height="{h_art}" rx="14"/></clipPath>
    <clipPath id="pi-left-{s}"><rect x="{xs[0]}" y="10" width="{w_p * 0.5}" height="{h_art}"/></clipPath>
    <clipPath id="pi-right-{s}"><rect x="{xs[0] + w_p * 0.5}" y="10" width="{w_p * 0.5}" height="{h_art}"/></clipPath>
    <clipPath id="pi-w-mask-{s}"><polygon points="{xs[1] + 158},10 {xs[1] + w_p},10 {xs[1] + w_p},{10 + h_art} {xs[1] + 100},{10 + h_art}"/></clipPath>
    <clipPath id="pi-bar-{s}"><rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4.75"/></clipPath>
    <linearGradient id="pi-w-clear-{s}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["sky_2"] if not dark else "#1C2922"}"/>
      <stop offset="100%" stop-color="{t["art_bg"]}"/>
    </linearGradient>
    <linearGradient id="pi-w-rain-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["sky_0"]}"/>
      <stop offset="100%" stop-color="{t["lake_0"]}"/>
    </linearGradient>
    <linearGradient id="pi-sheen-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes piOsc {{ 0%, 100% {{ transform: translateX(0px); }} 50% {{ transform: translateX(0px); opacity: 0.72; }} }}
      @keyframes p2Rain {{ 0% {{ transform: translate(0px, -16px); opacity: 0; }} 15% {{ opacity: 1; }} 85% {{ opacity: 1; }} 100% {{ transform: translate(-42px, 140px); opacity: 0; }} }}
      @keyframes p2Rip {{ 0% {{ transform: scale(0.25); opacity: 0; }} 20% {{ opacity: 0.75; }} 100% {{ transform: scale(1.65); opacity: 0; }} }}
      @keyframes agDash {{ from {{ stroke-dashoffset: 16; }} to {{ stroke-dashoffset: 0; }} }}
      @keyframes agRing {{ 0%, 100% {{ transform: scale(1); opacity: 0.7; }} 50% {{ transform: scale(1.45); opacity: 0; }} }}
      @keyframes barS {{ 0% {{ transform: translateX(-110px); opacity: 0; }} 12% {{ opacity: 1; }} 45% {{ transform: translateX(880px); opacity: 0; }} 100% {{ transform: translateX(880px); opacity: 0; }} }}
      @keyframes piDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
      .pi-scan {{ animation: piOsc 3.4s ease-in-out infinite; }}
      .pi-dot {{ animation: piDot 2.6s ease-in-out infinite; }}
      .p2-rn {{ animation: p2Rain 1.85s linear infinite; }}
      .p2-rip {{ transform-box: fill-box; transform-origin: center; animation: p2Rip 3.4s ease-out infinite; }}
      .ag-dash {{ animation: agDash 1.4s linear infinite; }}
      .ag-ring {{ transform-box: fill-box; transform-origin: center; animation: agRing 2.8s ease-out infinite; }}
      .pi-sh {{ animation: barS 9s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .pi-scan, .p2-rn, .p2-rip, .ag-dash, .ag-ring, .pi-sh {{ animation: none !important; }}
        .ag-pkt {{ display: none; }}
      }}
    </style>
  </defs>

{art1}
{art2}
{art3}

  <line x1="4" y1="254" x2="836" y2="254" stroke="{t["rule"]}" stroke-width="0.9"/>

  <g clip-path="url(#pi-bar-{s})">
{chr(10).join(segs)}
    <rect x="{bx:.1f}" y="{by:.1f}" width="110" height="{bh:.1f}" fill="url(#pi-sheen-{s})" class="pi-sh"/>
  </g>
{chr(10).join(leg_dots)}

  {chr(10).join("  " + e for e in titles_svg)}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 3: Flagship Visual-First Product Stage (840 x 408)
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

    # Subtle paper topographic motif in bottom-left
    waves = []
    for i in range(4):
        pts = [(x, 314 + i * 24 + math.sin(x * 0.015 + i * 0.7) * 9) for x in range(0, 420, 42)]
        waves.append(f'    <path d="{smooth_path(pts, False)}" fill="none" stroke="{t["contour"]}" stroke-width="0.85" opacity="{0.07 - i * 0.013:.3f}"/>')

    els = [
        at.rich_text(
            [
                ("Featured Open Source", "serif-it", 15.5, 0.0, t["terracotta"]),
                ("  ·  代表作品", "sans-500", 13.2, 0.0, t["ink_muted"]),
            ],
            x=34, y=38, default_fill=t["terracotta"],
        ),
        at.rich_text(
            [
                (tag, "mono-600", 12.2, 0.02, t["terracotta"]),
                (f"   /   {lic}   /   {rels} releases", "mono-400", 11.8, 0.02, t["ink_muted"]),
            ],
            x=806, y=38, default_fill=t["ink_muted"], anchor="end",
        ),
        # Large confident stacked title (zero squeezing!)
        at.text("antigravity-", 34, 108, "sans-600", 33.0, t["ink"], tracking=-0.03),
        at.text("codex-monitor", 34, 144, "sans-600", 33.0, t["ink"], tracking=-0.03),
        # Concise, generous large Chinese pitch (14.5px!)
        at.text("Antigravity 原生 MCP App 右侧栏，", 34, 184, "sans-400", 14.5, t["ink_body"]),
        at.text("实时派单、盯盘与插队纠偏", 34, 208, "sans-400", 14.5, t["ink_body"]),
        at.text("Codex CLI 与 DeepSeek Harness。", 34, 232, "sans-400", 14.5, t["ink_body"]),
        at.text("0.8s 只读同步 · 零 CDP 注入", 34, 266, "mono-400", 12.2, t["emerald"]),
    ]

    # Oversized bare stat numerals (32px + 12px labels)
    stats = [(stars, "stars", 34), (forks, "forks", 136), (rels, "releases", 224)]
    for val, lbl, sx in stats:
        els.append(at.text(val, sx, 344, "sans-600", 33.0, t["ink"], tracking=-0.03))
        els.append(at.text(lbl, sx, 366, "mono-400", 11.8, t["ink_muted"]))
    for dx in (110, 198):
        els.append(at.text("/", dx, 340, "serif-it", 24.0, t["ink_faint"] if dark else t["rule_strong"]))

    # HUGE Dual-Executor Overlapping Product Stage (right 440px!)
    # Back pane: Cool Dark Slate DSH (clear top zone!)
    bx, by, bw, bh = 446.0, 68.0, 360.0, 202.0
    back_txt = [
        at.text("DSH · DeepSeek Harness", bx + 18, by + 23, "mono-500", 11.0, t["fx_back_ink"]),
        at.text("event-driven", bx + bw - 18, by + 23, "mono-400", 10.0, t["fx_back_accent"], anchor="end"),
        at.text("provider/model  ·  subagents on", bx + 18, by + 51, "mono-400", 10.0, t["fx_back_muted"]),
    ]

    # Front pane: Warm Codex monitor.app (big crisp readable 11-12px UI!)
    fx, fy, fw, fh = 378.0, 148.0, 404.0, 234.0
    steer_str = "Steer mid-turn instruction"
    cur_x = fx + 24.0 + at.measure(steer_str, "mono-400", 10.8) + 4.0
    front_txt = [
        at.text("monitor.app", fx + 52, fy + 24, "mono-500", 11.2, t["ink_body"]),
        at.text(tag, fx + 142, fy + 24, "mono-400", 10.2, t["ink_faint"]),
        at.text("Codex", fx + fw - 84, fy + 23.5, "mono-600", 10.2, t["terracotta"], anchor="middle"),
        at.text("DSH", fx + fw - 32, fy + 23.5, "mono-500", 10.2, t["slate_teal"], anchor="middle"),

        at.text("dispatch-042", fx + 26, fy + 82, "mono-600", 11.4, t["ink"]),
        at.text("write · high", fx + 132, fy + 82, "mono-400", 10.0, t["ink_muted"]),
        at.text("RUNNING", fx + fw - 20, fy + 81.5, "mono-600", 9.8, t["emerald"], anchor="end", tracking=0.05),

        at.text("$  pytest tests/test_dispatch.py", fx + 26, fy + 114, "mono-400", 10.5, t["ink_body"]),
        at.text("PASS", fx + fw - 40, fy + 113.5, "mono-600", 9.2, t["emerald"], anchor="middle"),

        at.text("~  plugin/mcp_server.py", fx + 26, fy + 138, "mono-400", 10.5, t["ink_body"]),
        at.text("+48", fx + fw - 74, fy + 137.5, "mono-500", 9.2, t["emerald"], anchor="middle"),
        at.text("-12", fx + fw - 36, fy + 137.5, "mono-500", 9.2, t["terracotta"], anchor="middle"),

        at.text("~  ui-src/monitor_pane.ts", fx + 26, fy + 162, "mono-400", 10.5, t["ink_body"], cls="fg-pulse"),
        at.text("+21", fx + fw - 74, fy + 161.5, "mono-500", 9.2, t["emerald"], anchor="middle", cls="fg-pulse"),
        at.text("-4", fx + fw - 36, fy + 161.5, "mono-500", 9.2, t["terracotta"], anchor="middle", cls="fg-pulse"),

        at.text(steer_str, fx + 24, fy + 206, "mono-400", 10.8, t["ink_muted"]),
        at.text("OPEN ↗", fx + fw - 44, fy + 205.5, "mono-600", 9.4, "#FFFFFF", anchor="middle"),
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="408" viewBox="0 0 840 408" role="img" aria-label="Featured open-source project: antigravity-codex-monitor ({esc(tag)}, {stars} stars, {forks} forks, {rels} releases)">
  <title>antigravity-codex-monitor</title>
  <defs>
    <clipPath id="fg-sh-{s}"><rect x="4" y="2" width="832" height="404" rx="16"/></clipPath>
    <clipPath id="fg-bar-{s}"><rect x="{fx + 16:.1f}" y="{fy + 50:.1f}" width="{fw - 32:.1f}" height="6" rx="3"/></clipPath>
    <linearGradient id="fg-pc-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["terracotta"]}"/>
      <stop offset="100%" stop-color="{t["amber"]}"/>
    </linearGradient>
    <linearGradient id="fg-gl-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.62"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes fgSw {{ 0% {{ transform: translateX(-100px); }} 100% {{ transform: translateX(390px); }} }}
      @keyframes fgCur {{ 0%, 49% {{ opacity: 0.92; }} 50%, 100% {{ opacity: 0; }} }}
      @keyframes fgDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.28; }} }}
      @keyframes fgEq {{ 0%, 100% {{ transform: scaleY(0.30); }} 50% {{ transform: scaleY(1); }} }}
      @keyframes fgRow {{ 0%, 100% {{ opacity: 0.65; }} 50% {{ opacity: 1; }} }}
      .fg-sweep {{ animation: fgSw 3.1s ease-in-out infinite; }}
      .fg-cur {{ animation: fgCur 1.1s steps(1) infinite; }}
      .fg-dot {{ animation: fgDot 1.9s ease-in-out infinite; }}
      .fg-eq {{ transform-box: fill-box; transform-origin: bottom; animation: fgEq 1.35s ease-in-out infinite; }}
      .fg-pulse {{ animation: fgRow 3.2s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .fg-sweep, .fg-cur, .fg-dot, .fg-eq, .fg-pulse {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#fg-sh-{s})">
    <rect x="4" y="2" width="832" height="404" fill="{t["sheet"]}"/>
{chr(10).join(waves)}

    <line x1="34" y1="54" x2="806" y2="54" stroke="{t["sheet_border"]}" stroke-width="0.9"/>
    <line x1="34" y1="296" x2="342" y2="296" stroke="{t["sheet_border"]}" stroke-width="0.9"/>

    <!-- Back overlapping dark slate DSH pane -->
    <g>
      <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="12" fill="{t["fx_back_bg"]}" stroke="{t["fx_back_line"]}" stroke-width="1"/>
      <line x1="{bx:.1f}" y1="{by + 34:.1f}" x2="{bx + bw:.1f}" y2="{by + 34:.1f}" stroke="{t["fx_back_line"]}" stroke-width="0.9"/>
      <rect x="{bx + 18:.1f}" y="{by + 62:.1f}" width="214" height="4.5" rx="2.25" fill="#233740"/>
      <rect x="{bx + 18:.1f}" y="{by + 62:.1f}" width="148" height="4.5" rx="2.25" fill="{t["fx_back_accent"]}"/>
      <g fill="{t["fx_back_accent"]}" opacity="0.88">
        <rect x="{bx + bw - 50:.1f}" y="{by + 48:.1f}" width="3" height="16" rx="1.2" class="fg-eq" style="animation-delay:0.0s"/>
        <rect x="{bx + bw - 43:.1f}" y="{by + 48:.1f}" width="3" height="16" rx="1.2" class="fg-eq" style="animation-delay:0.22s"/>
        <rect x="{bx + bw - 36:.1f}" y="{by + 48:.1f}" width="3" height="16" rx="1.2" class="fg-eq" style="animation-delay:0.46s"/>
        <rect x="{bx + bw - 29:.1f}" y="{by + 48:.1f}" width="3" height="16" rx="1.2" class="fg-eq" style="animation-delay:0.14s"/>
        <rect x="{bx + bw - 22:.1f}" y="{by + 48:.1f}" width="3" height="16" rx="1.2" class="fg-eq" style="animation-delay:0.36s"/>
      </g>
      {"".join(back_txt)}
    </g>

    <!-- Soft layered shadow beneath front Codex pane -->
    <rect x="{fx + 7:.1f}" y="{fy + 9:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="12" fill="{t["fx_shadow"]}" opacity="{"0.38" if dark else "0.09"}"/>
    <rect x="{fx + 2:.1f}" y="{fy + 3:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="12" fill="{t["fx_shadow"]}" opacity="{"0.24" if dark else "0.05"}"/>

    <!-- Front active warm Codex monitor.app pane -->
    <g>
      <rect x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="12" fill="{t["fx_front_bg"]}" stroke="{t["fx_front_line"]}" stroke-width="1"/>
      <path d="M{fx:.1f},{fy + 12:.1f} Q{fx:.1f},{fy:.1f} {fx + 12:.1f},{fy:.1f} L{fx + fw - 12:.1f},{fy:.1f} Q{fx + fw:.1f},{fy:.1f} {fx + fw:.1f},{fy + 12:.1f} L{fx + fw:.1f},{fy + 38:.1f} L{fx:.1f},{fy + 38:.1f} Z" fill="{t["fx_front_bar"]}"/>
      <line x1="{fx:.1f}" y1="{fy + 38:.1f}" x2="{fx + fw:.1f}" y2="{fy + 38:.1f}" stroke="{t["fx_front_line"]}" stroke-width="0.9"/>
      <circle cx="{fx + 16:.1f}" cy="{fy + 19:.1f}" r="3.4" fill="{t["terracotta"]}" opacity="0.84"/>
      <circle cx="{fx + 28:.1f}" cy="{fy + 19:.1f}" r="3.4" fill="{t["amber"]}" opacity="0.84"/>
      <circle cx="{fx + 40:.1f}" cy="{fy + 19:.1f}" r="3.4" fill="{t["emerald"]}" opacity="0.84"/>

      <rect x="{fx + fw - 112:.1f}" y="{fy + 9:.1f}" width="56" height="20" rx="5" fill="{t["terracotta_soft"]}"/>
      <rect x="{fx + fw - 51:.1f}" y="{fy + 9:.1f}" width="38" height="20" rx="5" fill="{t["slate_teal_soft"]}"/>

      <!-- Sweeping terracotta-amber sticky progress bar -->
      <rect x="{fx + 16:.1f}" y="{fy + 50:.1f}" width="{fw - 32:.1f}" height="6" rx="3" fill="{t["sheet_alt"]}"/>
      <g clip-path="url(#fg-bar-{s})">
        <rect x="{fx + 16:.1f}" y="{fy + 50:.1f}" width="276" height="6" rx="3" fill="url(#fg-pc-{s})"/>
        <rect x="{fx + 16:.1f}" y="{fy + 50:.1f}" width="92" height="6" fill="url(#fg-gl-{s})" class="fg-sweep"/>
      </g>

      <!-- Live dispatch card -->
      <line x1="{fx + 16:.1f}" y1="{fy + 68:.1f}" x2="{fx + 16:.1f}" y2="{fy + 170:.1f}" stroke="{t["terracotta"]}" stroke-width="2.8" stroke-linecap="round"/>
      <circle cx="{fx + fw - 78:.1f}" cy="{fy + 78:.1f}" r="2.8" fill="{t["emerald"]}" class="fg-dot"/>
      <line x1="{fx + 26:.1f}" y1="{fy + 94:.1f}" x2="{fx + fw - 16:.1f}" y2="{fy + 94:.1f}" stroke="{t["fx_front_line"]}" stroke-width="0.85"/>

      <rect x="{fx + fw - 62:.1f}" y="{fy + 102:.1f}" width="44" height="16" rx="4" fill="{t["fx_add_bg"]}"/>
      <rect x="{fx + fw - 92:.1f}" y="{fy + 126:.1f}" width="35" height="16" rx="4" fill="{t["fx_add_bg"]}"/>
      <rect x="{fx + fw - 52:.1f}" y="{fy + 126:.1f}" width="34" height="16" rx="4" fill="{t["fx_del_bg"]}"/>
      <rect x="{fx + fw - 92:.1f}" y="{fy + 150:.1f}" width="35" height="16" rx="4" fill="{t["fx_add_bg"]}" class="fg-pulse"/>
      <rect x="{fx + fw - 52:.1f}" y="{fy + 150:.1f}" width="34" height="16" rx="4" fill="{t["fx_del_bg"]}" class="fg-pulse"/>

      <!-- Steer composer -->
      <rect x="{fx + 16:.1f}" y="{fy + 186:.1f}" width="{fw - 32:.1f}" height="32" rx="7" fill="{t["fx_front_inset"]}" stroke="{t["fx_front_line"]}" stroke-width="0.9"/>
      <rect x="{cur_x:.1f}" y="{fy + 195:.1f}" width="1.5" height="14" fill="{t["terracotta"]}" class="fg-cur"/>
      <rect x="{fx + fw - 72:.1f}" y="{fy + 190.5:.1f}" width="56" height="23" rx="5" fill="{t["terracotta"]}"/>

      {"".join(front_txt)}
    </g>

    {chr(10).join("    " + e for e in els)}
  </g>
  <rect x="4" y="2" width="832" height="404" rx="16" fill="none" stroke="{t["sheet_border"]}" stroke-width="1"/>
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 4: Twin Visual Cards for Companion Works — ONLY dsh-tray & HRIG
# (840 x 204, IntrinsicWeather removed)
# ---------------------------------------------------------------------------

def render_works(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    at = GlyphAtlas(f"wk{s}_")
    spec_map = {sp["name"]: sp for sp in COMPANION_REPOS}
    # Keep strictly the configured 2 works in order
    by_name = {c["name"]: c for c in data["companions"]}
    items = []
    for sp in COMPANION_REPOS:
        it = dict(by_name.get(sp["name"], {}))
        it.setdefault("name", sp["name"])
        it["kind"] = sp["kind"]
        it["accent"] = sp["accent"]
        it.setdefault("tag", sp["tag_fallback"])
        it.setdefault("language", "JavaScript" if sp["name"].startswith("dsh") else "Python")
        it.setdefault("stars", 0)
        it.setdefault("pushed_at", "2026-11")
        items.append((it, sp))

    els = [
        at.rich_text(
            [
                ("More Works", "serif-it", 15.5, 0.0, t["ink_muted"]),
                ("  ·  更多开源与复现", "sans-500", 13.2, 0.0, t["ink_faint"]),
            ],
            x=6, y=22, default_fill=t["ink_muted"],
        ),
    ]

    # Card 1 (left, x=4..410, w=406, y=38..198, h=160): dsh-tray-restart-on-update + Tray Menu vignette
    it1, sp1 = items[0]
    x1, y1, cw, ch = 4.0, 38.0, 406.0, 160.0
    vx1, vy1, vw, vh = x1 + 292.0, y1 + 18.0, 98.0, 124.0
    lcol1 = t["langs"].get(it1["language"], t["langs"]["Other"])
    meta1 = f"★ {it1['stars']}  ↗" if it1["stars"] > 0 else f"{it1['tag']}  ↗"

    card1 = f"""  <rect x="{x1}" y="{y1}" width="{cw}" height="{ch}" rx="14" fill="{t["art_bg"]}" stroke="{t["art_border"]}" stroke-width="1"/>
  <rect x="{x1}" y="{y1 + 20}" width="3.2" height="32" rx="1.6" fill="{t["slate_teal"]}"/>
  <!-- Mini Visual Vignette: Native Windows Tray Menu with Restart & Shield -->
  <g>
    <rect x="{vx1}" y="{vy1}" width="{vw}" height="{vh}" rx="10" fill="{t["art_bg_2"]}" stroke="{t["rule"]}" stroke-width="0.9"/>
    <!-- Floating tray popup menu -->
    <rect x="{vx1 + 10}" y="{vy1 + 12}" width="78" height="72" rx="7" fill="{t["tray_bg"]}" stroke="{t["rule_strong"]}" stroke-width="0.9"/>
    <rect x="{vx1 + 15}" y="{vy1 + 36}" width="68" height="20" rx="4.5" fill="{t["tray_hi"]}"/>
    <!-- Animated circular restart icon -->
    <path d="M{vx1 + 25.5},{vy1 + 43} A4,4 0 1 1 {vx1 + 22},{vy1 + 47.5}" fill="none" stroke="{t["emerald"]}" stroke-width="1.3" stroke-linecap="round"/>
    <path d="M{vx1 + 24},{vy1 + 41.2} L{vx1 + 26.8},{vy1 + 43} L{vx1 + 24},{vy1 + 44.8}" fill="none" stroke="{t["emerald"]}" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
    {at.text("Open", vx1 + 24, vy1 + 28, "sans-400", 9.4, t["ink_muted"])}
    {at.text("Restart", vx1 + 33, vy1 + 49, "sans-600", 9.6, t["emerald"])}
    {at.text("Quit", vx1 + 24, vy1 + 72, "sans-400", 9.4, t["ink_muted"])}
    <!-- Taskbar & verified shield indicator -->
    <rect x="{vx1 + 10}" y="{vy1 + 94}" width="78" height="18" rx="4" fill="{t["tray_bg"]}" stroke="{t["rule"]}" stroke-width="0.8"/>
    <circle cx="{vx1 + 74}" cy="{vy1 + 103}" r="4.2" fill="{t["slate_teal"]}" class="wk-dot"/>
    {at.text("SHA-256", vx1 + 18, vy1 + 106.2, "mono-500", 8.2, t["ink_muted"])}
  </g>
  <circle cx="{x1 + 24}" cy="{y1 + 137}" r="3.8" fill="{lcol1}"/>"""

    els += [
        at.text("ORIGINAL", x1 + 20, y1 + 30, "mono-600", 10.2, t["slate_teal"], tracking=0.06),
        at.text(it1["name"], x1 + 20, y1 + 58, "sans-600", 17.5, t["ink"], tracking=-0.02),
        at.text(sp1["line1"], x1 + 20, y1 + 86, "sans-400", 13.5, t["ink_body"]),
        at.text(sp1["line2"], x1 + 20, y1 + 108, "sans-400", 12.6, t["ink_muted"]),
        at.text(it1["language"], x1 + 35, y1 + 141.5, "sans-500", 12.2, t["ink_body"]),
        at.text(meta1, x1 + 276, y1 + 141.5, "mono-400", 11.6, t["ink_muted"], anchor="end"),
    ]

    # Card 2 (right, x=430..836, w=406, y=38..198, h=160): HRIG + Extreme Rain Driving Scene vignette
    it2, sp2 = items[1]
    x2, y2 = 430.0, 38.0
    vx2, vy2 = x2 + 292.0, y2 + 18.0
    lcol2 = t["langs"].get(it2["language"], t["langs"]["Other"])
    meta2 = f"★ {it2['stars']}  ↗" if it2["stars"] > 0 else f"{it2['pushed_at']}  ↗"

    hrig_rain = "\n".join(
        f'      <line x1="{vx2 + rx}" y1="{vy2 + ry}" x2="{vx2 + rx - 6}" y2="{vy2 + ry + 22}" '
        f'stroke="#9ED6E6" stroke-width="1" stroke-linecap="round" stroke-opacity="0.58" class="wk-rn" style="animation-delay:{-rd:.2f}s"/>'
        for rx, ry, rd in [(16, -8, 0.1), (36, -14, 0.7), (56, -6, 1.3), (76, -12, 0.4), (92, -8, 1.0), (26, 22, 1.5), (66, 18, 0.85), (84, 28, 1.2)]
    )

    card2 = f"""  <rect x="{x2}" y="{y2}" width="{cw}" height="{ch}" rx="14" fill="{t["art_bg"]}" stroke="{t["art_border"]}" stroke-width="1"/>
  <rect x="{x2}" y="{y2 + 20}" width="3.2" height="32" rx="1.6" fill="{t["terracotta"]}"/>
  <!-- Mini Visual Vignette: Extreme Rain Driving Scene & Headlight Cones -->
  <g clip-path="url(#wk-r2-{s})">
    <rect x="{vx2}" y="{vy2}" width="{vw}" height="{vh}" fill="url(#wk-road-{s})"/>
    <!-- Wet perspective highway -->
    <polygon points="{vx2 + 44},{vy2 + 64} {vx2 + 54},{vy2 + 64} {vx2 + 94},{vy2 + vh} {vx2 + 4},{vy2 + vh}" fill="#1E3038" opacity="0.85"/>
    <line x1="{vx2 + 49}" y1="{vy2 + 68}" x2="{vx2 + 49}" y2="{vy2 + vh}" stroke="{t["road_beam"]}" stroke-width="1.2" stroke-dasharray="5 6" opacity="0.55"/>
    <!-- Twin atmospheric headlight cones in heavy rain -->
    <polygon points="{vx2 + 42},{vy2 + 78} {vx2 + 8},{vy2 + vh} {vx2 + 46},{vy2 + vh}" fill="url(#wk-cone-{s})"/>
    <polygon points="{vx2 + 56},{vy2 + 78} {vx2 + 52},{vy2 + vh} {vx2 + 90},{vy2 + vh}" fill="url(#wk-cone-{s})"/>
    <circle cx="{vx2 + 42}" cy="{vy2 + 78}" r="2.6" fill="#FFF4D4"/>
    <circle cx="{vx2 + 56}" cy="{vy2 + 78}" r="2.6" fill="#FFF4D4"/>
    <!-- Heavy diagonal rain streaks -->
{hrig_rain}
  </g>
  <rect x="{vx2}" y="{vy2}" width="{vw}" height="{vh}" rx="10" fill="none" stroke="{t["rule_strong"]}" stroke-width="0.9"/>
  <circle cx="{x2 + 24}" cy="{y2 + 137}" r="3.8" fill="{lcol2}"/>"""

    els += [
        at.text("FORK  ·  PATCH", x2 + 20, y2 + 30, "mono-600", 10.2, t["terracotta"], tracking=0.06),
        at.text(it2["name"], x2 + 20, y2 + 58, "sans-600", 17.5, t["ink"], tracking=-0.02),
        at.text(sp2["line1"], x2 + 20, y2 + 86, "sans-400", 13.5, t["ink_body"]),
        at.text(sp2["line2"], x2 + 20, y2 + 108, "sans-400", 12.6, t["ink_muted"]),
        at.text(it2["language"], x2 + 35, y2 + 141.5, "sans-500", 12.2, t["ink_body"]),
        at.text(meta2, x2 + 276, y2 + 141.5, "mono-400", 11.6, t["ink_muted"], anchor="end"),
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="204" viewBox="0 0 840 204" role="img" aria-label="More works: dsh-tray-restart-on-update and HRIG">
  <title>More Works</title>
  <defs>
    <clipPath id="wk-r2-{s}"><rect x="{vx2}" y="{vy2}" width="{vw}" height="{vh}" rx="10"/></clipPath>
    <linearGradient id="wk-road-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["road_sky"]}"/>
      <stop offset="100%" stop-color="{t["road_bot"]}"/>
    </linearGradient>
    <linearGradient id="wk-cone-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["road_beam"]}" stop-opacity="0.46"/>
      <stop offset="100%" stop-color="{t["road_beam"]}" stop-opacity="0.02"/>
    </linearGradient>
{at.defs_xml()}
    <style>
      @keyframes wkRain {{ 0% {{ transform: translate(0px, 0px); opacity: 0; }} 15% {{ opacity: 1; }} 85% {{ opacity: 1; }} 100% {{ transform: translate(-28px, 118px); opacity: 0; }} }}
      @keyframes wkDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.42; }} }}
      .wk-rn {{ animation: wkRain 1.55s linear infinite; }}
      .wk-dot {{ animation: wkDot 2.4s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{ .wk-rn, .wk-dot {{ animation: none !important; }} }}
    </style>
  </defs>
{card1}
{card2}
  {chr(10).join("  " + e for e in els)}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 5: Giant Telemetry + Tall Living Canopy Topography + Colophon (840 x 424)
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

    # 5 giant spacious stat columns (36px numerals + 12.2px labels!)
    streak_val = f"{m['current_streak']}d" if m["current_streak"] > 0 else f"{m['longest_streak']}d"
    streak_lbl = "streak" if m["current_streak"] > 0 else "best streak"
    stat_cols = [
        (fmt_int(m["contributions_total"]), "contributions", t["emerald"]),
        (fmt_int(m["commits"]) if m["commits"] is not None else "-", "commits", t["ink"]),
        (fmt_int(m["prs"]) if m["prs"] is not None else "-", "pull requests", t["ink"]),
        (fmt_int(m["stars"]), "stars", t["amber"]),
        (streak_val, streak_lbl, t["terracotta"]),
    ]
    step = 832.0 / len(stat_cols)
    for i, (val, lbl, vcol) in enumerate(stat_cols):
        cx = 4.0 + i * step + step * 0.5
        els.append(at.text(val, cx, 46, "sans-600", 36.0, vcol, anchor="middle", tracking=-0.03))
        els.append(at.text(lbl, cx, 69, "mono-400", 12.0, t["ink_muted"], anchor="middle"))
        if i > 0:
            sx = 4.0 + i * step
            els.append(at.text("/", sx, 43, "serif-it", 24.0, t["ink_faint"] if dark else t["rule_strong"], anchor="middle"))

    # Section caption above tall canopy topography
    els.append(
        at.rich_text(
            [
                ("Canopy Topography", "serif-it", 15.5, 0.0, t["ink_muted"]),
                ("  ·  近一年贡献地形图", "sans-500", 13.2, 0.0, t["ink_faint"]),
            ],
            x=6, y=114, default_fill=t["ink_muted"],
        )
    )
    els.append(at.text(f"synced {data['synced_date']} utc", 834, 114, "mono-400", 11.4, t["ink_faint"], anchor="end"))

    # 53-week landscape spanning x=44..836 (pitch = 15.0, cell = 11.4, gap = 3.6 -> 53*15 - 3.6 = 791.4 -> right=835.4!)
    grid_x = 44.0
    grid_y = 232.0
    cell = 11.4
    gap = 3.6
    pitch = cell + gap
    grid_w = max(1, n_weeks) * pitch - gap
    grid_right = grid_x + grid_w

    sky_top = 132.0
    sky_base = 200.0
    sky_h = sky_base - sky_top

    weekly_sums = [sum(d["count"] for d in w) for w in weeks]
    max_week = max(max(weekly_sums, default=1), 1)

    ridge_pts: list[tuple[float, float]] = []
    echo_pts: list[tuple[float, float]] = []
    pines_svg: list[str] = []
    for wi, wsum in enumerate(weekly_sums):
        cx = grid_x + wi * pitch + cell * 0.5
        foothill = 3.0 + math.sin(wi * 0.31 + 0.6) * 1.6 + math.cos(wi * 0.64) * 0.9
        norm = math.sqrt(wsum / max_week) if wsum > 0 else 0.0
        elev = foothill + norm * (sky_h - 10.0)
        py = sky_base - elev
        ridge_pts.append((cx, py))
        echo_pts.append((cx, sky_base - (foothill * 1.45 + norm * (sky_h - 20.0) * 0.58)))
        if wsum > 0:
            ph = 9.0 + norm * 16.0
            pw = 6.2 + norm * 5.2
            pcol = t["terracotta"] if wsum >= max_week * 0.65 else t["emerald"]
            pines_svg.append("    " + mini_pine(cx, py + 0.5, ph, pw, pcol, 0.62 + norm * 0.34))

    ridge_line = smooth_path(ridge_pts)
    echo_line = smooth_path(echo_pts)
    ridge_area = f"{ridge_line} L{ridge_pts[-1][0]:.1f},{sky_base:.1f} L{ridge_pts[0][0]:.1f},{sky_base:.1f} Z" if ridge_pts else ""
    echo_area = f"{echo_line} L{echo_pts[-1][0]:.1f},{sky_base:.1f} L{echo_pts[0][0]:.1f},{sky_base:.1f} Z" if echo_pts else ""

    # Peak annotation (large crisp 13.5px italic!)
    peak_svg = ""
    if m["peak_count"] > 0 and ridge_pts:
        pwi = min(max(0, m["peak_week_idx"]), len(ridge_pts) - 1)
        pkx, pky = ridge_pts[pwi]
        p_note = f"peak {m['peak_count']}/d · {fmt_md(m['peak_date'])}"
        if pkx > grid_right - 165:
            tx, anchor, lx_end = pkx - 22.0, "end", pkx - 16.0
        else:
            tx, anchor, lx_end = pkx + 22.0, "start", pkx + 16.0
        els.append(at.text(p_note, tx, 144, "serif-it", 13.5, t["terracotta"], anchor=anchor))
        peak_svg = (
            f'  <line x1="{pkx:.1f}" y1="{pky:.1f}" x2="{pkx:.1f}" y2="{sky_base:.1f}" stroke="{t["terracotta"]}" stroke-width="1" stroke-dasharray="2 2.5" opacity="0.65"/>\n'
            f'  <line x1="{lx_end:.1f}" y1="140.5" x2="{pkx + (-5 if anchor == "end" else 5):.1f}" y2="{pky:.1f}" stroke="{t["terracotta"]}" stroke-width="0.9" opacity="0.60"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="6" fill="none" stroke="{t["terracotta"]}" stroke-width="1.1" class="pk-ring"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="3" fill="{t["terracotta"]}"/>'
        )

    # Month axis (crisp 11px!)
    last_m = ""
    last_mx = -100.0
    for wi, w in enumerate(weeks):
        if not w:
            continue
        ym = w[0]["date"][:7]
        if ym != last_m:
            mx = grid_x + wi * pitch
            if mx - last_mx >= 40.0 and mx <= grid_right - 18.0:
                els.append(at.text(MONTH_ABBR[int(ym[5:7])], mx, 221.5, "mono-400", 10.6, t["ink_muted"]))
                last_mx = mx
            last_m = ym

    # Weekday axis (crisp 10.2px!)
    for row_idx, wd in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        wy = grid_y + row_idx * pitch + cell * 0.78
        els.append(at.text(wd, 36, wy, "mono-400", 10.0, t["ink_faint"], anchor="end"))

    # 53 x 7 organic raindrop pebbles
    empty_els, active_els, active_pts = [], [], []
    sweep_dur = 12.0
    for wi, w in enumerate(weeks):
        cx0 = grid_x + wi * pitch
        for d in w:
            d_obj = dt.date.fromisoformat(d["date"])
            slot = (d_obj.weekday() + 1) % 7
            cy0 = grid_y + slot * pitch
            lvl = max(0, min(4, int(d["level"])))
            cnt = int(d["count"])
            if cnt == 0:
                empty_els.append(f'<rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell}" height="{cell}" rx="4.2"/>')
            else:
                delay = (wi / max(1, n_weeks)) * sweep_dur + slot * 0.05
                active_els.append(
                    f'    <rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell}" height="{cell}" rx="4.2" '
                    f'fill="{t["levels"][lvl]}" class="pb-act" style="animation-delay:{delay:.2f}s"/>'
                )
                active_pts.append((cx0 + cell * 0.5, cy0 + cell * 0.5))

    trail_svg = ""
    if len(active_pts) >= 2:
        pts = active_pts
        if len(pts) > 40:
            step_i = (len(pts) - 1) / 39.0
            pts = [pts[int(round(i * step_i))] for i in range(40)]
        trail_d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        orb_dur = max(8.0, min(14.5, len(pts) * 0.44))
        trail_svg = (
            f'  <path d="{trail_d}" fill="none" stroke="{t["terracotta"]}" stroke-width="0.95" '
            f'stroke-dasharray="2 4.2" opacity="{"0.32" if dark else "0.26"}"/>\n'
            f'  <g class="ffly">\n'
            f'    <circle r="8.5" fill="{t["terracotta"]}" opacity="0.22"/>\n'
            f'    <circle r="3.4" fill="{t["terracotta"]}"/>\n'
            f'    <circle r="1.4" fill="#FFFFFF" opacity="0.95"/>\n'
            f'    <animateMotion dur="{orb_dur:.1f}s" repeatCount="indefinite" path="{trail_d}"/>\n'
            f'    <animate attributeName="opacity" values="0;1;1;1;0" keyTimes="0;0.06;0.5;0.94;1" dur="{orb_dur:.1f}s" repeatCount="indefinite"/>\n'
            f'  </g>'
        )

    # Readable footer & legend (11.6px!)
    foot = f"{m['active_days']} active days · {m['forks']} forks · {m['public_repos']} public repos · auto-synced daily"
    els.append(at.text(foot, 44, 358, "mono-400", 11.2, t["ink_muted"]))
    els.append(at.text("quiet", 706, 357.5, "mono-400", 10.6, t["ink_faint"], anchor="end"))
    leg_pebbles = []
    for i, lc in enumerate(t["levels"]):
        lx = 715 + i * 15.0
        st = f' stroke="{t["l0_stroke"]}" stroke-width="0.6"' if i == 0 else ""
        leg_pebbles.append(f'  <rect x="{lx:.1f}" y="348" width="11" height="11" rx="4.2" fill="{lc}"{st}/>')
    els.append(at.text("surge", 835, 357.5, "mono-400", 10.6, t["ink_faint"], anchor="end"))

    # Printed book colophon (13.5px italic + 12.2px Chinese)
    els.append(at.text("“Vision under weather. Agents under watch.”", 6, 408, "serif-it", 13.5, t["ink_muted"]))
    els.append(at.text(f"@{data['username']}  ·  欢迎交流多模态视觉、天气生成与 AI Agent", 834, 408, "sans-400", 12.2, t["ink_faint"], anchor="end"))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="424" viewBox="0 0 840 424" role="img" aria-label="GitHub activity summary and 53-week canopy contribution topography: {fmt_int(m['contributions_total'])} contributions">
  <title>Telemetry &amp; Canopy Topography</title>
  <defs>
    <linearGradient id="pl-r-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="{"0.36" if dark else "0.26"}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="pl-e-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["slate_teal"]}" stop-opacity="{"0.24" if dark else "0.15"}"/>
      <stop offset="100%" stop-color="{t["slate_teal"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="pl-sw-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="0"/>
      <stop offset="76%" stop-color="{t["emerald"]}" stop-opacity="{"0.11" if dark else "0.075"}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="{"0.30" if dark else "0.20"}"/>
    </linearGradient>
    <clipPath id="pl-cl-{s}"><rect x="{grid_x:.1f}" y="124" width="{grid_w:.1f}" height="214"/></clipPath>
{at.defs_xml()}
    <style>
      @keyframes plSw {{ 0% {{ transform: translateX(-68px); opacity: 0; }} 5% {{ opacity: 1; }} 92% {{ opacity: 1; }} 100% {{ transform: translateX({grid_w + 18:.1f}px); opacity: 0; }} }}
      @keyframes pbP {{ 0%, 100% {{ opacity: 0.88; }} 8% {{ opacity: 1; }} 22% {{ opacity: 0.85; }} }}
      @keyframes pkR {{ 0%, 100% {{ transform: scale(1); opacity: 0.72; }} 50% {{ transform: scale(1.95); opacity: 0; }} }}
      .pl-sweep {{ animation: plSw {sweep_dur:.1f}s linear -2.6s infinite; }}
      .pb-act {{ animation: pbP {sweep_dur:.1f}s ease-in-out infinite; }}
      .pk-ring {{ transform-box: fill-box; transform-origin: center; animation: pkR 2.9s ease-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .pl-sweep, .pb-act, .pk-ring {{ animation: none !important; }}
        .ffly {{ display: none; }}
      }}
    </style>
  </defs>

  <line x1="4" y1="86" x2="836" y2="86" stroke="{t["rule"]}" stroke-width="0.9"/>
  <line x1="{grid_x:.1f}" y1="158" x2="{grid_right:.1f}" y2="158" stroke="{t["rule"]}" stroke-width="0.7" stroke-dasharray="2 5"/>
  <line x1="{grid_x:.1f}" y1="{sky_base:.1f}" x2="{grid_right:.1f}" y2="{sky_base:.1f}" stroke="{t["rule_strong"]}" stroke-width="0.85"/>

  <path d="{echo_area}" fill="url(#pl-e-{s})"/>
  <path d="{echo_line}" fill="none" stroke="{t["slate_teal"]}" stroke-width="0.95" opacity="0.44"/>
  <path d="{ridge_area}" fill="url(#pl-r-{s})"/>
  <g>
{chr(10).join(pines_svg)}
  </g>
  <path d="{ridge_line}" fill="none" stroke="{t["emerald"]}" stroke-width="1.7" stroke-linecap="round"/>
{peak_svg}

  <g fill="{t["levels"][0]}" stroke="{t["l0_stroke"]}" stroke-width="0.55">
    {"".join(empty_els)}
  </g>
  <g>
{chr(10).join(active_els)}
  </g>

  <g clip-path="url(#pl-cl-{s})">
    <g class="pl-sweep">
      <rect x="{grid_x:.1f}" y="124" width="60" height="214" fill="url(#pl-sw-{s})"/>
      <line x1="{grid_x + 60:.1f}" y1="124" x2="{grid_x + 60:.1f}" y2="336" stroke="{t["emerald"]}" stroke-width="0.95" opacity="0.44"/>
      <line x1="{grid_x + 42:.1f}" y1="138" x2="{grid_x + 38:.1f}" y2="152" stroke="{t["rain"]}" stroke-width="0.85" stroke-opacity="0.38" stroke-linecap="round"/>
      <line x1="{grid_x + 24:.1f}" y1="164" x2="{grid_x + 20:.1f}" y2="177" stroke="{t["rain"]}" stroke-width="0.85" stroke-opacity="0.30" stroke-linecap="round"/>
      <line x1="{grid_x + 49:.1f}" y1="176" x2="{grid_x + 45:.1f}" y2="188" stroke="{t["rain"]}" stroke-width="0.85" stroke-opacity="0.35" stroke-linecap="round"/>
    </g>
  </g>

{trail_svg}
{chr(10).join(leg_pebbles)}

  <line x1="4" y1="384" x2="398" y2="384" stroke="{t["rule"]}" stroke-width="0.85"/>
  <line x1="442" y1="384" x2="836" y2="384" stroke="{t["rule"]}" stroke-width="0.85"/>
  {mini_pine(411.0, 386.5, 6.5, 4.2, t["slate_teal"], 0.58)}
  {mini_pine(420.0, 386.5, 9.5, 5.8, t["emerald"], 0.84)}
  {mini_pine(429.0, 386.5, 6.5, 4.2, t["slate_teal"], 0.58)}

  {chr(10).join("  " + e for e in els)}
</svg>
"""


def write_all_assets(data: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    renderers = [
        ("cover", render_cover),
        ("pillars", render_pillars),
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
    parser = argparse.ArgumentParser(description="Build Lyl101010 visual-first GitHub profile SVGs.")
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

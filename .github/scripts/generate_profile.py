#!/usr/bin/env python3
"""Generate dual-theme (light/dark) SVG visual plates for Lyl101010's GitHub profile.

Uses Python standard library only and pulls live public data from the official
GitHub REST and GraphQL APIs.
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

ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"
SNAPSHOT_PATH = DATA_DIR / "profile-snapshot.json"

DEFAULT_USERNAME = "Lyl101010"
FLAGSHIP_REPO = "antigravity-codex-monitor"
COMPANION_REPOS = [
    {
        "name": "dsh-tray-restart-on-update",
        "kind": "ORIGINAL",
        "accent": "slate_teal",
        "tag_fallback": "v0.1.0",
        "summary_en": "Native Windows tray restart plugin for DSH.",
        "summary_zh": "更新前恢复托盘重启菜单 · SHA-256 备份回退",
        "badge_extra": "MIT",
    },
    {
        "name": "IntrinsicWeather",
        "kind": "FORK · PATCH",
        "accent": "emerald",
        "tag_fallback": "CVPR '26",
        "summary_en": "Weather editing in intrinsic image space.",
        "summary_zh": "补充 512px 渲染器推理校验与守护脚本",
        "badge_extra": "CVPR '26",
    },
    {
        "name": "HRIG",
        "kind": "FORK · PATCH",
        "accent": "terracotta",
        "tag_fallback": "RAIN SYNTH",
        "summary_en": "Controllable extreme rainy image synthesis.",
        "summary_zh": "修复实景推理种子、计时与掩码路径处理",
        "badge_extra": "RAIN",
    },
]

# Harmonious dual-theme palettes:
# Light -> Morning Mist & Archival Paper
# Dark  -> Night Canopy & Monsoon Ink
THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "suffix": "l",
        "bg_a": "#F8F5EE",
        "bg_b": "#F2ECE1",
        "panel": "#FCFBF8",
        "inset": "#EFE9DD",
        "inset_deep": "#E7E0D2",
        "border": "#D8D0C1",
        "border_soft": "#E6DFD2",
        "border_strong": "#C8BEA9",
        "edge_hi": "#FFFFFF",
        "ink": "#18231E",
        "ink_sub": "#3E4F47",
        "ink_muted": "#67746D",
        "ink_faint": "#8F9A93",
        "emerald": "#246B50",
        "emerald_mid": "#3C8E6F",
        "emerald_soft": "#DCECE4",
        "emerald_line": "#B5D5C6",
        "terracotta": "#C25937",
        "terracotta_hi": "#D97452",
        "terracotta_soft": "#F6E2DA",
        "terracotta_line": "#E5BCAE",
        "slate_teal": "#2F667A",
        "slate_teal_soft": "#DCEAEF",
        "slate_teal_line": "#B4D1DC",
        "amber": "#A6751E",
        "amber_soft": "#F4EAD4",
        "amber_line": "#E2CCA0",
        # Hero observatory viewport colors
        "sky_top": "#DAE5DF",
        "sky_mid": "#E7ECE7",
        "sky_bot": "#F3EFE6",
        "orb_core": "#F7E5C4",
        "orb_glow": "#E8B978",
        "mtn_far": "#B8C9C0",
        "mtn_mid": "#8FA99C",
        "mtn_near": "#5E7F70",
        "tree_far": "#7B988B",
        "tree_mid": "#466B5B",
        "tree_near": "#234436",
        "mist": "#F7F4ED",
        "rain": "#2F667A",
        "scan": "#246B50",
        "hud_bg": "#FBF9F4",
        "hud_ink": "#203029",
        "contour": "#5E7368",
        # Contribution intensity levels (L0..L4)
        "levels": ["#EAE3D6", "#BADCCB", "#70B497", "#2C7D5F", "#C25937"],
        "l0_stroke": "#DFD7C7",
        # Mockup monitor pane
        "ui_bg": "#FBF9F5",
        "ui_bar": "#F1ECE2",
        "ui_card": "#FFFFFF",
        "ui_stroke": "#DCD4C5",
        "ui_diff_add_bg": "#DCECE4",
        "ui_diff_del_bg": "#F6E2DA",
        # Language chart colors
        "langs": {
            "Python": "#2A6F55",
            "TypeScript": "#2F667A",
            "JavaScript": "#B88424",
            "CSS": "#C25937",
            "PowerShell": "#4D7C8A",
            "Shell": "#5E8B63",
            "HTML": "#B55D4C",
            "Other": "#8C938E",
        },
    },
    "dark": {
        "suffix": "d",
        "bg_a": "#111A16",
        "bg_b": "#0C1310",
        "panel": "#141F1B",
        "inset": "#1A2722",
        "inset_deep": "#1F2F29",
        "border": "#263730",
        "border_soft": "#1E2D27",
        "border_strong": "#32483F",
        "edge_hi": "#3A5449",
        "ink": "#EEF2EC",
        "ink_sub": "#A8BAB0",
        "ink_muted": "#72887D",
        "ink_faint": "#4F6459",
        "emerald": "#4EC998",
        "emerald_mid": "#31956E",
        "emerald_soft": "#143529",
        "emerald_line": "#225844",
        "terracotta": "#EB8560",
        "terracotta_hi": "#F4A07E",
        "terracotta_soft": "#341F18",
        "terracotta_line": "#5C3528",
        "slate_teal": "#67BCD4",
        "slate_teal_soft": "#142E37",
        "slate_teal_line": "#255261",
        "amber": "#E8BA62",
        "amber_soft": "#332915",
        "amber_line": "#5A4723",
        # Hero observatory viewport colors
        "sky_top": "#08100E",
        "sky_mid": "#0E1C19",
        "sky_bot": "#172D27",
        "orb_core": "#D7EFE4",
        "orb_glow": "#4EC998",
        "mtn_far": "#182E28",
        "mtn_mid": "#12241F",
        "mtn_near": "#0D1B17",
        "tree_far": "#1E3A32",
        "tree_mid": "#152B24",
        "tree_near": "#0B1914",
        "mist": "#85B8A5",
        "rain": "#7CCBE0",
        "scan": "#4EC998",
        "hud_bg": "#0C1512",
        "hud_ink": "#DCE7E1",
        "contour": "#5D8776",
        # Contribution intensity levels (L0..L4)
        "levels": ["#18241F", "#1B4B39", "#28785A", "#43B287", "#EB8560"],
        "l0_stroke": "#22322B",
        # Mockup monitor pane
        "ui_bg": "#0D1512",
        "ui_bar": "#131F1B",
        "ui_card": "#16241F",
        "ui_stroke": "#283B33",
        "ui_diff_add_bg": "#15362A",
        "ui_diff_del_bg": "#362019",
        # Language chart colors
        "langs": {
            "Python": "#4EC998",
            "TypeScript": "#67BCD4",
            "JavaScript": "#E8BA62",
            "CSS": "#EB8560",
            "PowerShell": "#81A9C9",
            "Shell": "#78C28B",
            "HTML": "#E08475",
            "Other": "#687C72",
        },
    },
}

FONT_CSS = """
.display { font-family: Georgia, 'Iowan Old Style', 'Palatino Linotype', 'Times New Roman', serif; }
.sans { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'Noto Sans CJK SC', sans-serif; }
.mono { font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'Noto Sans CJK SC', monospace; font-variant-numeric: tabular-nums; }
""".strip()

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
        return "—"
    return iso_str[:7]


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
    """Parse GitHub's public contributions calendar fragment if GraphQL is unavailable."""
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
        # GitHub weeks run Sunday (weekday=6) through Saturday (weekday=5)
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
                week_days = []
                for d in w["contributionDays"]:
                    week_days.append(
                        {
                            "date": d["date"],
                            "count": int(d["contributionCount"]),
                            "level": level_map.get(d["contributionLevel"], 0),
                        }
                    )
                weeks.append(week_days)
            return {
                "total": int(cal["totalContributions"]),
                "commits": int(cc["totalCommitContributions"]),
                "prs": int(cc["totalPullRequestContributions"]),
                "issues": int(cc["totalIssueContributions"]),
                "reviews": int(cc["totalPullRequestReviewContributions"]),
                "weeks": weeks,
            }
        except (urllib.error.URLError, KeyError, TypeError) as exc:
            print(f"GraphQL contributions lookup failed ({exc}); falling back to public calendar.", file=sys.stderr)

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

    # Current streak allows today (the last slot) to still be 0 if yesterday was active.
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
    # Keep strictly public repositories only.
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

    # Flagship repository details
    flag_raw = repo_map.get(FLAGSHIP_REPO, {})
    try:
        flag_releases = fetch_paginated(
            f"https://api.github.com/repos/{username}/{FLAGSHIP_REPO}/releases",
            token=token,
            max_pages=10,
        )
        published_releases = [rel for rel in flag_releases if not rel.get("draft")]
        release_count = len(published_releases)
        latest_tag = published_releases[0]["tag_name"] if published_releases else "v2.6.0"
        latest_date = fmt_ym(published_releases[0].get("published_at")) if published_releases else fmt_ym(flag_raw.get("pushed_at"))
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
        if spec["kind"] == "ORIGINAL":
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
                "badge_extra": spec["badge_extra"],
                "summary_en": spec["summary_en"],
                "summary_zh": spec["summary_zh"],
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
    """Return snapshot dict without volatile date stamp for clean diffing."""
    copied = dict(data)
    copied.pop("synced_date", None)
    return copied


# ---------------------------------------------------------------------------
# SVG helper geometry
# ---------------------------------------------------------------------------

def smooth_ridge_path(points: list[tuple[float, float]]) -> str:
    """Create a smooth Catmull-Rom-like cubic bezier path through (x, y) points."""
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
        tension = 0.22
        c1x = p1[0] + (p2[0] - p0[0]) * tension
        c1y = p1[1] + (p2[1] - p0[1]) * tension
        c2x = p2[0] - (p3[0] - p1[0]) * tension
        c2y = p2[1] - (p3[1] - p1[1]) * tension
        # Prevent cubic overshooting below baseline
        max_y = max(p1[1], p2[1])
        min_y = min(p1[1], p2[1])
        c1y = min(max_y, max(min_y - 2.0, c1y))
        c2y = min(max_y, max(min_y - 2.0, c2y))
        parts.append(f"C{c1x:.1f},{c1y:.1f} {c2x:.1f},{c2y:.1f} {p2[0]:.1f},{p2[1]:.1f}")
    return " ".join(parts)


def pine_tree_svg(cx: float, base_y: float, h: float, w: float, color: str, opacity: float = 1.0) -> str:
    """Build a crisp stylized 3-tier conifer silhouette."""
    top_y = base_y - h
    t1_bot = top_y + h * 0.42
    t2_top = top_y + h * 0.25
    t2_bot = top_y + h * 0.68
    t3_top = top_y + h * 0.48
    t3_bot = base_y - h * 0.08

    w1 = w * 0.28
    w2 = w * 0.41
    w3 = w * 0.52

    d = (
        f"M{cx:.1f},{top_y:.1f} "
        f"L{cx + w1:.1f},{t1_bot:.1f} L{cx + w1 * 0.46:.1f},{t1_bot - h * 0.03:.1f} "
        f"L{cx + w2:.1f},{t2_bot:.1f} L{cx + w2 * 0.52:.1f},{t2_bot - h * 0.03:.1f} "
        f"L{cx + w3:.1f},{t3_bot:.1f} "
        f"L{cx + w * 0.07:.1f},{t3_bot:.1f} L{cx + w * 0.07:.1f},{base_y:.1f} "
        f"L{cx - w * 0.07:.1f},{base_y:.1f} L{cx - w * 0.07:.1f},{t3_bot:.1f} "
        f"L{cx - w3:.1f},{t3_bot:.1f} "
        f"L{cx - w2 * 0.52:.1f},{t2_bot - h * 0.03:.1f} L{cx - w2:.1f},{t2_bot:.1f} "
        f"L{cx - w1 * 0.46:.1f},{t1_bot - h * 0.03:.1f} L{cx - w1:.1f},{t1_bot:.1f} Z"
    )
    op_attr = f' opacity="{opacity:.2f}"' if opacity < 0.99 else ""
    return f'<path d="{d}" fill="{color}"{op_attr}/>'


def contour_wave(y_base: float, amp: float, phase: float, freq: float, x0: float = 0, x1: float = 560, steps: int = 24) -> str:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        y = y_base + math.sin(t * freq + phase) * amp + math.cos(t * (freq * 1.7) - phase) * (amp * 0.35)
        pts.append((x, y))
    return smooth_ridge_path(pts)


# ---------------------------------------------------------------------------
# Plate 1: Hero Banner (920 x 320)
# ---------------------------------------------------------------------------

def render_hero(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    username = esc(data["username"])
    since_year = esc(data["since_year"])
    dark = mode == "dark"

    # Subtle background topographic contour lines in left/center paper area
    contours = []
    for idx in range(7):
        y_b = 205 + idx * 17.5
        amp = 10.5 + (idx % 3) * 3.8
        d = contour_wave(y_b, amp, phase=0.5 + idx * 0.55, freq=4.6, x0=-12, x1=545, steps=22)
        op = (0.11 if dark else 0.095) * (1.0 - idx * 0.08)
        contours.append(f'    <path d="{d}" fill="none" stroke="{t["contour"]}" stroke-width="1" opacity="{op:.3f}"/>')

    # Upper subtle contour accent behind eyebrow
    for idx in range(3):
        y_b = 18 + idx * 15
        d = contour_wave(y_b, 7.0, phase=2.1 + idx * 0.7, freq=3.8, x0=260, x1=540, steps=14)
        op = (0.09 if dark else 0.075) * (1.0 - idx * 0.2)
        contours.append(f'    <path d="{d}" fill="none" stroke="{t["contour"]}" stroke-width="0.9" opacity="{op:.3f}"/>')

    # Layered forest viewport: local coordinate system inside (520, 26, 366, 268)
    vw, vh = 366, 268
    far_ridge = (
        f"M0,152 Q52,118 112,136 T228,116 T366,138 L366,{vh} L0,{vh} Z"
    )
    mid_ridge = (
        f"M0,178 Q68,148 136,166 T262,150 T366,168 L366,{vh} L0,{vh} Z"
    )
    near_ridge = (
        f"M0,204 Q96,184 186,198 T366,190 L366,{vh} L0,{vh} Z"
    )

    trees_far = [
        (24, 178, 36, 16), (48, 173, 44, 19), (79, 169, 34, 15),
        (114, 172, 42, 18), (154, 177, 38, 16), (195, 170, 48, 20),
        (232, 166, 40, 17), (268, 163, 46, 19), (306, 169, 39, 17),
        (340, 173, 44, 18),
    ]
    trees_mid = [
        (14, 206, 56, 25), (42, 201, 66, 29), (74, 204, 52, 23),
        (104, 199, 72, 31), (140, 205, 58, 26), (174, 202, 64, 28),
        (216, 198, 76, 32), (252, 201, 60, 26), (288, 196, 68, 30),
        (324, 200, 62, 27), (354, 204, 54, 24),
    ]
    trees_near = [
        (8, 238, 78, 36), (36, 242, 62, 29), (86, 240, 88, 40),
        (126, 242, 58, 27), (182, 241, 70, 32), (236, 239, 92, 42),
        (276, 242, 66, 30), (318, 239, 82, 37), (356, 241, 72, 33),
    ]
    tree_els = []
    for cx, by, h, w in trees_far:
        tree_els.append("      " + pine_tree_svg(cx, by, h, w, t["tree_far"], 0.72))
    for cx, by, h, w in trees_mid:
        tree_els.append("      " + pine_tree_svg(cx, by, h, w, t["tree_mid"], 0.90))
    for cx, by, h, w in trees_near:
        tree_els.append("      " + pine_tree_svg(cx, by, h, w, t["tree_near"], 0.98))

    # Diagonal rainfall streaks across 3 depth classes
    rain_specs = [
        (28, -28, 18, "r-fast", 0.0, 0.34),
        (64, -40, 24, "r-mid", 0.45, 0.28),
        (98, -20, 16, "r-slow", 0.9, 0.22),
        (132, -35, 26, "r-fast", 1.15, 0.36),
        (168, -24, 19, "r-mid", 0.2, 0.26),
        (206, -42, 25, "r-fast", 0.72, 0.35),
        (242, -26, 17, "r-slow", 1.4, 0.22),
        (278, -36, 23, "r-mid", 0.62, 0.30),
        (314, -22, 20, "r-fast", 1.32, 0.34),
        (348, -38, 22, "r-slow", 0.35, 0.24),
        (46, -54, 15, "r-slow", 1.75, 0.20),
        (116, -48, 21, "r-mid", 1.28, 0.28),
        (188, -56, 16, "r-slow", 0.55, 0.21),
        (260, -50, 24, "r-fast", 1.62, 0.32),
        (332, -46, 18, "r-mid", 0.95, 0.27),
        (82, -30, 22, "r-fast", 0.30, 0.30),
        (224, -32, 20, "r-mid", 1.85, 0.26),
        (296, -28, 17, "r-slow", 1.12, 0.22),
    ]
    rain_boost = 0.04 if dark else 0.06
    rain_els = []
    for rx, ry, length, cls, delay, op in rain_specs:
        dx = -length * 0.28
        dy = length
        rain_els.append(
            f'      <line x1="{rx}" y1="{ry}" x2="{rx + dx:.1f}" y2="{ry + dy:.1f}" '
            f'stroke="{t["rain"]}" stroke-width="0.95" stroke-linecap="round" '
            f'stroke-opacity="{min(0.42, op + rain_boost):.2f}" class="{cls}" style="animation-delay:{-delay:.2f}s"/>'
        )

    # Subtle canopy sensor pins inside viewport (lit as scan beam sweeps)
    sensor_pins = [
        (76, 134, "RGB", 1.7, t["emerald"], 28),
        (166, 148, "DEPTH", 4.0, t["slate_teal"], 38),
        (232, 126, "RAIN", 5.6, t["terracotta"], 32),
        (302, 138, "AGENT", 7.5, t["emerald"], 38),
    ]
    pin_els = []
    for px, py, plabel, delay, pcol, bw_lbl in sensor_pins:
        pin_els.append(
            f'      <g class="pin-echo" style="animation-delay:{delay:.1f}s">\n'
            f'        <circle cx="{px}" cy="{py}" r="8.5" fill="none" stroke="{pcol}" stroke-width="1" opacity="0.62"/>\n'
            f'        <circle cx="{px}" cy="{py}" r="2.5" fill="{pcol}"/>\n'
            f'        <line x1="{px + 5.5}" y1="{py - 5.5}" x2="{px + 13}" y2="{py - 13}" stroke="{pcol}" stroke-width="0.95" opacity="0.82"/>\n'
            f'        <rect x="{px + 13}" y="{py - 22}" width="{bw_lbl}" height="12.5" rx="3" fill="{t["hud_bg"]}" opacity="{"0.82" if dark else "0.86"}" stroke="{pcol}" stroke-width="0.6" stroke-opacity="0.5"/>\n'
            f'        <text x="{px + 13 + bw_lbl / 2:.1f}" y="{py - 13.1}" text-anchor="middle" class="mono" font-size="7.3" font-weight="700" letter-spacing="0.06em" fill="{t["hud_ink"]}">{plabel}</text>\n'
            f'      </g>'
        )

    # Dark-mode faint stars in upper sky of viewport
    stars_svg = ""
    if dark:
        star_pts = [
            (44, 34, 1.1, 0.55), (92, 52, 0.9, 0.40), (146, 28, 1.2, 0.65),
            (194, 46, 0.8, 0.35), (242, 32, 1.0, 0.50), (316, 44, 1.1, 0.55),
            (338, 68, 0.85, 0.38), (68, 72, 0.8, 0.32), (168, 66, 0.9, 0.42),
        ]
        stars_svg = "\n".join(
            f'      <circle cx="{sx}" cy="{sy}" r="{sr}" fill="#E6F4EC" opacity="{sop}"/>'
            for sx, sy, sr, sop in star_pts
        )

    # Spec pills at bottom-left
    chips = [
        (38, 146, "Forest Multimodal", t["emerald"]),
        (194, 148, "Weather Synthesis", t["slate_teal"]),
        (352, 130, "Agent Tooling", t["terracotta"]),
    ]
    chip_els = []
    for cx, cw, clabel, cdot in chips:
        chip_els.append(
            f'  <rect x="{cx}" y="230" width="{cw}" height="29" rx="14.5" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="1"/>\n'
            f'  <circle cx="{cx + 15}" cy="244.5" r="3.4" fill="{cdot}"/>\n'
            f'  <text x="{cx + 26}" y="248.5" class="sans" font-size="11.5" font-weight="500" fill="{t["ink_sub"]}">{clabel}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="320" viewBox="0 0 920 320" role="img" aria-label="{username} — Canopy &amp; Signal GitHub Profile">
  <defs>
    <linearGradient id="h-bg-{s}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <radialGradient id="h-wash-e-{s}" cx="16%" cy="14%" r="48%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="{"0.11" if dark else "0.065"}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="h-wash-t-{s}" cx="48%" cy="94%" r="40%">
      <stop offset="0%" stop-color="{t["terracotta"]}" stop-opacity="{"0.09" if dark else "0.055"}"/>
      <stop offset="100%" stop-color="{t["terracotta"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="h-shimmer-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="0"/>
      <stop offset="35%" stop-color="{t["emerald"]}" stop-opacity="0.65"/>
      <stop offset="68%" stop-color="{t["terracotta"]}" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="{t["terracotta"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="h-sky-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["sky_top"]}"/>
      <stop offset="56%" stop-color="{t["sky_mid"]}"/>
      <stop offset="100%" stop-color="{t["sky_bot"]}"/>
    </linearGradient>
    <radialGradient id="h-orb-{s}" cx="74%" cy="32%" r="36%">
      <stop offset="0%" stop-color="{t["orb_core"]}" stop-opacity="{"0.42" if dark else "0.85"}"/>
      <stop offset="34%" stop-color="{t["orb_glow"]}" stop-opacity="{"0.16" if dark else "0.28"}"/>
      <stop offset="100%" stop-color="{t["orb_glow"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="h-mist-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["mist"]}" stop-opacity="0"/>
      <stop offset="28%" stop-color="{t["mist"]}" stop-opacity="{"0.16" if dark else "0.52"}"/>
      <stop offset="72%" stop-color="{t["mist"]}" stop-opacity="{"0.14" if dark else "0.48"}"/>
      <stop offset="100%" stop-color="{t["mist"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="h-scan-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["scan"]}" stop-opacity="0"/>
      <stop offset="78%" stop-color="{t["scan"]}" stop-opacity="{"0.15" if dark else "0.11"}"/>
      <stop offset="100%" stop-color="{t["scan"]}" stop-opacity="{"0.42" if dark else "0.32"}"/>
    </linearGradient>
    <clipPath id="h-card-clip-{s}">
      <rect x="1" y="1" width="918" height="318" rx="20"/>
    </clipPath>
    <clipPath id="h-vp-clip-{s}">
      <rect x="0" y="0" width="{vw}" height="{vh}" rx="14"/>
    </clipPath>
    <style>
      {FONT_CSS}
      @keyframes topBeam {{
        0% {{ transform: translateX(-260px); opacity: 0; }}
        10% {{ opacity: 1; }}
        36% {{ opacity: 1; }}
        45%, 100% {{ transform: translateX(960px); opacity: 0; }}
      }}
      @keyframes beacon {{
        0%, 100% {{ transform: scale(1); opacity: 0.78; }}
        50% {{ transform: scale(1.95); opacity: 0; }}
      }}
      @keyframes rainFall {{
        0% {{ transform: translate(0px, 0px); opacity: 0; }}
        10% {{ opacity: 1; }}
        82% {{ opacity: 1; }}
        100% {{ transform: translate(-76px, 272px); opacity: 0; }}
      }}
      @keyframes mistA {{
        0%, 100% {{ transform: translateX(-28px); }}
        50% {{ transform: translateX(28px); }}
      }}
      @keyframes mistB {{
        0%, 100% {{ transform: translateX(24px); }}
        50% {{ transform: translateX(-24px); }}
      }}
      @keyframes scanSweep {{
        0% {{ transform: translateX(-68px); opacity: 0; }}
        6% {{ opacity: 1; }}
        88% {{ opacity: 1; }}
        96%, 100% {{ transform: translateX(380px); opacity: 0; }}
      }}
      @keyframes pinEcho {{
        0%, 100% {{ opacity: 0.14; }}
        10% {{ opacity: 0.96; }}
        26% {{ opacity: 0.22; }}
      }}
      @keyframes cap1 {{
        0%, 29% {{ opacity: 1; }}
        33%, 96% {{ opacity: 0; }}
        100% {{ opacity: 1; }}
      }}
      @keyframes cap2 {{
        0%, 31% {{ opacity: 0; }}
        35%, 62% {{ opacity: 1; }}
        66%, 100% {{ opacity: 0; }}
      }}
      @keyframes cap3 {{
        0%, 64% {{ opacity: 0; }}
        68%, 94% {{ opacity: 1; }}
        98%, 100% {{ opacity: 0; }}
      }}
      @keyframes contourFloat {{
        0%, 100% {{ transform: translateY(0px); }}
        50% {{ transform: translateY(-2.5px); }}
      }}
      .top-beam {{ animation: topBeam 9.5s cubic-bezier(0.4, 0, 0.2, 1) infinite; }}
      .beacon-ring {{ transform-box: fill-box; transform-origin: center; animation: beacon 2.8s ease-out infinite; }}
      .r-fast {{ animation: rainFall 1.75s linear infinite; }}
      .r-mid {{ animation: rainFall 2.25s linear infinite; }}
      .r-slow {{ animation: rainFall 2.85s linear infinite; }}
      .mist-a {{ animation: mistA 15s ease-in-out infinite; }}
      .mist-b {{ animation: mistB 19s ease-in-out infinite; }}
      .scan-beam {{ animation: scanSweep 9.6s linear infinite; }}
      .pin-echo {{ animation: pinEcho 9.6s ease-in-out infinite; }}
      .cap-1 {{ animation: cap1 10.5s ease-in-out infinite; }}
      .cap-2 {{ animation: cap2 10.5s ease-in-out infinite; }}
      .cap-3 {{ animation: cap3 10.5s ease-in-out infinite; }}
      .contours {{ animation: contourFloat 12s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .top-beam, .beacon-ring, .r-fast, .r-mid, .r-slow, .mist-a, .mist-b,
        .scan-beam, .pin-echo, .cap-2, .cap-3, .contours {{ animation: none !important; }}
        .cap-1 {{ animation: none !important; opacity: 1 !important; }}
        .cap-2, .cap-3 {{ opacity: 0 !important; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#h-card-clip-{s})">
    <rect x="0" y="0" width="920" height="320" fill="url(#h-bg-{s})"/>
    <rect x="0" y="0" width="920" height="320" fill="url(#h-wash-e-{s})"/>
    <rect x="0" y="0" width="920" height="320" fill="url(#h-wash-t-{s})"/>

    <g class="contours">
{chr(10).join(contours)}
    </g>

    <rect x="0" y="1" width="240" height="1.8" fill="url(#h-shimmer-{s})" class="top-beam"/>
  </g>

  <rect x="1" y="1" width="918" height="318" rx="20" fill="none" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="22" y1="2" x2="898" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.8" opacity="{"0.28" if dark else "0.75"}"/>

  <!-- Subtle archival registration marks -->
  <g stroke="{t["ink_faint"]}" stroke-width="0.8" opacity="0.45">
    <path d="M18 14v8M14 18h8"/>
    <path d="M18 298v8M14 302h8"/>
    <path d="M498 14v8M494 18h8"/>
  </g>

  <!-- Left column: Editorial identity -->
  <rect x="38" y="34" width="234" height="24" rx="12" fill="{t["inset"]}" stroke="{t["border_soft"]}" stroke-width="1"/>
  <circle cx="53" cy="46" r="4.5" fill="none" stroke="{t["emerald"]}" stroke-width="1.2" class="beacon-ring"/>
  <circle cx="53" cy="46" r="3" fill="{t["emerald"]}"/>
  <text x="65" y="49.7" class="mono" font-size="9.5" font-weight="600" letter-spacing="0.09em" fill="{t["ink_sub"]}">OBSERVATORY // CANOPY &amp; SIGNAL</text>

  <!-- Custom Canopy & Signal Emblem -->
  <g transform="translate(38, 84)">
    <rect x="0" y="0" width="46" height="46" rx="12" fill="{t["panel"]}" stroke="{t["border_strong"]}" stroke-width="1.1"/>
    <path d="M23 11 L33 23 L13 23 Z" fill="{t["emerald"]}" opacity="0.92"/>
    <path d="M23 18.5 L35.5 31.5 L10.5 31.5 Z" fill="{t["slate_teal"]}" opacity="0.62"/>
    <line x1="14" y1="35.5" x2="32" y2="35.5" stroke="{t["ink_muted"]}" stroke-width="1.4" stroke-linecap="round"/>
    <circle cx="23" cy="8.5" r="2.7" fill="{t["terracotta"]}"/>
  </g>

  <text x="98" y="121" class="sans" font-size="41" font-weight="700" letter-spacing="-0.03em" fill="{t["ink"]}">{username}</text>
  <text x="292" y="100" class="mono" font-size="10" font-weight="500" letter-spacing="0.06em" fill="{t["ink_muted"]}">EST. {since_year}</text>

  <text x="38" y="162" class="display" font-size="18.5" font-style="italic" fill="{t["ink"]}">Vision under weather. Agents under observation.</text>
  <text x="38" y="191" class="sans" font-size="13.5" fill="{t["ink_sub"]}">探索森林多模态数据与天气图像生成，</text>
  <text x="38" y="212" class="sans" font-size="13.5" fill="{t["ink_sub"]}">也构建克制、可观测的 AI Agent 开发工具与开源项目。</text>

{chr(10).join(chip_els)}

  <line x1="38" y1="276" x2="482" y2="276" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="38" y="294" class="mono" font-size="9.6" letter-spacing="0.08em" fill="{t["ink_muted"]}">MULTIMODAL CV  ·  WEATHER SYNTHESIS  ·  MCP ECOSYSTEM</text>

  <!-- Right column: Living Multimodal Forest & Rain Observatory Viewport -->
  <g transform="translate(520, 26)">
    <g clip-path="url(#h-vp-clip-{s})">
      <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#h-sky-{s})"/>
      <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#h-orb-{s})"/>
{stars_svg}
      <!-- Soft sun / moon disc -->
      <circle cx="272" cy="74" r="18" fill="{t["orb_core"]}" opacity="{"0.26" if dark else "0.78"}"/>
      <circle cx="272" cy="74" r="11" fill="{t["orb_core"]}" opacity="{"0.55" if dark else "0.95"}"/>

      <!-- Distant misty ridges -->
      <path d="{far_ridge}" fill="{t["mtn_far"]}" opacity="0.88"/>
      <path d="{mid_ridge}" fill="{t["mtn_mid"]}" opacity="0.92"/>
      <ellipse cx="180" cy="176" rx="190" ry="18" fill="url(#h-mist-{s})" class="mist-a"/>

      <!-- Stylized conifer forest canopy -->
{chr(10).join(tree_els)}

      <!-- Low valley mist & foreground slope -->
      <path d="{near_ridge}" fill="{t["mtn_near"]}" opacity="0.34"/>
      <ellipse cx="195" cy="212" rx="205" ry="16" fill="url(#h-mist-{s})" class="mist-b"/>

      <!-- Animated diagonal rainfall streaks -->
      <g>
{chr(10).join(rain_els)}
      </g>

      <!-- Subtle faint grid ticks -->
      <g stroke="{t["scan"]}" stroke-width="0.6" opacity="{"0.16" if dark else "0.12"}">
        <line x1="92" y1="0" x2="92" y2="232" stroke-dasharray="2 6"/>
        <line x1="183" y1="0" x2="183" y2="232" stroke-dasharray="2 6"/>
        <line x1="274" y1="0" x2="274" y2="232" stroke-dasharray="2 6"/>
        <line x1="0" y1="116" x2="366" y2="116" stroke-dasharray="2 6"/>
      </g>

      <!-- Lidar / spectral vertical scan sweep -->
      <g class="scan-beam">
        <rect x="0" y="0" width="54" height="234" fill="url(#h-scan-{s})"/>
        <line x1="54" y1="0" x2="54" y2="234" stroke="{t["scan"]}" stroke-width="1.2" opacity="0.72"/>
      </g>

      <!-- Sensor callouts echoing as beam crosses -->
{chr(10).join(pin_els)}

      <!-- Top HUD bar -->
      <g opacity="0.92">
        <path d="M12 20v-8h8M354 20v-8h-8M12 214v8h8M354 214v8h-8" fill="none" stroke="{t["hud_ink"]}" stroke-width="1.1" opacity="0.45"/>
        <text x="24" y="23" class="mono" font-size="8.6" font-weight="600" letter-spacing="0.08em" fill="{t["hud_ink"]}" opacity="0.82">PLATE 00 // FIELD.OBS</text>
        <circle cx="318" cy="19.5" r="2.5" fill="{t["terracotta"]}"/>
        <text x="325" y="22.8" class="mono" font-size="8.4" font-weight="600" letter-spacing="0.08em" fill="{t["hud_ink"]}" opacity="0.82">LIVE</text>
      </g>

      <!-- Bottom glass telemetry footer -->
      <rect x="0" y="232" width="{vw}" height="36" fill="{t["hud_bg"]}" opacity="{"0.88" if dark else "0.90"}"/>
      <line x1="0" y1="232" x2="{vw}" y2="232" stroke="{t["border"]}" stroke-width="1"/>
      <circle cx="17" cy="250" r="2.8" fill="{t["emerald"]}" class="cap-1"/>
      <circle cx="17" cy="250" r="2.8" fill="{t["slate_teal"]}" class="cap-2"/>
      <circle cx="17" cy="250" r="2.8" fill="{t["terracotta"]}" class="cap-3"/>
      <text x="28" y="253.5" class="mono cap-1" font-size="9.5" fill="{t["ink_sub"]}">01  forest.multimodal  ·  rgb / spectral / depth</text>
      <text x="28" y="253.5" class="mono cap-2" font-size="9.5" fill="{t["ink_sub"]}">02  weather.synthesis  ·  rain / mist / intrinsic</text>
      <text x="28" y="253.5" class="mono cap-3" font-size="9.5" fill="{t["ink_sub"]}">03  agent.orchestrator ·  codex / dsh / mcp</text>
    </g>
    <rect x="0" y="0" width="{vw}" height="{vh}" rx="14" fill="none" stroke="{t["border_strong"]}" stroke-width="1"/>
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# Plate 2: Research Domains & Toolkit Architecture (920 x 256)
# ---------------------------------------------------------------------------

def render_domains(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"

    # Left panel: 2x2 specimen sheet (x=1, w=510, h=254)
    domains = [
        (
            26, 66, "emerald", "Forest Multimodal", "森林多模态数据",
            "多源林地感知、特征融合与表征",
            '<path d="M18 9 L25 19 L11 19 Z" fill="none" stroke="{c}" stroke-width="1.5" stroke-linejoin="round"/>'
            '<path d="M18 15 L26 25 L10 25 Z" fill="none" stroke="{c}" stroke-width="1.5" stroke-linejoin="round"/>'
            '<line x1="18" y1="25" x2="18" y2="28" stroke="{c}" stroke-width="1.5" stroke-linecap="round"/>'
        ),
        (
            274, 66, "slate_teal", "Weather Synthesis", "天气图像生成",
            "极端降雨合成与本征空间编辑",
            '<path d="M11 18a5.5 5.5 0 0 1 10.6-1.8A4 4 0 0 1 26 20H11.5A3.5 3.5 0 0 1 11 18Z" fill="none" stroke="{c}" stroke-width="1.45" stroke-linejoin="round"/>'
            '<path d="M14 23l-1.3 4M19 23l-1.3 4M24 23l-1.3 4" stroke="{c}" stroke-width="1.45" stroke-linecap="round"/>'
        ),
        (
            26, 158, "amber", "Deep Learning & CV", "深度学习与视觉",
            "可控视觉生成、复现实验与评测",
            '<rect x="10" y="10" width="16" height="16" rx="3.5" fill="none" stroke="{c}" stroke-width="1.45"/>'
            '<circle cx="18" cy="18" r="3.4" fill="none" stroke="{c}" stroke-width="1.45"/>'
            '<path d="M18 10v2.5M18 23.5V26M10 18h2.5M23.5 18H26" stroke="{c}" stroke-width="1.2" stroke-linecap="round"/>'
        ),
        (
            274, 158, "terracotta", "AI Agent Systems", "智能体协作与工具",
            "多执行器编排、MCP 与效率工具",
            '<circle cx="12.5" cy="18" r="2.7" fill="none" stroke="{c}" stroke-width="1.45"/>'
            '<circle cx="23.5" cy="13" r="2.5" fill="none" stroke="{c}" stroke-width="1.45"/>'
            '<circle cx="23.5" cy="23" r="2.5" fill="none" stroke="{c}" stroke-width="1.45"/>'
            '<path d="M15 16.9l6-2.8M15 19.1l6 2.8" stroke="{c}" stroke-width="1.35" stroke-linecap="round"/>'
        ),
    ]

    dom_els = []
    for dx, dy, acc, title_en, title_zh, desc, icon_tpl in domains:
        col = t[acc]
        soft = t[f"{acc}_soft"]
        line_c = t[f"{acc}_line"]
        icon_markup = icon_tpl.format(c=col)
        dom_els.append(
            f'  <g transform="translate({dx}, {dy})">\n'
            f'    <rect x="0" y="0" width="36" height="36" rx="10" fill="{soft}" stroke="{line_c}" stroke-width="1"/>\n'
            f'    {icon_markup}\n'
            f'    <text x="48" y="15" class="sans" font-size="13.2" font-weight="600" fill="{t["ink"]}">{esc(title_en)}</text>\n'
            f'    <text x="48" y="32" class="sans" font-size="11.2" font-weight="500" fill="{col}">{esc(title_zh)}</text>\n'
            f'    <text x="0" y="57" class="sans" font-size="11.3" fill="{t["ink_muted"]}">{esc(desc)}</text>\n'
            f'  </g>'
        )

    # Right panel: Layered toolkit matrix (x=527, w=392, inner span 553..893 = 340px exact)
    layers = [
        (
            "LANGUAGES", 64,
            [
                ("Python", t["emerald"], 68),
                ("TypeScript", t["slate_teal"], 86),
                ("JavaScript", t["amber"], 84),
                ("Shell / PS1", t["ink_muted"], 84),
            ],
        ),
        (
            "AGENT & RUNTIME", 118,
            [
                ("MCP Apps", t["terracotta"], 84),
                ("Codex CLI", t["terracotta"], 82),
                ("DSH Plugin", t["slate_teal"], 88),
                ("Node.js", t["emerald"], 68),
            ],
        ),
        (
            "VISION & WORKFLOW", 172,
            [
                ("Deep Learning", t["emerald"], 100),
                ("CUDA / CV", t["slate_teal"], 80),
                ("Git & Actions", t["amber"], 94),
                ("SVG", t["terracotta"], 48),
            ],
        ),
    ]

    pill_els = []
    for layer_label, ly, items in layers:
        pill_els.append(
            f'  <text x="553" y="{ly}" class="mono" font-size="8.8" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">{esc(layer_label)}</text>'
        )
        px = 553
        py = ly + 9
        for name, dot_col, pw in items:
            pill_els.append(
                f'  <rect x="{px}" y="{py}" width="{pw}" height="25" rx="7" fill="{t["inset"]}" stroke="{t["border_soft"]}" stroke-width="1"/>\n'
                f'  <circle cx="{px + 10}" cy="{py + 12.5}" r="2.6" fill="{dot_col}"/>\n'
                f'  <text x="{px + 18}" y="{py + 16.1}" class="sans" font-size="10.7" font-weight="500" fill="{t["ink_sub"]}">{esc(name)}</text>'
            )
            px += pw + 6

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="256" viewBox="0 0 920 256" role="img" aria-label="Research Domains and Engineering Toolkit">
  <defs>
    <linearGradient id="d-bg-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <style>
      {FONT_CSS}
      @keyframes waveShift {{
        from {{ stroke-dashoffset: 28; }}
        to {{ stroke-dashoffset: 0; }}
      }}
      .sig-line {{ animation: waveShift 2.8s linear infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .sig-line {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Left Panel: Research & Focus -->
  <rect x="1" y="1" width="510" height="254" rx="18" fill="url(#d-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="20" y1="2" x2="492" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.24" if dark else "0.7"}"/>
  <circle cx="29" cy="27" r="3" fill="{t["emerald"]}"/>
  <text x="40" y="30.5" class="mono" font-size="10.2" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">01 / RESEARCH &amp; FOCUS · 研究与关注方向</text>
  <line x1="26" y1="45" x2="486" y2="45" stroke="{t["border_soft"]}" stroke-width="1"/>

  <!-- Internal specimen cross dividers -->
  <line x1="256" y1="59" x2="256" y2="232" stroke="{t["border_soft"]}" stroke-width="1" stroke-dasharray="2 4"/>
  <line x1="26" y1="142" x2="486" y2="142" stroke="{t["border_soft"]}" stroke-width="1" stroke-dasharray="2 4"/>

{chr(10).join(dom_els)}

  <!-- Right Panel: Layered Toolkit -->
  <rect x="527" y="1" width="392" height="254" rx="18" fill="url(#d-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="546" y1="2" x2="900" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.24" if dark else "0.7"}"/>
  <circle cx="555" cy="27" r="3" fill="{t["terracotta"]}"/>
  <text x="566" y="30.5" class="mono" font-size="10.2" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">02 / TOOLKIT · 技术栈与工具</text>
  <line x1="553" y1="45" x2="893" y2="45" stroke="{t["border_soft"]}" stroke-width="1"/>

{chr(10).join(pill_els)}

  <!-- Bottom loop strip: Research <-> Engineering -->
  <line x1="553" y1="220" x2="893" y2="220" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="553" y="238" class="mono" font-size="9.2" letter-spacing="0.06em" fill="{t["ink_muted"]}">RESEARCH</text>
  <line x1="616" y1="234.5" x2="710" y2="234.5" stroke="{t["emerald"]}" stroke-width="1.2" stroke-dasharray="4 3" class="sig-line"/>
  <circle cx="663" cy="234.5" r="2.6" fill="{t["terracotta"]}"/>
  <text x="720" y="238" class="mono" font-size="9.2" letter-spacing="0.06em" fill="{t["ink_muted"]}">OPEN SOURCE</text>
  <text x="893" y="238" text-anchor="end" class="mono" font-size="9.2" fill="{t["ink_faint"]}">SHIPPED</text>
</svg>
"""


# ---------------------------------------------------------------------------
# Plate 3: Flagship Live Product Stage (920 x 296)
# ---------------------------------------------------------------------------

def render_flagship(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    fg = data["flagship"]

    tag = esc(fg["latest_tag"])
    stars = fmt_int(fg["stars"])
    forks = fmt_int(fg["forks"])
    releases = fmt_int(fg["releases"]) if fg["releases"] else "—"
    lic = esc(fg["license"])

    # 4 concise specs (2x2)
    specs = [
        (36, 162, t["terracotta"], "Codex CLI & DSH", "双执行器并发调度"),
        (258, 162, t["slate_teal"], "0.8s Live Sync", "只读同步 · 零额外额度"),
        (36, 198, t["emerald"], "Mid-Turn Steer", "运行中插队与多轮续跑"),
        (258, 198, t["amber"], "Zero CDP Patch", "原生 MCP App · 不改 ASAR"),
    ]
    spec_els = []
    for sx, sy, scol, stitle, ssub in specs:
        spec_els.append(
            f'  <rect x="{sx}" y="{sy - 8}" width="3" height="22" rx="1.5" fill="{scol}"/>\n'
            f'  <text x="{sx + 11}" y="{sy + 2}" class="sans" font-size="11.6" font-weight="600" fill="{t["ink"]}">{esc(stitle)}</text>\n'
            f'  <text x="{sx + 11}" y="{sy + 16.5}" class="sans" font-size="10.4" fill="{t["ink_muted"]}">{esc(ssub)}</text>'
        )

    # Bottom dynamic metric bar cells
    stat_items = [
        ("STARS", stars, t["amber"]),
        ("FORKS", forks, t["slate_teal"]),
        ("RELEASES", releases, t["terracotta"]),
        ("STACK", "Py / TS", t["emerald"]),
    ]
    stat_els = []
    bar_x = 36
    cell_w = 109
    for idx, (lbl, val, col) in enumerate(stat_items):
        cx = bar_x + idx * cell_w
        if idx > 0:
            stat_els.append(
                f'  <line x1="{cx}" y1="236" x2="{cx}" y2="262" stroke="{t["border_soft"]}" stroke-width="1"/>'
            )
        stat_els.append(
            f'  <circle cx="{cx + 14}" cy="244" r="2.7" fill="{col}"/>\n'
            f'  <text x="{cx + 23}" y="248.5" class="mono" font-size="14" font-weight="700" fill="{t["ink"]}">{esc(val)}</text>\n'
            f'  <text x="{cx + 14}" y="263" class="mono" font-size="8.2" letter-spacing="0.08em" fill="{t["ink_muted"]}">{lbl}</text>'
        )

    # Dynamic tag & license pills anchored right-flush to KPI bar right edge (x=472)
    tag_w = max(54, len(fg["latest_tag"]) * 6.8 + 18)
    lic_w = max(40, len(fg["license"]) * 6.5 + 18)
    lic_x = 472 - lic_w
    tag_x = lic_x - 6 - tag_w

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="296" viewBox="0 0 920 296" role="img" aria-label="Featured Project: antigravity-codex-monitor ({tag}, {stars} stars, {forks} forks)">
  <defs>
    <linearGradient id="f-bg-{s}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <radialGradient id="f-glow-{s}" cx="82%" cy="22%" r="48%">
      <stop offset="0%" stop-color="{t["terracotta"]}" stop-opacity="{"0.11" if dark else "0.06"}"/>
      <stop offset="100%" stop-color="{t["terracotta"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="f-prog-c-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["terracotta"]}"/>
      <stop offset="100%" stop-color="{t["amber"]}"/>
    </linearGradient>
    <linearGradient id="f-prog-d-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["slate_teal"]}"/>
      <stop offset="100%" stop-color="{t["emerald"]}"/>
    </linearGradient>
    <linearGradient id="f-gloss-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="f-clip-{s}">
      <rect x="1" y="1" width="918" height="294" rx="18"/>
    </clipPath>
    <clipPath id="f-bar-clip-{s}">
      <rect x="16" y="49" width="350" height="6" rx="3"/>
    </clipPath>
    <clipPath id="f-pane-clip-{s}">
      <rect x="0" y="0" width="382" height="244" rx="13"/>
    </clipPath>
    <style>
      {FONT_CSS}
      @keyframes barSweep {{
        0% {{ transform: translateX(-90px); }}
        100% {{ transform: translateX(380px); }}
      }}
      @keyframes liveDot {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.3; }}
      }}
      @keyframes cursor {{
        0%, 49% {{ opacity: 0.9; }}
        50%, 100% {{ opacity: 0; }}
      }}
      @keyframes eqBar {{
        0%, 100% {{ transform: scaleY(0.35); }}
        50% {{ transform: scaleY(1); }}
      }}
      @keyframes rowGlow {{
        0%, 100% {{ opacity: 0.65; }}
        50% {{ opacity: 1; }}
      }}
      .bar-sweep {{ animation: barSweep 2.9s ease-in-out infinite; }}
      .live-dot {{ animation: liveDot 1.9s ease-in-out infinite; }}
      .cursor-blink {{ animation: cursor 1.1s steps(1) infinite; }}
      .eq {{ transform-box: fill-box; transform-origin: bottom; animation: eqBar 1.4s ease-in-out infinite; }}
      .row-pulse {{ animation: rowGlow 3.2s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .bar-sweep, .live-dot, .cursor-blink, .eq, .row-pulse {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#f-clip-{s})">
    <rect x="0" y="0" width="920" height="296" fill="url(#f-bg-{s})"/>
    <rect x="0" y="0" width="920" height="296" fill="url(#f-glow-{s})"/>
  </g>
  <rect x="1" y="1" width="918" height="294" rx="18" fill="none" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="20" y1="2" x2="900" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.26" if dark else "0.72"}"/>

  <!-- Left column: Flagship identity & dynamic stats -->
  <rect x="36" y="27" width="8" height="8" rx="2" fill="{t["terracotta"]}"/>
  <text x="51" y="34.5" class="mono" font-size="10" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">FLAGSHIP WORK · 代表开源作品</text>

  <!-- Release & License pills (right-flush with KPI bar at x=472) -->
  <rect x="{tag_x:.1f}" y="21" width="{tag_w:.1f}" height="20" rx="10" fill="{t["terracotta_soft"]}" stroke="{t["terracotta_line"]}" stroke-width="1"/>
  <text x="{tag_x + tag_w / 2:.1f}" y="34.3" text-anchor="middle" class="mono" font-size="9.3" font-weight="700" fill="{t["terracotta"]}">{tag}</text>
  <rect x="{lic_x:.1f}" y="21" width="{lic_w:.1f}" height="20" rx="10" fill="{t["inset"]}" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="{lic_x + lic_w / 2:.1f}" y="34.3" text-anchor="middle" class="mono" font-size="8.9" font-weight="600" fill="{t["ink_muted"]}">{lic}</text>

  <text x="36" y="76" class="sans" font-size="25.5" font-weight="700" letter-spacing="-0.02em" fill="{t["ink"]}">antigravity-codex-monitor</text>

  <text x="36" y="103" class="sans" font-size="12.5" fill="{t["ink_sub"]}">Native MCP App side-pane for dispatching, steering &amp; monitoring</text>
  <text x="36" y="121" class="sans" font-size="12.5" fill="{t["ink_sub"]}">Codex CLI and DeepSeek Harness in Google Antigravity.</text>
  <text x="36" y="140" class="sans" font-size="11.4" fill="{t["ink_muted"]}">原生右侧栏调度监控面板：双执行器并发派单、实时红绿 Diff 与面板内交互。</text>

{chr(10).join(spec_els)}

  <!-- Dynamic KPI bar -->
  <rect x="36" y="226" width="436" height="46" rx="11" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="1"/>
{chr(10).join(stat_els)}

  <!-- Right column: Animated Vector Mockup of Monitor Side-Pane -->
  <g transform="translate(504, 26)">
    <g clip-path="url(#f-pane-clip-{s})">
      <rect x="0" y="0" width="382" height="244" fill="{t["ui_bg"]}"/>

      <!-- Pane top header bar -->
      <rect x="0" y="0" width="382" height="38" fill="{t["ui_bar"]}"/>
      <line x1="0" y1="38" x2="382" y2="38" stroke="{t["ui_stroke"]}" stroke-width="1"/>
      <circle cx="16" cy="19" r="3.4" fill="{t["terracotta"]}" opacity="0.8"/>
      <circle cx="28" cy="19" r="3.4" fill="{t["amber"]}" opacity="0.8"/>
      <circle cx="40" cy="19" r="3.4" fill="{t["emerald"]}" opacity="0.8"/>
      <text x="54" y="22.5" class="mono" font-size="9.4" font-weight="600" fill="{t["ink_sub"]}">monitor.app</text>
      <text x="128" y="22.5" class="mono" font-size="8.4" fill="{t["ink_faint"]}">{tag}</text>

      <!-- Dual executor switcher pills -->
      <rect x="242" y="9" width="60" height="20" rx="6" fill="{t["terracotta_soft"]}" stroke="{t["terracotta_line"]}" stroke-width="1"/>
      <circle cx="253" cy="19" r="2.4" fill="{t["terracotta"]}"/>
      <text x="260" y="22.3" class="mono" font-size="8.8" font-weight="700" fill="{t["terracotta"]}">Codex</text>

      <rect x="308" y="9" width="58" height="20" rx="6" fill="{t["slate_teal_soft"]}" stroke="{t["slate_teal_line"]}" stroke-width="1"/>
      <circle cx="319" cy="19" r="2.4" fill="{t["slate_teal"]}"/>
      <text x="326" y="22.3" class="mono" font-size="8.8" font-weight="700" fill="{t["slate_teal"]}">DSH</text>

      <!-- Sticky signature progress bar -->
      <rect x="16" y="49" width="350" height="6" rx="3" fill="{t["inset_deep"]}"/>
      <g clip-path="url(#f-bar-clip-{s})">
        <rect x="16" y="49" width="262" height="6" rx="3" fill="url(#f-prog-c-{s})"/>
        <rect x="16" y="49" width="84" height="6" fill="url(#f-gloss-{s})" class="bar-sweep"/>
      </g>

      <!-- Primary active dispatch card -->
      <rect x="16" y="65" width="350" height="94" rx="9" fill="{t["ui_card"]}" stroke="{t["ui_stroke"]}" stroke-width="1"/>
      <rect x="16" y="65" width="3.2" height="94" rx="1.6" fill="{t["terracotta"]}"/>

      <text x="29" y="83" class="mono" font-size="9.2" font-weight="700" fill="{t["ink"]}">dispatch-042</text>
      <rect x="108" y="72.5" width="38" height="14" rx="4" fill="{t["inset"]}"/>
      <text x="127" y="82.2" text-anchor="middle" class="mono" font-size="7.8" fill="{t["ink_muted"]}">write</text>
      <rect x="150" y="72.5" width="34" height="14" rx="4" fill="{t["inset"]}"/>
      <text x="167" y="82.2" text-anchor="middle" class="mono" font-size="7.8" fill="{t["ink_muted"]}">high</text>

      <circle cx="305" cy="79.5" r="2.6" fill="{t["emerald"]}" class="live-dot"/>
      <text x="312" y="82.5" class="mono" font-size="8.1" font-weight="700" letter-spacing="0.05em" fill="{t["emerald"]}">RUNNING</text>

      <line x1="28" y1="92" x2="354" y2="92" stroke="{t["border_soft"]}" stroke-width="0.9"/>

      <!-- Command & live diff lines -->
      <g class="mono" font-size="8.7">
        <text x="29" y="109" fill="{t["ink_muted"]}">$</text>
        <text x="39" y="109" fill="{t["ink_sub"]}">pytest tests/test_dispatch.py -q</text>
        <rect x="297" y="99" width="56" height="14" rx="4" fill="{t["ui_diff_add_bg"]}"/>
        <text x="325" y="108.8" text-anchor="middle" font-size="7.7" font-weight="700" fill="{t["emerald"]}">PASS</text>

        <text x="29" y="128" fill="{t["terracotta"]}">~</text>
        <text x="39" y="128" fill="{t["ink_sub"]}">plugin/mcp_server.py</text>
        <rect x="285" y="118.5" width="32" height="13" rx="3.5" fill="{t["ui_diff_add_bg"]}"/>
        <text x="301" y="127.8" text-anchor="middle" font-size="7.6" font-weight="600" fill="{t["emerald"]}">+48</text>
        <rect x="321" y="118.5" width="32" height="13" rx="3.5" fill="{t["ui_diff_del_bg"]}"/>
        <text x="337" y="127.8" text-anchor="middle" font-size="7.6" font-weight="600" fill="{t["terracotta"]}">-12</text>

        <g class="row-pulse">
          <text x="29" y="147" fill="{t["slate_teal"]}">~</text>
          <text x="39" y="147" fill="{t["ink_sub"]}">ui-src/monitor_pane.ts</text>
          <rect x="285" y="137.5" width="32" height="13" rx="3.5" fill="{t["ui_diff_add_bg"]}"/>
          <text x="301" y="146.8" text-anchor="middle" font-size="7.6" font-weight="600" fill="{t["emerald"]}">+21</text>
          <rect x="321" y="137.5" width="32" height="13" rx="3.5" fill="{t["ui_diff_del_bg"]}"/>
          <text x="337" y="146.8" text-anchor="middle" font-size="7.6" font-weight="600" fill="{t["terracotta"]}">-4</text>
        </g>
      </g>

      <!-- Secondary DSH concurrent bar -->
      <rect x="16" y="168" width="350" height="31" rx="8" fill="{t["ui_card"]}" stroke="{t["ui_stroke"]}" stroke-width="1"/>
      <rect x="16" y="168" width="3.2" height="31" rx="1.6" fill="{t["slate_teal"]}"/>
      <text x="29" y="181" class="mono" font-size="8.4" font-weight="700" fill="{t["slate_teal"]}">DSH · event-driven follow-up</text>
      <rect x="29" y="187" width="142" height="3.5" rx="1.75" fill="{t["inset_deep"]}"/>
      <rect x="29" y="187" width="96" height="3.5" rx="1.75" fill="url(#f-prog-d-{s})"/>

      <!-- Micro telemetry equalizer bars -->
      <g fill="{t["slate_teal"]}" opacity="0.82">
        <rect x="328" y="177" width="2.6" height="12" rx="1" class="eq" style="animation-delay:0.0s"/>
        <rect x="333" y="177" width="2.6" height="12" rx="1" class="eq" style="animation-delay:0.25s"/>
        <rect x="338" y="177" width="2.6" height="12" rx="1" class="eq" style="animation-delay:0.5s"/>
        <rect x="343" y="177" width="2.6" height="12" rx="1" class="eq" style="animation-delay:0.15s"/>
        <rect x="348" y="177" width="2.6" height="12" rx="1" class="eq" style="animation-delay:0.4s"/>
      </g>
      <text x="320" y="186.5" text-anchor="end" class="mono" font-size="7.6" fill="{t["ink_muted"]}">0.8s sync</text>

      <!-- Mid-turn steer composer footer -->
      <rect x="16" y="207" width="350" height="26" rx="7" fill="{t["inset"]}" stroke="{t["border_soft"]}" stroke-width="1"/>
      <text x="27" y="223.2" class="mono" font-size="8.5" fill="{t["ink_muted"]}">Steer mid-turn instruction</text>
      <rect x="172" y="214" width="1.4" height="12" fill="{t["terracotta"]}" class="cursor-blink"/>
      <rect x="313" y="211" width="48" height="18" rx="5" fill="{t["terracotta"]}"/>
      <text x="337" y="223" text-anchor="middle" class="mono" font-size="7.9" font-weight="700" fill="#FFFFFF">OPEN ↗</text>
    </g>
    <rect x="0" y="0" width="382" height="244" rx="13" fill="none" stroke="{t["border_strong"]}" stroke-width="1"/>
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# Plate 4: Companion & Research Works (920 x 176)
# ---------------------------------------------------------------------------

def render_works(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    items = data["companions"]
    spec_by_name = {sp["name"]: sp for sp in COMPANION_REPOS}

    cards = []
    cw = 296
    gap = 15
    for idx, item in enumerate(items):
        spec = spec_by_name.get(item["name"], {})
        summary_en = spec.get("summary_en", item.get("summary_en", ""))
        summary_zh = spec.get("summary_zh", item.get("summary_zh", ""))
        x = 1 + idx * (cw + gap)
        acc = item["accent"]
        col = t[acc]
        soft = t[f"{acc}_soft"]
        line_c = t[f"{acc}_line"]
        lang_col = t["langs"].get(item["language"], t["langs"]["Other"])

        kind = esc(item["kind"])
        kw = max(62, len(item["kind"]) * 6.0 + 18)
        tag = esc(item["tag"])
        tw = max(44, len(item["tag"]) * 6.1 + 14)

        name = esc(item["name"])
        meta_right = f"★ {item['stars']}" if item["stars"] > 0 else f"upd {item['pushed_at']}"

        cards.append(
            f'  <g transform="translate({x}, 1)">\n'
            f'    <rect x="0" y="0" width="{cw}" height="174" rx="16" fill="url(#w-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>\n'
            f'    <line x1="18" y1="1" x2="{cw - 18}" y2="1" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.24" if dark else "0.7"}"/>\n'
            f'    <rect x="0" y="20" width="3" height="26" rx="1.5" fill="{col}"/>\n'
            f'    <rect x="20" y="20" width="{kw:.0f}" height="20" rx="6" fill="{soft}" stroke="{line_c}" stroke-width="0.9"/>\n'
            f'    <text x="{20 + kw / 2:.1f}" y="33" text-anchor="middle" class="mono" font-size="8.2" font-weight="700" letter-spacing="0.06em" fill="{col}">{kind}</text>\n'
            f'    <rect x="{cw - 20 - tw:.0f}" y="20" width="{tw:.0f}" height="20" rx="6" fill="{t["inset"]}" stroke="{t["border_soft"]}" stroke-width="0.9"/>\n'
            f'    <text x="{cw - 20 - tw / 2:.1f}" y="33" text-anchor="middle" class="mono" font-size="8.2" font-weight="600" fill="{t["ink_muted"]}">{tag}</text>\n'
            f'    <text x="20" y="70" class="sans" font-size="14.5" font-weight="700" fill="{t["ink"]}">{name}</text>\n'
            f'    <text x="20" y="95" class="sans" font-size="10.9" fill="{t["ink_sub"]}">{esc(summary_en)}</text>\n'
            f'    <text x="20" y="116" class="sans" font-size="10.8" fill="{t["ink_muted"]}">{esc(summary_zh)}</text>\n'
            f'    <line x1="20" y1="138" x2="{cw - 20}" y2="138" stroke="{t["border_soft"]}" stroke-width="1"/>\n'
            f'    <circle cx="25" cy="155" r="3.4" fill="{lang_col}"/>\n'
            f'    <text x="34" y="158.6" class="sans" font-size="10.8" font-weight="500" fill="{t["ink_sub"]}">{esc(item["language"])}</text>\n'
            f'    <text x="{cw - 20}" y="158.6" text-anchor="end" class="mono" font-size="9.6" fill="{t["ink_muted"]}">{esc(meta_right)}  ↗</text>\n'
            f'  </g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="176" viewBox="0 0 920 176" role="img" aria-label="Selected companion tool and weather synthesis research patches">
  <defs>
    <linearGradient id="w-bg-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <style>
      {FONT_CSS}
    </style>
  </defs>
{chr(10).join(cards)}
</svg>
"""


# ---------------------------------------------------------------------------
# Plate 5: Live Telemetry & Language Spectrum (920 x 236)
# ---------------------------------------------------------------------------

def render_metrics(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    m = data["metrics"]

    # 3x2 telemetry grid in left panel (x=1..511, width=510)
    commits_val = fmt_int(m["commits"]) if m["commits"] is not None else "—"
    prs_val = fmt_int(m["prs"]) if m["prs"] is not None else "—"
    kpi_specs = [
        ("STARS · 获赞", fmt_int(m["stars"]), "original repos", t["amber"]),
        ("CONTRIBUTIONS", fmt_int(m["contributions_total"]), "past 53 weeks", t["emerald"]),
        ("COMMITS · 提交", commits_val, "public activity", t["slate_teal"]),
        ("PULL REQUESTS", prs_val, "opened / merged", t["terracotta"]),
        ("FORKS · 复刻", fmt_int(m["forks"]), "original repos", t["slate_teal"]),
        ("PUBLIC REPOS", fmt_int(m["public_repos"]), f"{m['own_repos']} own · {m['fork_repos']} forks", t["emerald"]),
    ]

    kpi_els = []
    cw, ch = 146, 61
    gx, gy = 11, 9
    start_x, start_y = 25, 58
    for i, (label, val, sub, acc) in enumerate(kpi_specs):
        col_i = i % 3
        row_i = i // 3
        x = start_x + col_i * (cw + gx)
        y = start_y + row_i * (ch + gy)
        kpi_els.append(
            f'  <rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="11" fill="{t["panel"]}" stroke="{t["border_soft"]}" stroke-width="1"/>\n'
            f'  <circle cx="{x + 13}" cy="{y + 14}" r="2.8" fill="{acc}"/>\n'
            f'  <text x="{x + 22}" y="{y + 17}" class="mono" font-size="8.2" font-weight="600" letter-spacing="0.06em" fill="{t["ink_muted"]}">{esc(label)}</text>\n'
            f'  <text x="{x + 13}" y="{y + 41}" class="mono" font-size="21.5" font-weight="700" fill="{t["ink"]}">{esc(val)}</text>\n'
            f'  <text x="{x + 13}" y="{y + 54}" class="sans" font-size="9.3" fill="{t["ink_faint"]}">{esc(sub)}</text>'
        )

    streak_txt = (
        f"Streak: {m['current_streak']}d"
        if m["current_streak"] > 0
        else f"Best streak: {m['longest_streak']}d"
    )
    footer_left = f"{streak_txt}  ·  Peak: {m['peak_count']}/day  ·  Followers: {m['followers']}"

    # Right panel: Code Spectrum (x=527..919, width=392)
    total_bytes = int(data["languages"]["total_bytes"])
    raw_items = data["languages"]["items"]
    display_langs: list[tuple[str, float]] = []
    if total_bytes > 0 and raw_items:
        if len(raw_items) <= 5:
            display_langs = [(it["name"], it["bytes"] * 100.0 / total_bytes) for it in raw_items]
        else:
            top4 = raw_items[:4]
            rest = sum(it["bytes"] for it in raw_items[4:])
            display_langs = [(it["name"], it["bytes"] * 100.0 / total_bytes) for it in top4]
            display_langs.append(("Other", rest * 100.0 / total_bytes))
    else:
        display_langs = [("Python", 100.0)]

    # Top stacked spectrum bar
    bx, by, bw, bh = 553, 60, 340.0, 11
    seg_gap = 2.0
    usable_w = bw - seg_gap * max(0, len(display_langs) - 1)
    cursor = bx
    segs = []
    for idx, (lname, pct) in enumerate(display_langs):
        lcol = t["langs"].get(lname, t["langs"]["Other"])
        sw = (bx + bw - cursor) if idx == len(display_langs) - 1 else max(4.0, usable_w * pct / 100.0)
        segs.append(f'    <rect x="{cursor:.2f}" y="{by}" width="{sw:.2f}" height="{bh}" fill="{lcol}"/>')
        cursor += sw + seg_gap

    # 5 ranked horizontal rows with micro-bars
    rows = []
    row_start_y = 95
    row_step = 22.5
    track_x = 670
    track_w = 166.0
    for idx, (lname, pct) in enumerate(display_langs[:5]):
        ry = row_start_y + idx * row_step
        lcol = t["langs"].get(lname, t["langs"]["Other"])
        fill_w = max(3.5, track_w * min(100.0, pct) / 100.0)
        rows.append(
            f'  <circle cx="558" cy="{ry - 3.6:.1f}" r="3.4" fill="{lcol}"/>\n'
            f'  <text x="568" y="{ry:.1f}" class="sans" font-size="11.5" font-weight="500" fill="{t["ink_sub"]}">{esc(lname)}</text>\n'
            f'  <rect x="{track_x}" y="{ry - 6.8:.1f}" width="{track_w:.0f}" height="6" rx="3" fill="{t["inset_deep"]}"/>\n'
            f'  <rect x="{track_x}" y="{ry - 6.8:.1f}" width="{fill_w:.1f}" height="6" rx="3" fill="{lcol}"/>\n'
            f'  <text x="893" y="{ry:.1f}" text-anchor="end" class="mono" font-size="10.8" font-weight="600" fill="{t["ink_muted"]}">{pct:.1f}%</text>'
        )

    vol_txt = f"{fmt_bytes(total_bytes)} across original public repos" if total_bytes > 0 else "Original public repos"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="236" viewBox="0 0 920 236" role="img" aria-label="GitHub Telemetry and Language Breakdown for {esc(data["username"])}">
  <defs>
    <linearGradient id="m-bg-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <linearGradient id="m-sheen-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="m-bar-clip-{s}">
      <rect x="{bx}" y="{by}" width="{int(bw)}" height="{bh}" rx="5.5"/>
    </clipPath>
    <style>
      {FONT_CSS}
      @keyframes specSheen {{
        0% {{ transform: translateX(-90px); opacity: 0; }}
        15% {{ opacity: 1; }}
        45% {{ transform: translateX(370px); opacity: 0; }}
        100% {{ transform: translateX(370px); opacity: 0; }}
      }}
      .spec-sheen {{ animation: specSheen 8s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .spec-sheen {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Left Panel: GitHub Telemetry -->
  <rect x="1" y="1" width="510" height="234" rx="18" fill="url(#m-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="20" y1="2" x2="492" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.24" if dark else "0.7"}"/>
  <circle cx="29" cy="27" r="3" fill="{t["amber"]}"/>
  <text x="40" y="30.5" class="mono" font-size="10.2" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">03 / GITHUB TELEMETRY · 开源数据</text>
  <text x="486" y="30.5" text-anchor="end" class="mono" font-size="9" fill="{t["ink_faint"]}">SYNC {esc(data["synced_date"])}</text>
  <line x1="25" y1="45" x2="486" y2="45" stroke="{t["border_soft"]}" stroke-width="1"/>

{chr(10).join(kpi_els)}

  <line x1="25" y1="201" x2="486" y2="201" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="25" y="218" class="mono" font-size="9.5" fill="{t["ink_muted"]}">{esc(footer_left)}</text>

  <!-- Right Panel: Language Spectrum -->
  <rect x="527" y="1" width="392" height="234" rx="18" fill="url(#m-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="546" y1="2" x2="900" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.24" if dark else "0.7"}"/>
  <circle cx="555" cy="27" r="3" fill="{t["slate_teal"]}"/>
  <text x="566" y="30.5" class="mono" font-size="10.2" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">04 / CODE SPECTRUM · 语言分布</text>
  <line x1="553" y1="45" x2="893" y2="45" stroke="{t["border_soft"]}" stroke-width="1"/>

  <rect x="{bx}" y="{by}" width="{int(bw)}" height="{bh}" rx="5.5" fill="{t["inset_deep"]}"/>
  <g clip-path="url(#m-bar-clip-{s})">
{chr(10).join(segs)}
    <rect x="{bx}" y="{by}" width="76" height="{bh}" fill="url(#m-sheen-{s})" class="spec-sheen"/>
  </g>

{chr(10).join(rows)}

  <line x1="553" y1="201" x2="893" y2="201" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="553" y="218" class="mono" font-size="9.5" fill="{t["ink_muted"]}">{esc(vol_txt)}</text>
</svg>
"""


# ---------------------------------------------------------------------------
# Plate 6: Original Contribution Topography — "Canopy Pulse & Rain Sweep"
# (920 x 296)
# ---------------------------------------------------------------------------

def render_canopy_activity(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    m = data["metrics"]
    weeks = data["calendar_weeks"][-53:]
    n_weeks = len(weeks)

    grid_x = 50.0
    grid_y = 142.0
    cell = 12.2
    gap = 3.6
    pitch = cell + gap
    grid_w = max(1, n_weeks) * pitch - gap  # 53 * 15.8 - 3.6 = 833.8 -> right=883.8
    grid_right = grid_x + grid_w

    # Upper skyline zone: y = 56..118 (height = 62)
    sky_top = 60.0
    sky_base = 118.0
    sky_h = sky_base - sky_top

    weekly_sums = [sum(d["count"] for d in w) for w in weeks]
    max_week = max(weekly_sums) if weekly_sums else 1
    max_week = max(max_week, 1)

    ridge_pts: list[tuple[float, float]] = []
    echo_pts: list[tuple[float, float]] = []
    spire_els: list[str] = []

    for wi, wsum in enumerate(weekly_sums):
        cx = grid_x + wi * pitch + cell * 0.5
        # Subtle baseline terrain ripple so quiet stretches still feel organic like misty foothills
        foothill = 2.6 + math.sin(wi * 0.34 + 0.8) * 1.4 + math.cos(wi * 0.67) * 0.8
        # Square-root scale makes both early small bursts and intense shipping weeks readable
        norm = math.sqrt(wsum / max_week) if wsum > 0 else 0.0
        elev = foothill + norm * (sky_h - 10.0)
        py = sky_base - elev
        ridge_pts.append((cx, py))
        echo_pts.append((cx, sky_base - (foothill * 1.5 + norm * (sky_h - 20.0) * 0.62)))

        if wsum > 0:
            spire_h = 6.5 + norm * 14.0
            spire_w = 5.2 + norm * 4.4
            scol = t["terracotta"] if wsum >= max_week * 0.65 else t["emerald"]
            spire_els.append(
                f'    <path d="M{cx:.1f},{py - spire_h:.1f} '
                f'L{cx + spire_w * 0.5:.1f},{py + 1.0:.1f} '
                f'L{cx - spire_w * 0.5:.1f},{py + 1.0:.1f} Z" '
                f'fill="{scol}" opacity="{0.52 + norm * 0.42:.2f}"/>'
            )

    ridge_line = smooth_ridge_path(ridge_pts)
    echo_line = smooth_ridge_path(echo_pts)
    ridge_area = (
        f"{ridge_line} L{ridge_pts[-1][0]:.1f},{sky_base:.1f} L{ridge_pts[0][0]:.1f},{sky_base:.1f} Z"
        if ridge_pts
        else ""
    )
    echo_area = (
        f"{echo_line} L{echo_pts[-1][0]:.1f},{sky_base:.1f} L{echo_pts[0][0]:.1f},{sky_base:.1f} Z"
        if echo_pts
        else ""
    )

    # Peak callout pill (clamped safely within canvas margins!)
    peak_svg = ""
    if m["peak_count"] > 0 and ridge_pts:
        pwi = min(max(0, m["peak_week_idx"]), len(ridge_pts) - 1)
        pkx, pky = ridge_pts[pwi]
        pdate = m["peak_date"][5:] if len(m["peak_date"]) >= 10 else m["peak_date"]
        ptext = f"PEAK {m['peak_count']}/d · {pdate}"
        pill_w = len(ptext) * 5.9 + 16
        pill_x = max(grid_x, min(grid_right - pill_w, pkx - pill_w * 0.5))
        # If peak is very close to the right edge, place pill neatly to its left with a leader line
        leader_svg = ""
        if pkx > grid_right - 74:
            pill_x = max(grid_x, pkx - pill_w - 18)
            leader_svg = (
                f'  <line x1="{pill_x + pill_w:.1f}" y1="{61.5:.1f}" x2="{pkx - 4:.1f}" y2="{pky:.1f}" '
                f'stroke="{t["terracotta"]}" stroke-width="0.9" stroke-dasharray="2 2" opacity="0.58"/>\n'
            )
        pill_y = 53.0
        peak_svg = (
            f'  <line x1="{pkx:.1f}" y1="{pky:.1f}" x2="{pkx:.1f}" y2="{sky_base:.1f}" stroke="{t["terracotta"]}" stroke-width="1" stroke-dasharray="2 2.5" opacity="0.65"/>\n'
            f'{leader_svg}'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="5.5" fill="none" stroke="{t["terracotta"]}" stroke-width="1.1" class="peak-ring"/>\n'
            f'  <circle cx="{pkx:.1f}" cy="{pky:.1f}" r="2.7" fill="{t["terracotta"]}"/>\n'
            f'  <rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w:.1f}" height="17" rx="8.5" fill="{t["terracotta_soft"]}" stroke="{t["terracotta_line"]}" stroke-width="0.9"/>\n'
            f'  <text x="{pill_x + pill_w / 2:.1f}" y="{pill_y + 11.4:.1f}" text-anchor="middle" class="mono" font-size="8.1" font-weight="700" fill="{t["terracotta"]}">{esc(ptext)}</text>'
        )

    # Month axis labels positioned from actual week dates (preventing collisions)
    month_els: list[str] = []
    last_month = ""
    last_mx = -100.0
    for wi, w in enumerate(weeks):
        if not w:
            continue
        ym = w[0]["date"][:7]
        if ym != last_month:
            mx = grid_x + wi * pitch
            if mx - last_mx >= 34.0 and mx <= grid_right - 14.0:
                m_num = int(ym[5:7])
                month_els.append(
                    f'  <text x="{mx:.1f}" y="134" class="mono" font-size="8.7" fill="{t["ink_muted"]}">{MONTH_ABBR[m_num]}</text>'
                )
                last_mx = mx
            last_month = ym

    # Weekday labels (Sunday=0 .. Saturday=6 -> show Mon, Wed, Fri)
    wd_els = []
    for row_idx, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        wy = grid_y + row_idx * pitch + cell * 0.78
        wd_els.append(
            f'  <text x="42" y="{wy:.1f}" text-anchor="end" class="mono" font-size="8.2" fill="{t["ink_faint"]}">{label}</text>'
        )

    # 53 x 7 contribution grid + synchronized pulse + active signal explorer nodes
    empty_els: list[str] = []
    active_els: list[str] = []
    active_coords: list[tuple[float, float, int]] = []
    sweep_dur = 11.0
    for wi, w in enumerate(weeks):
        cx0 = grid_x + wi * pitch
        for di, d in enumerate(w):
            # Determine vertical day slot using actual weekday (Sun=0, Mon=1..Sat=6)
            d_obj = dt.date.fromisoformat(d["date"])
            slot = (d_obj.weekday() + 1) % 7
            cy0 = grid_y + slot * pitch
            lvl = max(0, min(4, int(d["level"])))
            cnt = int(d["count"])
            fill_c = t["levels"][lvl]
            if cnt == 0:
                empty_els.append(f'<rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell}" height="{cell}" rx="2.7"/>')
            else:
                delay = (wi / max(1, n_weeks)) * sweep_dur + slot * 0.06
                active_els.append(
                    f'    <rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell}" height="{cell}" rx="2.7" '
                    f'fill="{fill_c}" class="c-active" style="animation-delay:{delay:.2f}s"/>'
                )
                active_coords.append((cx0 + cell * 0.5, cy0 + cell * 0.5, cnt))

    # Build chronological firefly trail across real active contribution days
    trail_svg = ""
    if len(active_coords) >= 2:
        pts = active_coords
        # Sample gracefully when a whole year fills up (> 42 active days)
        if len(pts) > 42:
            step = (len(pts) - 1) / 41.0
            sampled = [pts[int(round(i * step))] for i in range(42)]
            pts = sampled
        path_d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)
        # Return gracefully along top edge? Better: loop ping-pong by doubling reversed tail smoothly,
        # or keep clean single-direction fade-in/out along chronological order.
        orb_dur = max(7.5, min(14.0, len(pts) * 0.42))
        trail_svg = (
            f'  <path d="{path_d}" fill="none" stroke="{t["terracotta"]}" stroke-width="0.95" '
            f'stroke-dasharray="2 4" opacity="{"0.32" if dark else "0.26"}"/>\n'
            f'  <g class="firefly">\n'
            f'    <circle r="8.5" fill="{t["terracotta"]}" opacity="0.24"/>\n'
            f'    <circle r="3.4" fill="{t["terracotta"]}"/>\n'
            f'    <circle r="1.4" fill="#FFFFFF" opacity="0.94"/>\n'
            f'    <animateMotion dur="{orb_dur:.1f}s" repeatCount="indefinite" path="{path_d}"/>\n'
            f'    <animate attributeName="opacity" values="0;1;1;1;0" keyTimes="0;0.06;0.5;0.94;1" dur="{orb_dur:.1f}s" repeatCount="indefinite"/>\n'
            f'  </g>'
        )
    elif len(active_coords) == 1:
        ax, ay, _ = active_coords[0]
        trail_svg = f'  <circle cx="{ax:.1f}" cy="{ay:.1f}" r="3.5" fill="{t["terracotta"]}"/>'

    # Legend tiles (bottom right, anchored flush to grid_right ~ 884)
    legend_els = []
    lx0 = 773
    ly0 = 266.5
    for i, lc in enumerate(t["levels"]):
        lx = lx0 + i * 15
        st = f' stroke="{t["l0_stroke"]}" stroke-width="0.6"' if i == 0 else ""
        legend_els.append(f'  <rect x="{lx}" y="{ly0}" width="11" height="11" rx="2.5" fill="{lc}"{st}/>')

    streak_note = (
        f"Current streak {m['current_streak']}d"
        if m["current_streak"] > 0
        else f"Longest streak {m['longest_streak']}d"
    )
    summary_line = (
        f"{fmt_int(m['contributions_total'])} contributions  ·  "
        f"{m['active_days']} active days  ·  {streak_note}  ·  Auto-updated daily"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="296" viewBox="0 0 920 296" role="img" aria-label="Canopy Contribution Topography: {fmt_int(m['contributions_total'])} contributions across 53 weeks">
  <defs>
    <linearGradient id="c-bg-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <linearGradient id="c-ridge-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["emerald"]}" stop-opacity="{"0.38" if dark else "0.28"}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="c-echo-{s}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["slate_teal"]}" stop-opacity="{"0.24" if dark else "0.16"}"/>
      <stop offset="100%" stop-color="{t["slate_teal"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="c-sweep-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["scan"]}" stop-opacity="0"/>
      <stop offset="76%" stop-color="{t["scan"]}" stop-opacity="{"0.11" if dark else "0.08"}"/>
      <stop offset="100%" stop-color="{t["scan"]}" stop-opacity="{"0.30" if dark else "0.22"}"/>
    </linearGradient>
    <clipPath id="c-scan-clip-{s}">
      <rect x="{grid_x:.1f}" y="52" width="{grid_w:.1f}" height="200" rx="6"/>
    </clipPath>
    <style>
      {FONT_CSS}
      @keyframes radarSweep {{
        0% {{ transform: translateX(-70px); opacity: 0; }}
        5% {{ opacity: 1; }}
        92% {{ opacity: 1; }}
        100% {{ transform: translateX({grid_w + 18:.1f}px); opacity: 0; }}
      }}
      @keyframes cellPulse {{
        0%, 100% {{ opacity: 0.88; }}
        8% {{ opacity: 1; filter: brightness(1.18); }}
        22% {{ opacity: 0.86; filter: brightness(1); }}
      }}
      @keyframes peakRing {{
        0%, 100% {{ transform: scale(1); opacity: 0.72; }}
        50% {{ transform: scale(1.9); opacity: 0; }}
      }}
      .radar-sweep {{ animation: radarSweep {sweep_dur:.1f}s linear infinite; }}
      .c-active {{ animation: cellPulse {sweep_dur:.1f}s ease-in-out infinite; }}
      .peak-ring {{ transform-box: fill-box; transform-origin: center; animation: peakRing 2.8s ease-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .radar-sweep, .c-active, .peak-ring {{ animation: none !important; }}
        .firefly {{ display: none; }}
      }}
    </style>
  </defs>

  <rect x="1" y="1" width="918" height="294" rx="18" fill="url(#c-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="20" y1="2" x2="900" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.7" opacity="{"0.24" if dark else "0.7"}"/>

  <!-- Header -->
  <circle cx="29" cy="27" r="3" fill="{t["emerald"]}"/>
  <text x="40" y="30.5" class="mono" font-size="10.2" font-weight="600" letter-spacing="0.09em" fill="{t["ink_muted"]}">05 / CONTRIBUTION TOPOGRAPHY · 林冠贡献地形图</text>
  <text x="893" y="30.5" text-anchor="end" class="mono" font-size="9" letter-spacing="0.06em" fill="{t["ink_faint"]}">53-WEEK ELEVATION &amp; SIGNAL TRAIL</text>
  <line x1="26" y1="44" x2="893" y2="44" stroke="{t["border_soft"]}" stroke-width="1"/>

  <!-- Subtle elevation reference lines -->
  <line x1="{grid_x:.1f}" y1="74" x2="{grid_right:.1f}" y2="74" stroke="{t["border_soft"]}" stroke-width="0.8" stroke-dasharray="2 5"/>
  <line x1="{grid_x:.1f}" y1="96" x2="{grid_right:.1f}" y2="96" stroke="{t["border_soft"]}" stroke-width="0.8" stroke-dasharray="2 5"/>
  <line x1="{grid_x:.1f}" y1="{sky_base:.1f}" x2="{grid_right:.1f}" y2="{sky_base:.1f}" stroke="{t["border"]}" stroke-width="0.9"/>

  <text x="42" y="77" text-anchor="end" class="mono" font-size="7.6" fill="{t["ink_faint"]}">HIGH</text>
  <text x="42" y="119" text-anchor="end" class="mono" font-size="7.6" fill="{t["ink_faint"]}">BASE</text>

  <!-- Echo atmospheric ridge -->
  <path d="{echo_area}" fill="url(#c-echo-{s})"/>
  <path d="{echo_line}" fill="none" stroke="{t["slate_teal"]}" stroke-width="1" opacity="0.45"/>

  <!-- Main 53-week canopy skyline ridge & conifer spires -->
  <path d="{ridge_area}" fill="url(#c-ridge-{s})"/>
  <g>
{chr(10).join(spire_els)}
  </g>
  <path d="{ridge_line}" fill="none" stroke="{t["emerald"]}" stroke-width="1.7" stroke-linecap="round"/>

  <!-- Peak day beacon -->
{peak_svg}

  <!-- Month & weekday axes -->
{chr(10).join(month_els)}
{chr(10).join(wd_els)}

  <!-- 53 x 7 contribution tiles -->
  <g fill="{t["levels"][0]}" stroke="{t["l0_stroke"]}" stroke-width="0.6">
    {"".join(empty_els)}
  </g>
  <g>
{chr(10).join(active_els)}
  </g>

  <!-- Synchronized atmospheric radar/rain sweep spanning ridge + matrix -->
  <g clip-path="url(#c-scan-clip-{s})">
    <g class="radar-sweep">
      <rect x="{grid_x:.1f}" y="52" width="60" height="200" fill="url(#c-sweep-{s})"/>
      <line x1="{grid_x + 60:.1f}" y1="52" x2="{grid_x + 60:.1f}" y2="250" stroke="{t["scan"]}" stroke-width="1.05" opacity="0.52"/>
      <!-- Tiny rain micro-ticks inside scan band -->
      <line x1="{grid_x + 42:.1f}" y1="62" x2="{grid_x + 38:.1f}" y2="74" stroke="{t["rain"]}" stroke-width="0.9" opacity="0.45" stroke-linecap="round"/>
      <line x1="{grid_x + 26:.1f}" y1="84" x2="{grid_x + 22:.1f}" y2="95" stroke="{t["rain"]}" stroke-width="0.9" opacity="0.35" stroke-linecap="round"/>
      <line x1="{grid_x + 50:.1f}" y1="92" x2="{grid_x + 46:.1f}" y2="103" stroke="{t["rain"]}" stroke-width="0.9" opacity="0.42" stroke-linecap="round"/>
    </g>
  </g>

  <!-- Chronological signal firefly traveling across real active days -->
{trail_svg}

  <!-- Footer stats & intensity legend -->
  <text x="50" y="276" class="mono" font-size="9.5" fill="{t["ink_muted"]}">{esc(summary_line)}</text>
  <text x="765" y="275.5" text-anchor="end" class="mono" font-size="8.6" fill="{t["ink_faint"]}">Quiet</text>
{chr(10).join(legend_els)}
  <text x="884" y="275.5" text-anchor="end" class="mono" font-size="8.6" fill="{t["ink_faint"]}">Surge</text>
</svg>
"""


# ---------------------------------------------------------------------------
# Plate 7: Architectural Colophon Footer (920 x 62)
# ---------------------------------------------------------------------------

def render_footer(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    s = t["suffix"]
    dark = mode == "dark"
    user = esc(data["username"])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="62" viewBox="0 0 920 62" role="img" aria-label="Colophon footer for {user}">
  <defs>
    <linearGradient id="ft-bg-{s}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["bg_a"]}"/>
      <stop offset="50%" stop-color="{t["panel"]}"/>
      <stop offset="100%" stop-color="{t["bg_b"]}"/>
    </linearGradient>
    <style>
      {FONT_CSS}
    </style>
  </defs>
  <rect x="1" y="1" width="918" height="60" rx="14" fill="url(#ft-bg-{s})" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="18" y1="2" x2="902" y2="2" stroke="{t["edge_hi"]}" stroke-width="0.6" opacity="{"0.20" if dark else "0.65"}"/>

  <!-- Mini canopy emblem -->
  <g transform="translate(26, 20)">
    <path d="M9 2 L15 11 L3 11 Z" fill="{t["emerald"]}" opacity="0.9"/>
    <path d="M9 7.5 L16.5 16.5 L1.5 16.5 Z" fill="{t["slate_teal"]}" opacity="0.6"/>
    <circle cx="9" cy="0.5" r="1.7" fill="{t["terracotta"]}"/>
  </g>
  <text x="52" y="34.5" class="mono" font-size="9.8" font-weight="600" letter-spacing="0.08em" fill="{t["ink_sub"]}">CANOPY &amp; SIGNAL</text>
  <text x="184" y="34.5" class="mono" font-size="9.5" fill="{t["ink_faint"]}">//</text>
  <text x="204" y="34.5" class="sans" font-size="11.4" fill="{t["ink_muted"]}">欢迎交流多模态视觉、天气图像生成与 AI Agent 工具开发</text>

  <text x="894" y="34.5" text-anchor="end" class="mono" font-size="9.3" letter-spacing="0.06em" fill="{t["ink_faint"]}">@{user}  ·  LIGHT &amp; DARK AUTO</text>
</svg>
"""


def write_all_assets(data: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    renderers = [
        ("hero", render_hero),
        ("domains", render_domains),
        ("flagship", render_flagship),
        ("works", render_works),
        ("metrics", render_metrics),
        ("canopy-activity", render_canopy_activity),
        ("footer", render_footer),
    ]
    written: list[Path] = []
    for base, fn in renderers:
        for mode in ("light", "dark"):
            out_path = ASSETS_DIR / f"{base}-{mode}.svg"
            content = fn(data, mode)
            out_path.write_text(content, encoding="utf-8", newline="\n")
            written.append(out_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Lyl101010 GitHub profile SVG assets.")
    parser.add_argument("--username", default=os.environ.get("GITHUB_USERNAME", DEFAULT_USERNAME))
    parser.add_argument("--from-snapshot", action="store_true", help="Render SVGs from existing data/profile-snapshot.json without network calls.")
    parser.add_argument("--force-date", action="store_true", help="Refresh synced_date even if metrics did not change.")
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
        f"Rendered {len(written)} SVG assets for @{data['username']} "
        f"(stars={m['stars']}, forks={m['forks']}, repos={m['public_repos']}, "
        f"contribs={m['contributions_total']}, flagship={fg['latest_tag']} / {fg['stars']}★, "
        f"synced={data['synced_date']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

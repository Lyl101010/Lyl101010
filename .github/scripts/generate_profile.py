#!/usr/bin/env python3
"""Build Chinese ink-wash (Shui-Mo) dual-theme SVG spreads for Lyl101010.

Fetches live public GitHub data via official REST & GraphQL APIs (stdlib only)
and outlines SIL OFL 1.1 open-source typography (Instrument Sans, Newsreader,
IBM Plex Mono, Noto Serif SC, Noto Sans SC) into deduplicated SVG paths via
fontTools so typography renders identically across every OS and browser.
"""

from __future__ import annotations

import argparse
import base64
from bisect import bisect_left
import datetime as dt
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"
FONTS_DIR = ROOT / ".github" / "fonts"
ART_DIR = ROOT / ".github" / "assets"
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
        "levels": ["#1D2421", "#2C3833", "#4F6058", "#8EA096", "#DF654B"],
        "l0_stroke": "#2E3934",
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


# Noto Serif SC Regular outlines for copy absent from the bundled subset.
# Noto Serif SC 2.02, Adobe (2017-2023), SIL OFL 1.1, wght=440.
# Keep these as vector outlines so snapshot builds need no extra font files.
SERIF_OUTLINES = {
    0x96F6: (1000, "M307 91Q396 85 458.5 69.5Q521 54 561.0 34.0Q601 14 621.5 -7.0Q642 -28 644.5 -45.5Q647 -63 636.0 -72.5Q625 -82 604 -79Q581 -58 544.5 -35.5Q508 -13 465.5 8.5Q423 30 380.5 47.5Q338 65 300 76ZM682 207 727 248 800 177Q794 171 784.0 170.0Q774 169 757 168Q728 148 684.0 120.0Q640 92 595.5 65.5Q551 39 516 20L504 30Q523 46 549.5 69.5Q576 93 603.5 118.0Q631 143 655.0 166.5Q679 190 694 207ZM440 342Q483 330 508.5 314.0Q534 298 546.0 281.5Q558 265 558.5 250.5Q559 236 551.5 227.0Q544 218 531.5 217.0Q519 216 506 226Q497 252 474.0 283.0Q451 314 429 335ZM509 432Q542 398 594.5 370.0Q647 342 710.5 322.0Q774 302 840.0 289.5Q906 277 964 274L962 261Q938 254 921.5 240.5Q905 227 900 206Q821 221 744.5 250.0Q668 279 602.5 322.0Q537 365 491 418ZM520 421Q468 377 395.0 332.5Q322 288 235.5 250.5Q149 213 55 189L45 203Q111 227 175.0 260.0Q239 293 296.5 330.5Q354 368 400.0 407.0Q446 446 476 481L567 435Q563 427 552.5 423.0Q542 419 520 421ZM721 207V177H206L197 207ZM905 665V636H139V665ZM787 478V448H578V478ZM769 567V537H578V567ZM405 480V451H190V480ZM405 569V539H209V569ZM528 501Q527 498 512.5 490.0Q498 482 473 482H463V776H528ZM788 834Q788 834 802.5 823.5Q817 813 837.5 797.0Q858 781 875 766Q871 750 849 750H150L141 779H741ZM853 665 893 706 966 635Q961 631 951.5 629.0Q942 627 928 625Q911 601 883.0 571.0Q855 541 832 520L818 528Q826 546 835.0 571.5Q844 597 852.0 622.5Q860 648 864 665ZM142 703Q161 653 160.0 614.5Q159 576 146.5 550.5Q134 525 116 513Q98 501 78.0 501.5Q58 502 50 519Q43 535 51.0 548.5Q59 562 74 570Q100 586 116.0 623.0Q132 660 124 702Z"),
    0x4FA7: (1000, "M309 809Q306 801 297.0 794.5Q288 788 271 788Q245 698 210.0 614.0Q175 530 133.0 457.0Q91 384 42 328L27 336Q64 399 98.0 480.0Q132 561 160.5 653.0Q189 745 206 838ZM234 563Q231 556 223.5 551.0Q216 546 203 544V-53Q203 -56 195.0 -61.5Q187 -67 175.5 -71.5Q164 -76 152 -76H139V546L170 586ZM538 615Q535 607 526.0 600.5Q517 594 500 595Q498 489 495.5 400.5Q493 312 483.0 240.0Q473 168 449.5 110.0Q426 52 381.5 6.0Q337 -40 267 -76L252 -58Q325 -11 364.0 50.5Q403 112 419.5 194.0Q436 276 439.0 385.5Q442 495 442 640ZM498 186Q554 165 588.5 139.5Q623 114 640.0 89.0Q657 64 660.5 43.0Q664 22 656.5 8.5Q649 -5 635.0 -7.5Q621 -10 604 2Q598 32 578.5 64.0Q559 96 535.0 126.0Q511 156 486 178ZM311 792 379 762H572L603 801L673 744Q668 739 658.5 734.5Q649 730 633 728V242Q633 239 618.5 231.0Q604 223 584 223H576V733H367V221Q367 217 354.5 209.0Q342 201 319 201H311V762ZM948 807Q946 797 937.5 790.0Q929 783 911 781V13Q911 -12 905.0 -31.5Q899 -51 879.0 -62.5Q859 -74 816 -79Q815 -64 810.5 -53.0Q806 -42 796 -33Q786 -26 767.5 -20.0Q749 -14 720 -10V5Q720 5 734.0 4.0Q748 3 767.5 1.5Q787 0 804.0 -1.0Q821 -2 828 -2Q842 -2 846.5 2.5Q851 7 851 18V818ZM803 699Q802 689 794.0 682.0Q786 675 767 673V170Q767 166 760.5 161.0Q754 156 743.5 152.0Q733 148 721 148H710V709Z"),
    0x680F: (1000, "M890 79Q890 79 898.5 72.0Q907 65 921.0 54.0Q935 43 950.0 30.0Q965 17 977 5Q973 -11 951 -11H330L322 19H842ZM817 366Q817 366 825.5 359.0Q834 352 847.5 341.5Q861 331 875.5 318.5Q890 306 903 294Q899 278 876 278H443L435 307H770ZM885 795Q881 788 872.0 782.5Q863 777 847 777Q816 715 777.0 648.5Q738 582 702 533L686 541Q701 578 719.0 626.5Q737 675 755.0 728.0Q773 781 787 830ZM452 819Q504 791 535.0 760.5Q566 730 580.5 702.0Q595 674 596.5 651.0Q598 628 590.0 613.5Q582 599 568.0 597.0Q554 595 538 609Q535 643 519.5 680.0Q504 717 483.0 752.0Q462 787 440 812ZM867 614Q867 614 875.5 607.0Q884 600 897.5 589.0Q911 578 925.5 565.5Q940 553 953 542Q949 526 926 526H394L386 555H820ZM249 483Q302 461 334.5 436.5Q367 412 382.0 389.5Q397 367 399.0 347.5Q401 328 393.5 316.0Q386 304 372.0 302.5Q358 301 341 312Q335 339 318.0 368.5Q301 398 279.5 426.5Q258 455 238 476ZM292 832Q291 821 283.5 813.5Q276 806 257 803V-55Q257 -59 249.0 -65.0Q241 -71 230.0 -75.5Q219 -80 208 -80H194V842ZM249 590Q225 462 174.5 349.5Q124 237 43 145L28 158Q69 221 99.0 294.0Q129 367 150.0 446.5Q171 526 183 606H249ZM335 662Q335 662 348.5 651.0Q362 640 380.5 623.5Q399 607 414 592Q410 576 388 576H48L40 606H291Z"),
    0x53CC: (1000, "M117 597Q203 533 268 464Q333 395 379 328Q424 262 450 203Q468 161 472 130Q476 99 470 80Q463 61 452 55Q440 50 426 60Q411 71 400 99Q388 149 362 212Q336 275 297 343Q258 410 209 473Q160 537 103 587ZM574 747Q594 569 644 423Q695 277 778 166Q861 55 977 -18L974 -28Q949 -30 930 -44Q912 -58 906 -80Q747 40 661 250Q574 459 551 741ZM360 750 403 795 481 723Q476 715 467 713Q459 711 442 709Q427 601 402 492Q376 383 332 279Q288 175 219 83Q149 -8 47 -81L33 -69Q114 6 173 101Q232 196 272 303Q311 411 335 524Q359 638 370 750ZM827 750 873 797 953 722Q947 715 938 712Q930 709 912 707Q896 611 870 518Q844 425 804 339Q765 252 707 175Q649 98 570 33Q490 -33 383 -83L371 -70Q481 -3 562 86Q643 176 698 282Q754 389 788 507Q821 625 839 750ZM409 750V721H60L51 750ZM872 750V721H494L485 750Z"),
    0x6267: (1000, "M740 598 780 642 863 572Q852 560 821 555Q818 501 818 438Q818 375 822 312Q825 249 834 192Q843 136 858 94Q873 53 895 33Q907 22 913 39Q921 62 928 87Q935 112 941 138L953 136L942 -3Q957 -25 960 -41Q963 -57 955 -66Q939 -84 913 -75Q887 -67 863 -46Q821 -11 798 56Q774 124 764 212Q753 301 751 400Q749 499 749 598ZM42 324Q72 333 127 353Q182 372 253 399Q324 425 398 454L403 440Q350 409 276 364Q202 318 104 264Q100 245 83 238ZM293 828Q291 817 283 810Q274 803 256 801V18Q256 -10 250 -30Q244 -50 224 -62Q204 -75 161 -79Q160 -63 157 -50Q153 -37 145 -29Q136 -19 121 -14Q106 -8 80 -4V12Q80 12 91 11Q103 10 119 9Q135 8 149 7Q164 6 169 6Q181 6 185 10Q189 14 189 23V839ZM333 668Q333 668 341 661Q348 654 360 643Q372 632 385 619Q398 606 408 595Q404 579 382 579H51L43 608H291ZM422 417Q509 390 567 357Q624 324 657 291Q690 258 703 229Q716 201 713 181Q710 160 695 154Q680 147 658 159Q645 192 617 226Q590 261 555 294Q521 327 483 356Q446 386 412 406ZM662 819Q660 808 652 801Q645 794 626 792Q624 684 618 580Q613 475 597 379Q581 282 547 196Q514 111 456 41Q398 -29 307 -80L295 -63Q368 -10 416 62Q463 134 490 221Q518 308 530 407Q543 505 547 612Q550 719 551 831ZM791 598V568H414L405 598Z"),
    0x5668: (1000, "M606 541Q652 535 680 522Q708 508 721 492Q735 477 736 462Q738 448 731 437Q724 426 711 424Q698 422 682 431Q671 456 645 485Q620 515 595 533ZM579 420Q641 361 736 322Q831 282 976 266L974 255Q959 250 950 231Q940 213 937 186Q839 212 771 245Q703 278 654 320Q606 362 566 413ZM537 507Q530 489 498 492Q462 431 400 370Q339 309 249 259Q160 208 36 173L28 185Q138 228 218 286Q298 345 352 412Q406 478 437 545ZM870 482Q870 482 879 475Q888 468 902 456Q916 445 932 432Q948 419 961 407Q957 391 934 391H51L43 421H820ZM769 230 806 272 890 208Q885 202 873 197Q862 192 847 188V-42Q847 -45 837 -50Q827 -55 814 -59Q801 -63 789 -63H779V230ZM610 -58Q610 -61 602 -67Q593 -72 581 -76Q568 -80 553 -80H543V230V263L615 230H811V201H610ZM813 17V-12H574V17ZM370 230 407 271 488 209Q484 203 473 198Q462 193 447 190V-36Q447 -39 437 -44Q428 -49 415 -54Q402 -58 390 -58H380V230ZM221 -63Q221 -66 213 -72Q204 -77 192 -81Q179 -85 164 -85H155V230V241L174 254L226 230H417V201H221ZM415 17V-12H189V17ZM788 777 826 818 909 755Q905 749 893 743Q881 738 867 735V527Q867 525 857 520Q847 515 834 511Q821 507 809 507H798V777ZM620 536Q620 533 612 528Q603 523 590 519Q578 515 563 515H553V777V808L625 777H826V747H620ZM832 585V555H579V585ZM367 777 405 817 486 755Q481 749 470 744Q459 739 445 736V545Q445 542 435 537Q425 532 413 527Q400 523 388 523H377V777ZM209 504Q209 501 200 495Q192 490 179 486Q167 482 152 482H142V777V809L213 777H413V747H209ZM414 585V555H175V585Z"),
    0x8C03: (1000, "M827 767 861 810 946 744Q942 739 930 733Q919 728 903 726V19Q903 -8 896 -29Q890 -49 869 -61Q848 -73 802 -78Q801 -63 796 -50Q792 -37 782 -29Q771 -21 753 -14Q734 -7 703 -4V12Q703 12 718 11Q732 10 752 9Q772 7 789 6Q807 5 815 5Q828 5 832 10Q837 15 837 26V767ZM876 767V738H418V767ZM730 159V129H531V159ZM554 95Q554 92 546 87Q538 83 527 79Q515 75 501 75H492V348V377L558 348H725V318H554ZM752 503Q752 503 764 493Q777 482 794 467Q811 452 823 437Q820 421 798 421H466L458 451H713ZM738 647Q738 647 750 637Q761 627 777 612Q793 598 805 584Q802 568 780 568H482L474 598H702ZM691 702Q689 692 682 685Q675 679 657 676V437Q657 437 643 437Q629 437 613 437H595V713ZM696 348 730 384 805 327Q795 315 767 309V106Q767 103 758 99Q749 94 737 90Q725 86 715 86H705V348ZM375 777V801L454 767H440V425Q440 358 435 288Q429 219 410 153Q391 87 351 28Q312 -31 245 -80L231 -69Q294 -2 325 76Q355 155 365 242Q375 330 375 425V767ZM132 76Q151 88 182 111Q214 134 254 165Q294 195 334 227L344 215Q329 195 303 162Q276 129 243 90Q210 50 174 9ZM208 558 224 548V77L163 53L193 81Q200 57 197 39Q193 21 184 9Q175 -2 167 -7L119 79Q144 91 150 99Q157 107 157 121V558ZM158 570 193 607 262 549Q258 543 247 538Q235 532 217 529L224 538V491H157V570ZM101 832Q159 811 194 786Q229 761 246 736Q263 712 266 691Q269 670 262 656Q254 642 240 640Q225 637 207 649Q198 677 179 710Q159 742 135 772Q112 803 90 825ZM205 570V541H37L28 570Z"),
    0x5EA6: (1000, "M447 852Q500 844 531 829Q563 814 578 795Q593 776 594 759Q596 741 587 729Q579 717 563 714Q548 711 529 722Q518 752 491 787Q463 822 438 844ZM138 719V744L222 709H209V456Q209 393 205 323Q200 252 185 180Q170 109 137 41Q105 -26 48 -83L34 -72Q81 5 103 93Q126 181 132 273Q138 366 138 455V709ZM865 773Q865 773 874 765Q883 758 898 746Q912 734 928 721Q944 707 957 695Q953 679 931 679H169V709H815ZM742 273V244H289L280 273ZM705 273 755 316 829 245Q823 239 813 237Q804 234 784 234Q692 101 532 25Q372 -50 147 -78L141 -62Q276 -35 389 11Q502 56 586 121Q670 187 717 273ZM375 273Q412 205 469 156Q527 108 604 76Q680 44 772 25Q865 6 969 -1L968 -13Q945 -17 929 -34Q913 -51 908 -78Q772 -57 665 -18Q558 21 482 89Q406 157 359 262ZM850 603Q850 603 865 591Q879 579 898 561Q917 544 932 528Q929 512 907 512H239L231 541H805ZM691 390V361H415V390ZM763 640Q762 630 754 624Q746 617 727 614V339Q727 335 718 330Q710 325 697 321Q684 318 671 318H658V651ZM485 640Q484 630 476 623Q468 616 449 614V326Q449 323 441 317Q432 312 420 309Q407 305 393 305H380V651Z"),
    0x5728: (1000, "M319 413Q314 400 288 395V-55Q288 -58 279 -64Q270 -70 257 -74Q244 -79 230 -79H216V397L249 440ZM681 559Q680 549 673 543Q666 536 649 534V-13H577V570ZM528 808Q524 799 516 795Q508 790 488 791Q462 716 423 636Q384 557 329 480Q275 404 205 336Q134 269 45 218L34 230Q109 287 170 360Q231 432 278 513Q325 594 359 678Q393 761 412 840ZM866 68Q866 68 875 61Q884 54 899 42Q913 31 929 18Q945 5 959 -8Q955 -24 932 -24H324L316 5H816ZM802 399Q802 399 811 392Q820 385 834 374Q848 363 863 351Q878 338 890 326Q888 318 882 314Q875 310 864 310H377L369 340H755ZM849 710Q849 710 858 702Q867 695 882 683Q897 671 913 658Q929 645 943 632Q940 616 916 616H71L63 645H797Z"),
    0x7EBF: (1000, "M426 610Q422 601 407 597Q392 593 368 603L396 610Q373 573 336 528Q300 482 256 434Q212 386 165 341Q119 297 75 263L73 274H115Q111 239 99 219Q88 199 74 193L33 287Q33 287 45 290Q56 293 63 297Q98 327 137 374Q177 421 214 473Q252 526 282 576Q313 627 331 665ZM321 786Q317 777 302 772Q288 767 263 776L291 783Q275 753 249 716Q224 679 193 641Q163 603 131 568Q100 533 70 506L68 518H109Q105 482 93 462Q81 442 67 436L30 530Q30 530 41 533Q51 536 57 539Q79 562 103 599Q127 636 150 679Q173 721 191 762Q209 802 219 833ZM41 76Q77 83 138 98Q199 113 273 132Q347 152 422 175L426 161Q369 130 291 91Q213 52 108 7Q102 -13 85 -19ZM49 282Q78 284 130 290Q182 296 248 304Q313 312 382 321L384 306Q338 290 256 262Q174 235 79 207ZM44 525Q68 525 108 525Q148 526 198 527Q248 528 299 530L300 514Q266 504 204 486Q141 469 71 452ZM913 312Q907 304 898 302Q889 299 871 303Q798 207 712 138Q626 69 527 20Q428 -28 314 -62L307 -45Q410 -2 501 54Q593 110 671 187Q749 264 813 367ZM868 480Q868 480 878 474Q889 468 904 459Q920 450 938 439Q955 429 970 419Q969 411 963 406Q957 400 947 398L395 321L383 348L826 411ZM828 671Q828 671 838 665Q848 659 864 649Q879 640 897 629Q914 618 929 608Q928 599 921 594Q914 589 905 588L417 529L405 557L784 603ZM665 814Q721 805 755 788Q789 771 806 752Q823 733 826 714Q829 696 821 683Q814 670 798 667Q783 664 765 674Q757 696 739 721Q721 746 699 768Q677 791 655 806ZM649 827Q648 817 641 810Q633 802 614 799Q612 677 622 560Q631 443 659 341Q687 239 737 159Q788 80 868 33Q882 23 890 24Q897 25 903 39Q913 58 927 92Q940 125 950 157L962 155L945 1Q969 -28 974 -42Q979 -57 971 -65Q962 -78 946 -80Q930 -83 911 -77Q892 -72 872 -61Q851 -51 832 -39Q743 18 685 107Q628 196 596 310Q563 424 551 558Q538 692 538 839Z"),
    0x8BD5: (1000, "M794 808Q841 794 868 774Q894 755 905 735Q916 716 915 699Q914 683 904 673Q895 662 880 662Q865 661 850 674Q844 705 824 741Q804 778 783 802ZM299 62Q331 69 389 83Q446 97 520 117Q594 136 671 157L675 143Q620 119 542 84Q464 49 360 7Q355 -11 340 -16ZM522 407V92L454 72V407ZM762 820Q761 810 753 803Q746 795 727 793Q725 671 728 555Q732 440 747 340Q762 240 794 163Q826 86 881 40Q891 30 897 31Q902 32 908 47Q917 66 928 98Q940 129 949 160L961 158L945 5Q964 -25 968 -41Q971 -57 964 -65Q954 -76 939 -77Q924 -78 907 -72Q889 -65 873 -54Q856 -43 843 -30Q778 27 740 113Q701 200 683 311Q664 422 658 553Q653 685 653 833ZM884 661Q884 661 893 654Q902 647 915 636Q929 625 944 613Q959 600 971 588Q967 572 944 572H314L306 602H837ZM592 466Q592 466 605 455Q618 445 635 429Q652 414 666 400Q663 384 641 384H328L320 413H552ZM139 48Q159 60 193 84Q228 109 270 139Q313 170 357 204L367 192Q350 171 321 138Q293 104 257 64Q221 23 180 -19ZM215 538 232 528V51L170 28L200 56Q208 32 204 13Q200 -5 191 -17Q182 -29 174 -33L126 52Q151 66 158 73Q164 81 164 95V538ZM165 570 200 607 269 549Q265 543 254 538Q243 532 224 529L232 538V491H164V570ZM105 835Q161 812 195 786Q229 760 246 734Q263 708 265 687Q268 665 260 651Q252 637 237 634Q222 631 204 644Q196 674 178 707Q159 741 137 773Q115 804 93 827ZM208 570V541H46L37 570Z"),
    0x73A9: (1000, "M425 749H778L829 815Q829 815 839 807Q849 800 864 788Q879 776 895 762Q911 748 925 736Q921 720 898 720H433ZM376 488H827L877 551Q877 551 887 544Q896 537 910 525Q925 513 940 500Q956 487 969 474Q965 458 943 458H384ZM697 487H768Q768 478 768 469Q768 461 768 454V25Q768 14 772 10Q776 5 792 5H838Q854 5 866 5Q877 5 883 6Q892 7 897 19Q901 27 906 50Q910 73 916 104Q922 135 928 165H941L944 13Q960 7 964 0Q969 -6 969 -16Q969 -30 957 -39Q946 -47 917 -52Q888 -56 835 -56H774Q742 -56 725 -49Q708 -42 703 -28Q697 -13 697 11ZM504 488H581Q578 382 563 295Q548 208 514 139Q479 69 417 15Q354 -39 254 -80L247 -66Q328 -17 379 40Q429 97 456 164Q483 231 493 311Q503 391 504 488ZM44 744H286L333 806Q333 806 342 799Q351 792 365 780Q378 769 393 756Q408 743 421 731Q417 715 394 715H52ZM53 465H284L326 524Q326 524 339 512Q352 500 370 484Q387 467 401 451Q397 436 375 436H61ZM29 127Q61 133 120 147Q178 161 252 181Q327 201 405 222L408 208Q353 181 274 144Q194 107 89 63Q87 54 81 47Q75 40 67 38ZM179 744H249V150L179 126Z"),
    0x5168: (1000, "M209 448H672L719 505Q719 505 728 498Q737 492 750 481Q764 471 779 458Q794 446 806 435Q803 420 780 420H217ZM192 231H704L754 289Q754 289 763 282Q772 275 787 264Q801 254 817 241Q832 229 845 217Q841 201 819 201H200ZM65 -13H799L850 52Q850 52 860 45Q869 37 885 25Q900 13 916 -1Q933 -14 947 -27Q945 -34 937 -38Q930 -42 919 -42H74ZM460 448H534V-26H460ZM526 782Q490 726 437 668Q383 609 319 554Q254 500 184 452Q113 405 42 371L34 386Q97 424 163 479Q230 534 290 599Q349 663 394 727Q439 791 459 846L586 814Q584 805 574 801Q565 797 545 795Q579 746 626 702Q673 658 730 618Q787 579 849 545Q912 512 976 485L975 470Q959 467 945 458Q931 448 922 436Q913 423 909 409Q829 452 755 510Q680 568 621 638Q562 707 526 782Z"),
    0x90E8: (1000, "M232 841Q278 827 305 808Q331 789 342 769Q353 749 351 732Q350 715 340 704Q330 693 315 693Q300 692 284 705Q282 738 263 774Q244 811 222 834ZM518 604Q516 597 507 591Q498 585 483 587Q470 565 450 534Q430 504 407 472Q384 440 360 412L348 418Q360 452 373 495Q386 537 396 578Q407 618 412 644ZM513 490Q513 490 522 483Q530 476 544 465Q558 454 573 441Q588 428 600 416Q597 400 574 400H55L47 430H466ZM486 748Q486 748 494 741Q503 734 516 723Q529 713 544 701Q559 689 572 677Q570 669 563 665Q556 661 545 661H71L63 691H438ZM133 330 212 297H424L458 338L533 279Q529 273 520 269Q511 265 496 263V-28Q496 -32 479 -40Q462 -48 438 -48H427V267H200V-47Q200 -51 185 -59Q170 -67 144 -67H133V297ZM145 632Q189 606 214 578Q239 550 249 525Q259 500 257 480Q255 461 245 450Q235 438 221 438Q206 438 191 452Q189 480 181 512Q172 543 158 573Q145 604 132 627ZM464 49V19H173V49ZM623 801 705 759H692V-56Q692 -59 685 -65Q678 -71 665 -75Q652 -80 634 -80H623V759ZM900 759V730H659V759ZM846 759 891 803 973 723Q962 712 927 712Q914 687 895 653Q876 619 856 583Q835 547 814 513Q793 480 776 456Q838 414 875 371Q912 327 929 283Q945 240 945 198Q946 124 913 87Q880 50 796 46Q796 62 793 78Q789 94 782 100Q775 107 759 111Q743 116 720 118V134Q742 134 772 134Q802 134 817 134Q832 134 844 139Q859 147 867 165Q875 182 875 214Q875 272 847 332Q818 391 751 453Q763 480 778 520Q792 559 807 603Q822 646 835 687Q848 728 858 759Z"),
    0x4ED3: (1000, "M526 793Q570 717 640 653Q711 589 798 543Q884 497 974 474L972 463Q951 460 934 444Q916 428 909 402Q822 435 746 490Q670 545 610 619Q550 693 511 784ZM574 792Q569 785 561 782Q553 779 535 782Q488 709 413 631Q339 552 244 482Q149 412 40 361L30 374Q101 418 167 474Q233 529 290 592Q348 654 394 717Q439 781 470 840ZM249 494V496L335 459H322V51Q322 40 328 32Q333 25 350 22Q367 20 401 20H592Q657 20 702 21Q747 21 766 23Q782 25 788 29Q795 33 800 41Q808 56 818 93Q828 131 841 186H853L856 35Q879 28 887 21Q895 14 895 2Q895 -13 884 -23Q872 -33 839 -38Q807 -44 747 -47Q687 -49 589 -49H400Q341 -49 308 -42Q275 -35 262 -17Q249 2 249 37V459ZM646 459 686 500 764 436Q759 431 750 427Q741 423 726 421Q725 342 720 287Q715 233 705 201Q696 168 678 154Q662 140 638 133Q614 127 584 127Q585 142 581 154Q578 166 568 174Q559 181 536 188Q513 194 490 198V214Q508 213 530 211Q553 210 573 208Q593 207 602 207Q622 207 630 215Q643 227 648 288Q654 349 656 459ZM690 459V430H299V459Z"),
    0x5E93: (1000, "M872 228Q872 228 881 221Q889 215 904 204Q918 193 934 180Q950 167 962 155Q958 139 935 139H232L224 169H823ZM638 -57Q638 -61 621 -70Q605 -79 578 -79H566V326H638ZM673 490Q671 480 664 473Q656 466 638 463V325Q638 325 622 325Q606 325 585 325H566V502ZM806 396Q806 396 814 390Q823 383 836 372Q849 361 863 349Q878 337 890 326Q886 310 863 310H352L344 339H759ZM836 615Q836 615 844 609Q853 602 867 591Q881 580 897 567Q913 554 926 542Q924 534 917 530Q910 526 899 526H251L243 556H785ZM560 644Q556 636 545 630Q533 624 513 629L526 645Q515 617 496 574Q477 530 454 482Q432 433 410 388Q388 343 371 310H380L344 275L271 337Q283 344 301 351Q320 358 335 361L302 326Q320 357 342 403Q365 449 388 500Q411 552 431 599Q450 646 461 679ZM462 845Q512 840 542 827Q572 814 587 797Q602 780 603 763Q604 747 596 735Q588 723 573 720Q558 717 540 727Q529 755 503 786Q478 817 452 837ZM138 726V751L220 716H208V440Q208 378 203 309Q199 241 183 173Q168 104 136 40Q104 -24 47 -77L34 -67Q81 6 103 89Q125 173 131 262Q138 351 138 439V716ZM876 780Q876 780 885 772Q894 765 909 753Q923 742 939 728Q954 715 967 703Q964 687 941 687H178V716H826Z"),
}


class LoadedFont:
    def __init__(self, key: str, path: Path) -> None:
        self.key = key
        self.tt = TTFont(str(path))
        self.upem = int(self.tt["head"].unitsPerEm)
        self.cmap: dict[int, str] = self.tt.getBestCmap() or {}
        self.hmtx = self.tt["hmtx"].metrics
        self.glyph_set = self.tt.getGlyphSet()
        self.path_cache: dict[str, str] = {}
        if key == "cjk-serif-400":
            for codepoint, (advance, path_data) in SERIF_OUTLINES.items():
                if codepoint not in self.cmap:
                    name = f"uni{codepoint:04X}"
                    self.cmap[codepoint] = name
                    self.hmtx[name] = (advance, 0)
                    self.path_cache[name] = path_data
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
        outlined = self.rich_text(
            [(text, font_key, size, tracking, None)],
            x=x, y=y, default_fill=fill, anchor=anchor, cls=cls, opacity=opacity,
        )
        return outlined.replace("<g ", f'<g data-font-size="{size:g}" ', 1)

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

@lru_cache(maxsize=None)
def png_data_uri(stem: str, mode: str) -> str:
    path = ART_DIR / f"{stem}-{mode}.png"
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def embedded_png(stem: str, mode: str, x: float, y: float, width: float, height: float) -> str:
    uri = png_data_uri(stem, mode)
    return f'<image x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" href="{uri}"/>'


def render_scroll(_data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    at = GlyphAtlas(f"sc{t['suffix']}_")
    focus = "林木多模态  ·  天气生成  ·  AI Agent"
    masthead = at.text(focus, 32, 59, "cjk-serif-600", 27, t["ink_deep"], tracking=.045)
    seal_x = 32 + at.measure(focus, "cjk-serif-600", 27, .045) + 24
    seal = embedded_png("seal-linyu", mode, seal_x, 24, 45, 45)
    painting = embedded_png("scroll-painting", mode, 0, 72, 840, 238.4)
    rain = []
    for i in range(20):
        x = 58 + i * 39 + (i % 4) * 4
        y = 91 + (i * 17) % 61
        length = 11 + (i % 4) * 4
        rain.append(
            f'<line class="rain" x1="{x}" y1="{y}" x2="{x - length * .24:.1f}" y2="{y + length}" '
            f'style="animation-duration:{2.8 + i % 4 * .48:.2f}s;animation-delay:-{(i * .613) % 4:.2f}s"/>'
        )
    waves = "".join(
        f'<ellipse class="ripple" cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" '
        f'style="animation-delay:{delay}s"/>'
        for x, y, rx, ry, delay in ((306, 243, 14, 2, -2.8), (398, 244, 18, 2.4, -1.4), (492, 258, 13, 1.8, -4.3))
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="316" viewBox="0 0 840 316" role="img" aria-label="{focus} · 林雨长卷">
<defs>
{at.defs_xml()}
<style>
  @keyframes rain {{0%{{transform:translate(0,0);opacity:0}}22%{{opacity:.72}}78%{{opacity:.55}}100%{{transform:translate(-32px,132px);opacity:0}}}}
  @keyframes ripple {{0%{{transform:scale(.5);opacity:0}}24%{{opacity:.36}}100%{{transform:scale(1.65);opacity:0}}}}
  .rain {{animation:rain 3s linear infinite}}
  .ripple {{transform-box:fill-box;transform-origin:center;animation:ripple 5.8s ease-out infinite}}
  @media(prefers-reduced-motion:reduce){{.rain,.ripple{{animation:none;opacity:.17}}}}
</style>
</defs>
{painting}
<g stroke="{t['rain']}" stroke-width=".65" stroke-linecap="round" fill="none" opacity=".43">
{chr(10).join(rain)}
</g>
<g stroke="{t['ink_soft']}" stroke-width=".65" fill="none" opacity=".58">{waves}</g>
{masthead}
{seal}
</svg>
"""


# ---------------------------------------------------------------------------
# Spread 2: Flagship (840 x 316)
# ---------------------------------------------------------------------------

def render_flagship(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    at = GlyphAtlas(f"fg{t['suffix']}_")
    fg = data["flagship"]
    tag = fg["latest_tag"]
    badge_width = at.measure(tag, "mono-600", 15) + 26
    stars = fmt_int(fg["stars"])
    star_size = min(44, 143 / at.measure(stars, "sans-700", 1))
    labels = [
        at.text("代表作品", 48, 33, "cjk-serif-600", 17, t["ink_deep"], tracking=.08),
        at.text(tag, 808 - badge_width / 2, 32, "mono-600", 15, t["seal"], anchor="middle"),
        at.text(FLAGSHIP_REPO, 32, 113, "sans-600", 30, t["ink"], tracking=-.02),
        at.text("Antigravity 原生双执行器调度与监控面板", 32, 145, "cjk-serif-400", 16.5, t["ink_deep"]),
        at.text(stars, 32, 232, "sans-700", star_size, t["ink"]),
        at.text("Stars", 54, 260, "sans-500", 16, t["ink_mid"]),
    ]
    for y, heading, detail in ((196, "Codex · DSH", "双执行器并发调度"), (252, "MCP App", "零 CDP 原生侧栏")):
        labels.append(at.text(heading, 208, y, "sans-600", 18, t["ink_deep"]))
        labels.append(at.text(detail, 208, y + 21, "cjk-serif-400", 14, t["ink_mid"]))
    preview = embedded_png("flagship-preview", mode, 422, 72, 386, 220)
    frame = 'x="422" y="72" width="386" height="220" rx="10"'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="316" viewBox="0 0 840 316" role="img" aria-label="{FLAGSHIP_REPO} · {esc(tag)} · {stars} Stars · Codex · DSH">
<defs>
{at.defs_xml()}
  <clipPath id="preview"><rect {frame}/></clipPath>
  <filter id="shadow" x="-5%" y="-8%" width="110%" height="120%"><feGaussianBlur stdDeviation="3"/></filter>
  <linearGradient id="divider" x2="0" y2="1">
    <stop stop-color="{t['rule_strong']}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{t['rule_strong']}"/>
    <stop offset="1" stop-color="{t['rule_strong']}" stop-opacity="0"/>
  </linearGradient>
</defs>
<rect x=".5" y=".5" width="839" height="315" rx="15" fill="{t['paper']}" stroke="{t['paper_border']}"/>
<circle cx="36" cy="27" r="4" fill="{t['seal']}"/>
<rect x="{808 - badge_width:.2f}" y="14" width="{badge_width:.2f}" height="26" rx="13" fill="{t['seal_soft']}"/>
<path d="M32 54H808" stroke="{t['paper_border']}"/>
<rect x="183" y="172" width="1" height="108" fill="url(#divider)"/>
<path d="m40 247 2.05 4.3 4.75.55-3.5 3.2.96 4.65L40 257.35l-4.26 2.35.96-4.65-3.5-3.2 4.75-.55Z" fill="{t['seal']}"/>
{chr(10).join(labels)}
<rect {frame} transform="translate(0 2)" fill="{t['fx_shadow']}" opacity=".14" filter="url(#shadow)"/>
<g clip-path="url(#preview)">{preview}</g>
<rect {frame} fill="none" stroke="{t['fx_front_line']}" stroke-width="1"/>
</svg>
"""


GRID_COLS, GRID_ROWS = 53, 7
CELL, PITCH = 12, 15.2
GRID_W, GRID_X, GRID_Y = 802.4, 18.8, 18
GRID_RIGHT = GRID_X + GRID_W
Point = tuple[float, float]
Slot = tuple[int, int]
Waypoint = tuple[float, Point]


@dataclass(frozen=True)
class Hit:
    at: float
    slot: Slot
    lane: int


@dataclass
class Timeline:
    duration: float
    hits: list[Hit]
    route: list[tuple[float, Point, float]]


def center(slot: Slot) -> Point:
    col, row = slot
    return GRID_X + col * PITCH + CELL / 2, GRID_Y + row * PITCH + CELL / 2


def active_cells(data: dict[str, Any]) -> dict[Slot, int]:
    cells = {}
    weeks = data["calendar_weeks"][-GRID_COLS:]
    for col, week in enumerate(weeks, start=GRID_COLS - len(weeks)):
        for day in week:
            row = (dt.date.fromisoformat(day["date"]).weekday() + 1) % GRID_ROWS
            level = max(0, min(4, int(day["level"])))
            if level:
                cells[col, row] = level
    return cells


def pond_point(x: float, y: float) -> Point:
    return max(18, min(822, x)), max(14, min(132, y))


def course(a: Point, b: Point) -> Point:
    length = math.dist(a, b)
    return (b[0] - a[0]) / length, (b[1] - a[1]) / length


def pond_route(slots: list[Slot]) -> list[tuple[Point, Slot | None]]:
    columns: dict[int, list[Slot]] = {}
    for slot in sorted(slots):
        columns.setdefault(slot[0], []).append(slot)
    order = []
    downward = True
    last_run = None
    for column in columns.values():
        if len(column) > 1:
            if last_run and column[0][0] - last_run[0] <= 2:
                downward = last_run[1]
            elif order and order[-1][1] != (column[0][1] + column[-1][1]) / 2:
                downward = abs(order[-1][1] - column[0][1]) < abs(order[-1][1] - column[-1][1])
            order.extend(column if downward else reversed(column))
            last_run = (column[0][0], downward)
            downward = not downward
        else:
            order.extend(column)

    points = [center(slot) for slot in order]
    first, last = points[0], points[-1]
    enter = course(first, points[1]) if len(points) > 1 else (1, 0)
    leave = course(points[-2], last) if len(points) > 1 else enter
    knots = [(pond_point(first[0] - 40 * enter[0], first[1] - 40 * enter[1]), None)]
    for i, (point, slot) in enumerate(zip(points, order)):
        knots.append((point, slot))
        if i + 1 == len(points):
            continue
        if slot[0] == order[i + 1][0]:
            # A faint side-to-side drift keeps long collinear runs alive.
            nx, ny = points[i + 1]
            drift = .52 if i % 2 else -.52
            knots.append((pond_point(nx + drift, (point[1] + ny) / 2), None))
            continue
        nxt = points[i + 1]
        dx, dy = course(point, nxt)
        incoming = course(points[i - 1], point) if i else enter
        outgoing = course(nxt, points[i + 2]) if i + 2 < len(points) else leave
        if (nxt[0] - point[0] <= 2 * PITCH + .01 and incoming[0] == outgoing[0] == 0
                and incoming[1] == outgoing[1]):
            # Return through open water, leaving room to turn between close parallel runs.
            side = -1 if point[0] > 420 else 1
            direction = incoming[1]
            controls = [
                pond_point(point[0] + side * 22, point[1] + direction * 16),
                pond_point(point[0] + side * 48, (point[1] + nxt[1]) / 2),
                pond_point(nxt[0] + side * abs(point[0] + side * 48 - nxt[0]) * .45, nxt[1] - direction * 16),
            ]
            knots.extend((control, None) for control in controls)
            continue
        # Bend the connector outward from either column before entering the next run.
        limit = math.cos(math.radians(70))
        bend_in = incoming[0] * dx + incoming[1] * dy < limit
        bend_out = outgoing[0] * dx + outgoing[1] * dy < limit
        if bend_in or bend_out:
            side = (incoming[1] * dx - incoming[0] * dy if bend_in
                    else outgoing[0] * dy - outgoing[1] * dx)
            bow = math.copysign(min(20, math.dist(point, nxt) * .5), side)
            along = math.dist(point, nxt) / 2
            if bend_in != bend_out:
                along = min(22, along) if bend_in else math.dist(point, nxt) - min(22, along)
            waypoint = pond_point(point[0] + dx * along - dy * bow, point[1] + dy * along + dx * bow)
            if waypoint not in (point, nxt):
                knots.append((waypoint, None))
    exit_point = pond_point(last[0] + 38 * leave[0], last[1] + 38 * leave[1])
    # Follow the bank when the final straight glide would run out of water.
    remaining = max(0., 38**2 - math.dist(last, exit_point)**2) ** .5
    if remaining > 1:
        x, y = exit_point
        bank = exit_point
        exit_point = (pond_point(x + math.copysign(remaining, 420-x), y) if abs(leave[1]) > abs(leave[0])
                      else pond_point(x, y + math.copysign(remaining, 73-y)))
        if remaining > 18:
            lead = (bank[0] + .3*(exit_point[0]-bank[0]), bank[1] + .3*(exit_point[1]-bank[1]))
            knots.append((lead, None))
    knots.append((exit_point, None))
    return knots


def spline_segment(a: Point, b: Point, c: Point, d: Point):
    # Nonuniform Catmull-Rom tangents, expressed in the local Hermite parameter.
    ab, bc, cd = (math.sqrt(math.dist(p, q)) for p, q in ((a, b), (b, c), (c, d)))
    m = [bc * ((v-u)/ab - (w-u)/(ab+bc) + (w-v)/bc) for u, v, w in zip(a, b, c)]
    n = [bc * ((w-v)/bc - (z-v)/(bc+cd) + (z-w)/cd) for v, w, z in zip(b, c, d)]
    p = [3*(w-v) - 2*i - j for v, w, i, j in zip(b, c, m, n)]
    q = [2*(v-w) + i + j for v, w, i, j in zip(b, c, m, n)]

    def sample(u: float) -> tuple[Point, float]:
        x, y = (v + u*(i + u*(j + u*k)) for v, i, j, k in zip(b, m, p, q))
        dx, dy = (i + u*(2*j + 3*u*k) for i, j, k in zip(m, p, q))
        return (x, y), math.degrees(math.atan2(dy, dx))
    return sample


def koi_timeline(slots: list[Slot]) -> Timeline:
    duration = min(28.0, 13.5 + len(slots) * .18)
    if not slots:
        return Timeline(duration, [], [])
    knots = pond_route(slots)
    points = [p for p, _ in knots]
    first, second, previous, last = points[0], points[1], points[-2], points[-1]
    padded = [(2*first[0]-second[0], 2*first[1]-second[1]), *points,
              (2*last[0]-previous[0], 2*last[1]-previous[1])]
    distances, bearings, positions = [], [], []
    arrivals = []
    for i, (_, slot) in enumerate(knots[1:]):
        curve = spline_segment(*padded[i:i+4])
        # Invert a local arc-length table before thinning to CSS frames.
        dense = [curve(j / 64)[0] for j in range(65)]
        lengths = [0.]
        for a, b in zip(dense, dense[1:]):
            lengths.append(lengths[-1] + math.dist(a, b))
        length = lengths[-1]
        count = max(5, math.ceil(length / 2))
        base = distances[-1] if distances else 0.
        j = 1
        for k in range(0 if i == 0 else 1, count + 1):
            target = length * k / count
            while j < 64 and lengths[j] < target:
                j += 1
            f = (target - lengths[j-1]) / (lengths[j] - lengths[j-1])
            pos, angle = curve((j - 1 + f) / 64)
            if bearings:
                angle = bearings[-1] + (angle - bearings[-1] + 180) % 360 - 180
            bearings.append(angle)
            distances.append(base + target)
            positions.append(pos)
        if slot is not None:
            arrivals.append((len(positions) - 1, slot))
    times = [duration * s / distances[-1] for s in distances]
    # Average neighboring tangent bearings over the length of the front body.
    # Distances (instead of indices) keep the angular filter uniform across knots.
    def bearing_at(distance: float) -> float:
        j = min(len(distances)-1, max(1, bisect_left(distances, distance)))
        f = max(0., min(1., (distance-distances[j-1]) / (distances[j]-distances[j-1])))
        return bearings[j-1] + f * (bearings[j]-bearings[j-1])

    angles = [sum(bearing_at(d + k) * (13 - abs(k)) for k in range(-12, 13)) / 169
              for d in distances]
    angles = [(angles[max(0, i-1)] + 2*a + angles[min(len(angles)-1, i+1)]) / 4
              for i, a in enumerate(angles)]
    # Keep the hit frames and enough intermediate poses to bound both linear
    # interpolation error and angular steps, including on a long shallow curve.
    keep = {0, len(times)-1, *(i for i, _ in arrivals)}
    def refine(lo: int, hi: int) -> None:
        if hi <= lo + 1:
            return
        x, y = positions[lo]
        dx, dy = positions[hi][0] - x, positions[hi][1] - y
        da = angles[hi] - angles[lo]
        best, split = 0., (lo + hi) // 2
        for i in range(lo+1, hi):
            f = (times[i]-times[lo]) / (times[hi]-times[lo])
            error = max(math.dist(positions[i], (x+f*dx, y+f*dy)) / .40,
                        abs(angles[i] - angles[lo] - f*da) / 2.2)
            if error > best:
                best, split = error, i
        if best <= 1 and abs(da) <= 18 and distances[hi] - distances[lo] <= 18:
            return
        if best <= 1:
            split = (lo+hi)//2
        keep.add(split)
        refine(lo, split)
        refine(split, hi)
    anchors = sorted(keep)
    for lo, hi in zip(anchors, anchors[1:]):
        refine(lo, hi)
    route = [(times[i], positions[i], angles[i]) for i in sorted(keep)]
    return Timeline(duration, [Hit(times[i], slot, 0) for i, slot in arrivals], route)


def pct(at: float, duration: float) -> str:
    return f"{100 * at / duration:.5f}".rstrip("0").rstrip(".") + "%"


def translations(name: str, route: list[Waypoint], duration: float, horizontal: bool = False) -> str:
    frames = [(0.0, route[0][1]), *route, (duration, route[-1][1])]
    # Keep holds and corners. Repeated positions at the same rounded time share a frame.
    positions = {}
    for at, (x, y) in frames:
        positions[pct(at, duration)] = (
            f"translateX({x:.2f}px)" if horizontal else f"translate({x:.2f}px,{y:.2f}px)"
        )
    return f"@keyframes {name}{{" + "".join(
        f"{at}{{transform:{position}}}" for at, position in positions.items()
    ) + "}"


def koi_motion(name: str, route: list[tuple[float, Point, float]], duration: float) -> str:
    return f"@keyframes {name}{{" + "".join(
        f"{pct(at, duration)}{{transform:translate({x:.2f}px,{y:.2f}px) rotate({angle:.2f}deg)}}"
        for at, (x, y), angle in route
    ) + "}"


KOI_SWIM_CSS = """
.joint{transform-origin:0 0;animation-duration:.94s;animation-timing-function:ease-in-out;animation-iteration-count:infinite}
.head{animation-name:head-yaw;animation-delay:-.45s}
.mid{animation-name:body-wave;animation-delay:-.15s}
.tail{animation-name:tail-wag;animation-delay:-.30s}
.oar{animation-name:fin-row;animation-delay:-.18s}
.oar.far{animation-delay:-.28s}
@keyframes head-yaw{0%,100%{transform:rotate(-3.5deg)}50%{transform:rotate(3.5deg)}}
@keyframes body-wave{0%,100%{transform:rotate(-11deg)}50%{transform:rotate(11deg)}}
@keyframes tail-wag{0%,100%{transform:rotate(21deg)}50%{transform:rotate(-21deg)}}
@keyframes fin-row{0%,100%{transform:rotate(-11deg)}50%{transform:rotate(11deg)}}
"""


def koi_art(t: dict[str, Any]) -> str:
    red = t["seal"]
    torso = "M12 0C11.4-1.8 9.2-3.7 6-4.5C2.4-5.5-1.6-5.1-4.3-3.5Q-6.2 0-4.3 3.5C-.9 5.4 3.6 5.3 6.5 4.3C9.5 3.2 11.5 1.6 12 0Z"
    return f"""<linearGradient id="pearl" x2=".12" y2="1">
  <stop stop-color="#847e70"/><stop offset=".18" stop-color="#e2d8c3"/>
  <stop offset=".45" stop-color="#fff9e9"/><stop offset=".7" stop-color="#f3e9d5"/><stop offset="1" stop-color="#a69b88"/>
</linearGradient>
<linearGradient id="veil" x2="1" y2=".28">
  <stop stop-color="#a1aaa5" stop-opacity=".66"/><stop offset=".46" stop-color="#faf2dc" stop-opacity=".86"/>
  <stop offset="1" stop-color="#c9b99e" stop-opacity=".93"/>
</linearGradient>
<clipPath id="mantle"><path d="{torso}"/></clipPath>
<g id="pectoral">
  <path d="M.8 0C-.2 1.6-3.1 5.5-6.1 5.8Q-7.3 5.6-6 3.5Q-4.3.4-1.6-.6Z" fill="url(#veil)" stroke="#837e70" stroke-width=".4"/>
  <path d="M-.3.2Q-2.3 3-5.7 5M-.8.1Q-3 2.1-5.8 3.8" fill="none" stroke="#8d8575" stroke-width=".32"/>
</g>
<g id="koi" stroke-linecap="round" stroke-linejoin="round">
 <path class="bow" transform="translate(-12 0)" d="M9-5.1Q14-3.1 14.6-.6M14.6.6Q14 3.1 9 5.1" fill="none" stroke="{t['mineral']}" stroke-width=".66"/>
 <g transform="translate(0 0)"><g class="joint head"><g transform="translate(-12 0)">
  <g transform="translate(-3 0)"><g class="joint mid">
   <g transform="translate(-9 0)"><g class="joint tail">
    <path d="M1.8-1.45Q-1.5-1.7-4-3.9Q-7.5-7.2-11.3-6.5Q-9.1-5.2-8.4-3.7Q-6.5-.7-4.8 0Q-7.3 1.6-8.6 3.8Q-9.6 5.9-11 6.8Q-7.8 7-4 3.9Q-1.5 1.6 1.8 1.5Q3.5 0 1.8-1.45Z" fill="url(#veil)" stroke="#8c887d" stroke-width=".42"/>
    <path d="M-3-2.5Q-6.7-6.6-10.7-6.4M-4.5 3.8Q-7.3 6.4-10 6.6" fill="none" stroke="{red}" opacity=".76" stroke-width=".64"/>
    <path d="M0-.7Q-5.8-2.4-9.3-5.7M-1.2-.6Q-5.3-1.7-7.7-4M-.7 1Q-5.5 2.2-9.4 5.9M-2 .8Q-4.8 1.6-7.5 3.8" fill="none" stroke="#837d72" stroke-width=".34"/>
   </g></g>
   <path d="M-2-2Q-3.3-4.6-6.4-5.3Q-6-3.2-4-1.8M-2 2Q-3 4.5-6.5 5.2Q-5.8 3.2-4 1.7" fill="url(#veil)" stroke="#999080" stroke-width=".35"/>
   <path d="M2.1-3.3C-1.5-5.4-5.1-2.2-9.7-1.5Q-11.1 0-9.7 1.5C-6.1 1.8-2.7 4.4.4 4.05Q4.3 3.3 3.7-.3Q3.6-2.6 2.1-3.3Z" fill="url(#pearl)" stroke="#938b79" stroke-width=".48"/>
   <path d="M-2.8-2.7Q-4.5-2.6-6.1-1.5Q-7 .2-5.4.5Q-3.8-.2-3.1 1.3Q-1.4.9-1.5-.8Z" fill="{red}"/>
  </g></g>
  <g transform="translate(3 3.6)"><g class="joint oar"><use href="#pectoral"/></g></g>
  <g transform="translate(3 -3.6)"><g transform="scale(1 -1)"><g class="joint oar far"><use href="#pectoral"/></g></g></g>
  <path d="{torso}" fill="url(#pearl)" stroke="#807968" stroke-width=".55"/>
  <g clip-path="url(#mantle)">
   <path d="M10.4-.1C10.3-1.7 9.1-2.5 7.7-2.1C6.5-2.5 5.3-1.4 5.6-.1Q5.3 1.8 7 2.1C8.5 2.8 10.5 1.4 10.4-.1Z" fill="{red}"/>
   <path d="M2.6-5.2Q3.5-2.9 1.3-2Q-.2-1.6.4.1Q.2 2.4-1.5 1.8Q-3.1.5-4.8 2.5L-6-3.4Q-2.2-4.9 2.6-5.2Z" fill="{red}"/>
   <path d="M-.9 2.6Q.6 1.7 1.5 2.9Q.8 3.9-.4 3.7Z" fill="#413c36"/>
   <path d="M3.9-.3Q1.5-1.5-3.5-.8Q-.8.6 2.3.4Z" fill="#eee6d2" opacity=".81" stroke="#948876" stroke-width=".32"/>
  </g>
  <g fill="#302e29"><ellipse cx="8.9" cy="-2.65" rx=".83" ry=".57"/><ellipse cx="8.9" cy="2.65" rx=".83" ry=".57"/></g>
  <g fill="#fffaf0"><circle cx="9.17" cy="-2.78" r=".23"/><circle cx="9.17" cy="2.5" r=".23"/></g>
  <path d="M11.1-.95Q13.1-1.25 12.9-2.85M11.1.95Q13 1.45 12.75 2.9" fill="none" stroke="#a09683" stroke-width=".45"/>
 </g></g></g>
</g>
<filter id="pond-shadow" x="-40%" y="-80%" width="180%" height="260%" color-interpolation-filters="sRGB">
 <feGaussianBlur in="SourceAlpha" stdDeviation="1.05"/>
</filter>"""


def water_art(t: dict[str, Any]) -> str:
    return f"""<g id="splash-burst" fill="none" stroke-linecap="round">
  <path d="M-2-4Q-3-6-4.7-6.8M2.4-4.2Q3-6.6 4.4-7.2M4.7-1.1Q7-2.3 8.3-1.6M2.6 3.6Q4.6 5 4.7 6.2M-3.4 3Q-5.1 4.6-6.3 4.5M-4.2-.5Q-6.2-1.3-7.6-.7" stroke="{t['mineral']}" stroke-width=".95"/>
  <path d="M-4.9-7l-.6-.3M4.4-7.3l.4-.6M8.5-1.7l.7.2M4.8 6.4v.6M-6.4 4.5h-.6M-7.8-.6l-.6.2" stroke="#d1e5df" stroke-width="1.15"/>
</g>
<g id="wake-trace" fill="none" stroke="{t['mineral']}" stroke-linecap="round">
  <path d="M3-3Q.8-5.7-4.2-7.5M2.2 3.5Q-.8 6-4.6 6.8" stroke-width=".77"/>
  <path d="M-5.8-7.7l-.9-.25M-5.5 7l-1 .18" stroke-width="1.15"/>
</g>"""


def water_css(duration: float) -> str:
    rules = []
    for name, seconds, start, finish, opacity in (
        ("outer-ring", .78, "r:3.5px", "r:16.5px", .72),
        ("inner-ring", .62, "r:2px", "r:10.5px", .85),
        ("spray", .52, "transform:scale(.28)", "transform:scale(1.32)", .9),
    ):
        rules.append(f"@keyframes {name}{{0%{{{start};opacity:{opacity}}}"
                     f"{pct(seconds, duration)},100%{{{finish};opacity:0}}}}")
    return "\n".join(rules) + """
.touch{opacity:0;transform-origin:0 0;animation:var(--water) var(--cycle) ease-out var(--hit) infinite}
.bow{animation:bow-breath .94s ease-in-out infinite alternate}
@keyframes bow-breath{from{opacity:.18}to{opacity:.45}}
.wake-trace{transform-origin:0 0;animation:wake-beat .94s ease-out var(--beat) infinite}
@keyframes wake-beat{0%{transform:scale(.82);opacity:.1}45%{opacity:.42}100%{transform:scale(1.24);opacity:.06}}
"""


def render_ink_pulse(cells: dict[Slot, int], mode: str, plan: Timeline) -> str:
    t = THEMES[mode]
    height, bar_y = 176, 146
    duration, hits = plan.duration, plan.hits
    css = [
        f"svg{{--cycle:{duration:.5f}s}}",
        ".e{animation:var(--event) var(--cycle) step-end infinite}",
        ".move{animation:var(--move) var(--cycle) linear var(--lag,0s) infinite backwards}",
        KOI_SWIM_CSS,
        water_css(duration),
        ".actor{animation:presence var(--cycle) linear infinite}",
    ]
    empty = [
        f'<use href="#cell" x="{GRID_X + col * PITCH:.1f}" y="{GRID_Y + row * PITCH:.1f}"/>'
        for col in range(GRID_COLS) for row in range(GRID_ROWS)
    ]
    active, progress, actors, cursor, water = [], [], [], [], []
    for n, hit in enumerate(hits):
        time = pct(hit.at, duration)
        x, y = center(hit.slot)
        level = cells[hit.slot]
        css.append(f"@keyframes e{n}{{0%{{opacity:var(--off,0)}}{time},100%{{opacity:var(--on,1)}}}}")
        active.append(f'<circle class="e" style="--event:e{n};--off:1;--on:0" cx="{x:.1f}" cy="{y:.1f}" r="1.45" fill="{t["levels"][2]}"/>')
        active.append(
            f'<use class="e" href="#square" x="{x - 6:.1f}" y="{y - 6:.1f}" '
            f'fill="{t["levels"][level]}" style="--event:e{n}"/>'
        )
        water.append(
            f'<g transform="translate({x:.1f} {y:.1f})" fill="none" stroke="{t["mineral"]}" style="--hit:{hit.at:.6f}s">'
            '<circle class="touch" style="--water:outer-ring" r="3.5" stroke-width=".69"/>'
            f'<circle class="touch" style="--water:inner-ring;--hit:{hit.at+.11:.6f}s" r="2" stroke-width=".84"/>'
            f'<g transform="rotate({n * 137 % 360})"><g class="touch" style="--water:spray"><use href="#splash-burst"/></g></g></g>'
        )
        step = GRID_W / len(hits)
        start = GRID_X + n * step
        color = t["levels"][level]
        progress.append(
            f'<rect class="e" x="{start:.4f}" y="{bar_y}" width="{step:.4f}" height="14" '
            f'fill="{color}" style="--event:e{n}"/>'
        )
        cursor.append((hit.at, (start + step, bar_y + 7)))
    if hits:
        fade_in = pct(.40, duration)
        fade_out = pct(duration, duration)
        css.append(
            f"@keyframes presence{{0%{{opacity:0}}{fade_in},{pct(hits[-1].at, duration)}"
            f"{{opacity:1}}{fade_out}{{opacity:0}}}}"
        )
    if plan.route:
        route = plan.route
        name = "brush0"
        css.append(koi_motion(name, route, duration))
        for lag, gain in ((.24, .86), (.50, .63), (.78, .40)):
            actors.append(
                f'<g class="actor"><g class="move" style="--move:{name};--lag:{lag}s">'
                f'<g transform="translate(-31 0) scale({1 + lag:.2f})" opacity="{gain}">'
                f'<g class="wake-trace" style="--beat:-{lag}s"><use href="#wake-trace"/></g></g></g></g>'
            )
        actors.append(
            f'<g class="actor"><g class="move" style="--move:{name}">'
            '<g transform="translate(1.5 4)" opacity=".22" filter="url(#pond-shadow)"><use href="#koi"/></g>'
            '<use href="#koi"/></g></g>'
        )
    bar_finish = ""
    if hits:
        css.append(translations("tip", [(0, (GRID_X, bar_y + 7)), *cursor], duration))
        bar_finish = f'<g class="actor"><circle class="move" style="--move:tip" r="3.5" fill="{t["seal"]}"/></g>'
    css.append(
        "@media(prefers-reduced-motion:reduce){.e{animation:none;opacity:var(--on,1)}"
        ".touch,.actor,.wake-trace,.bow{display:none}.touch,.move,.joint,.wake-trace,.bow{animation:none}}"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="{height}" viewBox="0 0 840 {height}" role="img">
<defs>
{koi_art(t)}
{water_art(t)}
<rect id="square" width="12" height="12" rx="3.2"/>
<use id="cell" href="#square" fill="{t['levels'][0]}" stroke="{t['l0_stroke']}" stroke-width=".5"/>
<clipPath id="bar"><rect x="{GRID_X}" y="{bar_y}" width="{GRID_W}" height="14" rx="7"/></clipPath>
<style>
{chr(10).join(css)}
</style>
</defs>
{chr(10).join(empty)}
{chr(10).join(active)}
{chr(10).join(water)}
{chr(10).join(actors)}
<rect x="{GRID_X}" y="{bar_y}" width="{GRID_W}" height="14" rx="7" fill="{t['levels'][0]}" stroke="{t['l0_stroke']}" stroke-width=".5"/>
<g clip-path="url(#bar)" shape-rendering="crispEdges">
{chr(10).join(progress)}
{bar_finish}
</g>
</svg>
"""


NAV_PLAQUES = {
    "monitor": (FLAGSHIP_REPO, "sans-600"),
    "demo": ("在线试玩", "cjk-serif-400"),
    "dsh": ("dsh-tray", "sans-600"),
    "hrig": ("HRIG", "sans-600"),
}


def render_nav(key: str, mode: str) -> str:
    label, font = NAV_PLAQUES[key]
    t = THEMES[mode]
    at = GlyphAtlas(f"nv{t['suffix']}_")
    label_width = at.measure(label, font, 16, .015)
    gap, arrow_width, padding = 8, 8, 15
    content_width = label_width + gap + arrow_width
    width = math.ceil(content_width + 2 * padding)
    label_x = (width - content_width) / 2
    arrow_x = label_x + label_width + gap
    solid = key == "demo"
    ink = t["seal_text"] if solid else t["ink_deep"]
    text = at.text(label, label_x, 25.4, font, 16, ink, tracking=.015)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="40" viewBox="0 0 {width} 40" role="img" aria-label="{esc(label)} ↗">
<defs>
{at.defs_xml()}
</defs>
<rect x=".5" y="3" width="{width - 1}" height="34" rx="17" fill="{t['seal'] if solid else t['paper']}" stroke="{t['seal'] if solid else t['rule_strong']}" stroke-width="1"/>
{text}
<path transform="translate({arrow_x:.2f} 16)" d="M0 8 8 0M2 0h6v6" fill="none" stroke="{ink}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


THEME_MODES = ("light", "dark")
PROFILE_SPREADS = (("scroll", render_scroll), ("flagship", render_flagship))


def write_svg(directory: Path, stem: str, mode: str, svg: str) -> Path:
    output = directory / f"{stem}-{mode}.svg"
    output.write_text(svg, encoding="utf-8", newline="\n")
    return output


def write_all_assets(data: dict[str, Any], directory: Path = ASSETS_DIR) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    written = [
        write_svg(directory, stem, mode, renderer(data, mode))
        for stem, renderer in PROFILE_SPREADS for mode in THEME_MODES
    ]
    written.extend(
        write_svg(directory, f"nav-{key}", mode, render_nav(key, mode))
        for key in NAV_PLAQUES for mode in THEME_MODES
    )
    cells = active_cells(data)
    plan = koi_timeline(sorted(cells))
    written.extend(
        write_svg(directory, "ink-pulse", mode, render_ink_pulse(cells, mode, plan))
        for mode in THEME_MODES
    )
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Lyl101010 Chinese ink-wash GitHub profile SVGs.")
    parser.add_argument("--username", default=os.environ.get("GITHUB_USERNAME", DEFAULT_USERNAME))
    parser.add_argument("--from-snapshot", action="store_true")
    parser.add_argument("--force-date", action="store_true")
    parser.add_argument("--preview-all", action="store_true")
    parser.add_argument("--preview-dir", type=Path, default=ROOT / "preview")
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
        if not args.preview_all:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            SNAPSHOT_PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )

    if args.preview_all:
        files = write_all_assets(data, args.preview_dir)
        manifest = {"files": [{"path": p.name, "bytes": p.stat().st_size} for p in files]}
        (args.preview_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"Rendered {len(files)} preview SVGs and manifest.json in {args.preview_dir}")
        return 0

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

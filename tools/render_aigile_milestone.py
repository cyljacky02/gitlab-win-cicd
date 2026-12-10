"""Build the editable Aigile milestone review deck in the existing Journey / Midterm / POC house style.

Source: docs/presentations/aigile-milestone-review/deck.json
Every slide shape is a native, editable PowerPoint object; screenshot and admin slots are dashed placeholders.
Historical decks and shared renderers are never modified.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation

import render_midterm_report as midterm
import render_poc_review as theme
from render_poc_review import (BLUE, INK, LINE, MINT, MUTED, ORANGE, PAPER,
                               SAND, SKY, TEAL, WHITE, W, H)

ROOT = Path(__file__).resolve().parents[1]
SLIDES = ROOT / 'docs/presentations'
SOURCE = SLIDES / 'aigile-milestone-review/deck.json'
STEM = 'aigile-milestone-review'
PLACEHOLDER = '#F4F4EF'
PLACEHOLDER_STROKE = '#8FA3AD'
ACCENTS = {'blue': (BLUE, SKY), 'teal': (TEAL, MINT), 'orange': (ORANGE, SAND)}
KINDS = (
    'cover',
    'repo-lineage',
    'landing-poc',
    'dev-poc-flow',
    'feature-grid',
    'lanes',
    'platform-vision',
    'platform-arch',
    'ops-automation',
    'roadmap',
)


def colors(item):
    return ACCENTS[item.get('accent', 'blue')]


def photo_icon(s, x, y, size=40, color=MUTED):
    """Simple geometric camera/image frame line icon for screenshot placeholders."""
    k = size / 48
    s.box(x + 4 * k, y + 10 * k, 40 * k, 28 * k, WHITE, color, radius=5 * k)
    s.circle(x + 15 * k, y + 19 * k, 3.2 * k, color)
    s.path(
        [
            (x + 8 * k, y + 34 * k),
            (x + 20 * k, y + 23 * k),
            (x + 28 * k, y + 30 * k),
            (x + 34 * k, y + 25 * k),
            (x + 41 * k, y + 34 * k),
        ],
        color,
        2 * k,
        role='icon',
    )


# ---------------------------------------------------------------- 01 cover
def cover(s, d):
    s.text(d['title'], 36, 146, 720, 54, INK, True, h=74, role='title')
    s.text(d['subtitle'], 36, 236, 720, 26, TEAL, True, h=38)
    s.path([(36, 304), (122, 304)], ORANGE, 3)
    s.text(d['context'], 36, 326, 710, 19, MUTED, h=72)
    s.box(792, 124, 372, 386, WHITE, LINE)
    for i, item in enumerate(d['items']):
        y = 152 + i * 116
        color, tint = colors(item)
        if i:
            s.path([(814, y - 16), (1142, y - 16)], LINE, 1)
        s.box(818, y + 8, 56, 56, tint, radius=12)
        theme.icon(s, item['icon'], 827, y + 17, 38, color, tint)
        s.text(item['title'], 894, y + 2, 246, 22, INK, True, h=31)
        s.text(item['body'], 894, y + 38, 246, 16.5, MUTED, h=48)


# ---------------------------------------------------------------- 02 repo-lineage
def repo_lineage(s, d):
    # Top flow strip illustrating the branch lineage from v1.0.7 -> sync -> new fork PRs.
    strip_y = 176
    s.box(36, strip_y, 1128, 46, '#EEF3F4', LINE, radius=12)
    stages = [
        (56, 240, '共同基線 v1.0.7 分流', BLUE, SKY),
        (376, 344, '12/04 同步討論 → 企業功能回流主線', ORANGE, SAND),
        (800, 344, '新分支 Sync + PR 回饋上游 v2.0.x', TEAL, MINT),
    ]
    for idx, (x, w, label, color, tint) in enumerate(stages):
        s.box(x, strip_y + 8, w, 30, tint, radius=14)
        s.text(label, x + 8, strip_y + 12, w - 16, 14.5, color, True, h=22, align='center')
        if idx < len(stages) - 1:
            nx = stages[idx + 1][0]
            s.path([(x + w + 10, strip_y + 23), (nx - 10, strip_y + 23)],
                   MUTED, 2, arrow=True, role=f'lineage-step-{idx + 1}')

    gap = 18
    card_w = (1128 - gap * 2) / 3
    card_y, card_h = 238, 326
    for i, repo in enumerate(d['repos']):
        x = 36 + i * (card_w + gap)
        color, tint = colors(repo)
        s.box(x, card_y, card_w, card_h, WHITE, LINE)
        s.box(x, card_y, card_w, 6, color, radius=3)
        s.box(x + 18, card_y + 22, 44, 44, tint, radius=10)
        theme.icon(s, repo['icon'], x + 23, card_y + 27, 34, color, tint)
        s.text(repo['role'], x + 74, card_y + 20, card_w - 92, 16, color, True, h=23)
        s.text(repo['name'], x + 74, card_y + 44, card_w - 92, 15.5, INK, True, h=23)

        # Owner + status pill
        s.box(x + 18, card_y + 80, card_w - 36, 30, tint, radius=10)
        s.text(f"{repo['owner']}｜{repo['status']}", x + 26, card_y + 85, card_w - 52,
               14, color, True, h=21, align='center')

        s.path([(x + 18, card_y + 122), (x + card_w - 18, card_y + 122)], LINE, 1)

        py = card_y + 134
        for pt in repo['points']:
            s.circle(x + 25, py + 11, 3.5, color)
            used = s.text(pt, x + 38, py, card_w - 56, 15.5, INK, h=56)
            py += max(50, used + 12)


# ---------------------------------------------------------------- 03 landing-poc
def landing_poc(s, d):
    # Top environment bar
    env = d['env']
    s.box(36, 174, 1128, 72, WHITE, LINE, radius=14)
    s.box(36, 174, 212, 72, SKY, radius=14)
    theme.icon(s, 'server', 50, 193, 34, BLUE, SKY)
    s.text(env['tag'], 92, 187, 148, 16, BLUE, True, h=46)
    col_w = 292
    for i, item in enumerate(env['items']):
        x = 266 + i * col_w
        if i:
            s.path([(x - 12, 188), (x - 12, 232)], LINE, 1)
        s.text(item['label'], x, 184, col_w - 22, 13.5, MUTED, True, h=20)
        s.text(item['value'], x, 207, col_w - 22, 16, INK, True, h=28)

    # Two tracks
    gap = 18
    w = (1128 - gap) / 2
    y, h = 262, 196
    for i, item in enumerate(d['tracks']):
        x = 36 + i * (w + gap)
        color, tint = colors(item)
        s.box(x, y, w, h, WHITE, LINE)
        s.box(x, y, w, 6, color, radius=3)
        s.box(x + 18, y + 18, 42, 42, tint, radius=10)
        theme.icon(s, item['icon'], x + 23, y + 23, 32, color, tint)
        s.text(item['tag'], x + 72, y + 17, w - 92, 15, color, True, h=21)
        s.text(item['title'], x + 72, y + 40, w - 92, 21, INK, True, h=30)
        s.text(item['body'], x + 20, y + 80, w - 40, 16.5, MUTED, h=52)
        s.box(x + 16, y + h - 54, w - 32, 42, tint, radius=10)
        s.text(item['benefit'], x + 26, y + h - 45, w - 52, 15, color, True, h=24)

    # Bottom cross-dept bar
    cd = d['cross_dept']
    color, tint = colors(cd)
    s.box(36, 474, 1128, 92, WHITE, LINE)
    s.box(36, 474, 8, 92, color, radius=4)
    s.box(58, 496, 48, 48, tint, radius=12)
    theme.icon(s, cd['icon'], 64, 502, 36, color, tint)
    s.text(cd['title'], 122, 486, 1020, 19.5, color, True, h=27)
    s.text(cd['body'], 122, 517, 1020, 16, INK, h=44)


# ---------------------------------------------------------------- 04 dev-poc-flow
def dev_poc_flow(s, d):
    # Left side: 4 vertical connected steps
    left_x, left_w = 36, 540
    step_h, step_gap = 85, 13
    start_y = 178
    for i, step in enumerate(d['steps']):
        y = start_y + i * (step_h + step_gap)
        color, tint = colors(step)
        s.box(left_x, y, left_w, step_h, WHITE, LINE, radius=12)
        s.box(left_x, y, 7, step_h, color, radius=3)
        s.circle(left_x + 42, y + step_h / 2, 19, tint, color)
        s.text(step['num'], left_x + 22, y + step_h / 2 - 11, 40, 16, color, True, h=22, align='center')
        s.text(step['title'], left_x + 74, y + 10, left_w - 90, 19, INK, True, h=26)
        s.text(step['body'], left_x + 74, y + 39, left_w - 90, 15.5, MUTED, h=42)
        if i + 1 < len(d['steps']):
            cx = left_x + 42
            s.path([(cx, y + step_h + 1), (cx, y + step_h + step_gap - 1)],
                   color, 2.2, arrow=True, role=f'poc-flow-{i + 1}')

    # Right side: 2 generous dashed photo placeholders
    rx, rw = 600, 564
    ph_h, ph_gap = 180, 16
    for i, ph in enumerate(d['placeholders']):
        py = start_y + i * (ph_h + ph_gap)
        s.box(rx, py, rw, ph_h, PLACEHOLDER, PLACEHOLDER_STROKE, radius=14, dashed=True)
        photo_icon(s, rx + rw / 2 - 22, py + 28, 44, MUTED)
        s.text(ph['title'], rx + 24, py + 84, rw - 48, 18.5, INK, True, h=28, align='center')
        s.text(ph['hint'], rx + 30, py + 116, rw - 60, 15, MUTED, h=46, align='center')


# ---------------------------------------------------------------- 05 feature-grid
def feature_grid(s, d):
    gap_x, gap_y = 18, 18
    cols = 3
    w = (1128 - gap_x * (cols - 1)) / cols
    h = 182
    start_y = 182
    for i, item in enumerate(d['items']):
        col, row = i % cols, i // cols
        x = 36 + col * (w + gap_x)
        y = start_y + row * (h + gap_y)
        color, tint = colors(item)
        s.box(x, y, w, h, WHITE, LINE)
        s.box(x, y, w, 6, color, radius=3)
        s.box(x + 18, y + 20, 42, 42, tint, radius=10)
        theme.icon(s, item['icon'], x + 23, y + 25, 32, color, tint)
        # Status badge pill on top right
        theme.pill(s, item['badge'], x + w - 122, y + 24, 104, TEAL, MINT, size=13)
        s.text(item['title'], x + 18, y + 74, w - 36, 20, INK, True, h=28)
        s.text(item['body'], x + 18, y + 108, w - 36, 16, MUTED, h=64)


# ---------------------------------------------------------------- 06 lanes
def lanes(s, d):
    for i, item in enumerate(d['items']):
        y = 184 + 125 * i
        color, tint = colors(item)
        s.box(36, y, 1128, 109, WHITE, LINE)
        s.box(36, y, 248, 109, tint, radius=14)
        theme.icon(s, item['icon'], 50, y + 37, 34, color, tint)
        s.text(item['title'], 94, y + 38, 180, 21, color, True, h=32)
        s.text(item['body'], 306, y + 18, 832, 19.5, INK, True, h=52)
        s.text(item['benefit'], 306, y + 72, 832, 16, MUTED, h=28)


# ---------------------------------------------------------------- 07 admin-placeholder
def admin_placeholder(s, d):
    n = len(d['slots'])
    gap = 18
    w = (1128 - gap * (n - 1)) / n
    y, h = 186, 368
    for i, slot in enumerate(d['slots']):
        x = 36 + i * (w + gap)
        color, tint = colors(slot)
        s.box(x, y, w, h, PLACEHOLDER, color, radius=14, dashed=True)
        theme.pill(s, slot['tag'], x + 20, y + 24, 128, color, tint, size=14)
        s.text(slot['title'], x + 20, y + 74, w - 40, 22, INK, True, h=60)
        s.path([(x + 20, y + 144), (x + w - 20, y + 144)], LINE, 1, dashed=True)
        s.text(slot['body'], x + 20, y + 162, w - 40, 17, MUTED, h=120)
        s.box(x + 20, y + h - 54, w - 40, 36, WHITE, LINE, radius=10, dashed=True)
        s.text('可於 PowerPoint 直接編輯替換', x + 28, y + h - 46, w - 56, 14,
               MUTED, h=22, align='center')


# ---------------------------------------------------------------- 08 platform-arch
def platform_arch(s, d):
    gap = 20
    w = (1128 - gap) / 2
    y, h = 178, 386
    for i, key in enumerate(('left', 'right')):
        col = d[key]
        x = 36 + i * (w + gap)
        color, tint = colors(col)
        s.box(x, y, w, h, WHITE, LINE)
        s.box(x, y, w, 6, color, radius=3)
        s.box(x + 20, y + 20, 44, 44, tint, radius=10)
        theme.icon(s, col['icon'], x + 25, y + 25, 34, color, tint)
        s.text(col['tag'], x + 76, y + 19, w - 96, 15, color, True, h=21)
        s.text(col['title'], x + 76, y + 42, w - 96, 21.5, INK, True, h=30)

        by = y + 84
        for j, b in enumerate(col['bullets']):
            s.box(x + 18, by, w - 36, 86, '#F8FAF9' if j % 2 else tint, LINE if j % 2 else None, radius=10)
            s.text(b['head'], x + 32, by + 10, w - 64, 16, color, True, h=22)
            s.text(b['body'], x + 32, by + 35, w - 64, 15.5, INK, h=46)
            by += 96


# ---------------------------------------------------------------- 09 platform-vision
def platform_vision(s, d):
    # Left panel: maintenance cycle
    lx, ly, lw, lh = 36, 178, 430, 386
    cyc = d['cycle']
    c_color, c_tint = colors(cyc)
    s.box(lx, ly, lw, lh, WHITE, LINE)
    s.box(lx, ly, lw, 6, c_color, radius=3)
    s.text(cyc['tag'], lx + 20, ly + 20, lw - 40, 19, c_color, True, h=28)
    for i, item in enumerate(cyc['items']):
        iy = ly + 62 + i * 102
        s.box(lx + 18, iy, lw - 36, 88, c_tint if i == 0 else '#F8FAF9', LINE, radius=11)
        s.box(lx + 30, iy + 22, 42, 42, WHITE, c_color, radius=10)
        theme.icon(s, item['icon'], lx + 35, iy + 27, 32, c_color, c_tint)
        s.text(item['title'], lx + 84, iy + 12, lw - 114, 18, INK, True, h=26)
        s.text(item['body'], lx + 84, iy + 41, lw - 114, 15.5, MUTED, h=42)
        if i < len(cyc['items']) - 1:
            s.path([(lx + 51, iy + 89), (lx + 51, iy + 101)], c_color, 2, arrow=True, role=f'cycle-{i + 1}')

    # Right panel: multi-workspace blueprint
    rx, ry, rw, rh = 486, 178, 678, 386
    ws = d['workspaces']
    w_color, w_tint = colors(ws)
    s.box(rx, ry, rw, rh, WHITE, LINE)
    s.box(rx, ry, rw, 6, w_color, radius=3)
    s.text(ws['tag'], rx + 22, ry + 20, rw - 44, 19, w_color, True, h=28)

    # Shared platform bar at top
    s.box(rx + 22, ry + 58, rw - 44, 54, SKY, BLUE, radius=11)
    theme.icon(s, 'server', rx + 36, ry + 69, 32, BLUE, SKY)
    s.text(ws['platform'], rx + 80, ry + 73, rw - 116, 16.5, BLUE, True, h=26)

    # Branching connectors to 3 department workspace cards
    card_gap = 14
    cw = (rw - 44 - card_gap * 2) / 3
    cy, ch = ry + 152, 212
    mid_x = rx + rw / 2
    for i, dept in enumerate(ws['depts']):
        cx = rx + 22 + i * (cw + card_gap)
        center = cx + cw / 2
        pts = (
            [(mid_x, ry + 114), (mid_x, cy - 4)]
            if abs(center - mid_x) < 2
            else [(mid_x, ry + 114), (mid_x, ry + 132), (center, ry + 132), (center, cy - 4)]
        )
        s.path(pts, BLUE, 2, arrow=True, role=f'ws-branch-{i + 1}')

        dc, dt = colors(dept)
        s.box(cx, cy, cw, ch, dt, dc, radius=12)
        s.text(dept['name'], cx + 12, cy + 16, cw - 24, 17.5, INK, True, h=48, align='center')
        s.box(cx + 16, cy + 74, cw - 32, 32, WHITE, dc, radius=14)
        s.text(dept['admin'], cx + 22, cy + 80, cw - 44, 14.5, dc, True, h=21, align='center')
        s.text(dept['scope'], cx + 12, cy + 122, cw - 24, 15, MUTED, h=72, align='center')


# ---------------------------------------------------------------- 10 ops-automation
def ops_automation(s, d):
    # Top daily Kanban card
    daily = d['daily']
    s.box(36, 174, 1128, 78, WHITE, LINE)
    s.box(36, 174, 8, 78, BLUE, radius=4)
    s.box(58, 191, 44, 44, SKY, radius=10)
    theme.icon(s, daily['icon'], 64, 197, 32, BLUE, SKY)
    s.text(daily['title'], 118, 184, 1020, 19.5, BLUE, True, h=28)
    s.text(daily['body'], 118, 216, 1020, 16, INK, h=28)

    # Middle 5-step horizontal flow for 123 email automation
    s.text(d['flow_title'], 36, 268, 1128, 19, INK, True, h=28)
    steps = d['steps']
    gap = 26
    w = (1128 - gap * (len(steps) - 1)) / len(steps)
    fy, fh = 306, 148
    for i, st in enumerate(steps):
        x = 36 + i * (w + gap)
        color, tint = colors(st)
        s.box(x, fy, w, fh, tint, color, radius=12)
        s.box(x + 14, fy + 14, 42, 26, color, radius=10)
        s.text(st['num'], x + 14, fy + 17, 42, 14, WHITE, True, h=20, align='center')
        s.text(st['title'], x + 14, fy + 52, w - 28, 18.5, INK, True, h=30)
        s.text(st['body'], x + 14, fy + 88, w - 28, 15.5, MUTED, h=50)
        if i + 1 < len(steps):
            s.path([(x + w + 3, fy + fh / 2), (x + w + gap - 4, fy + fh / 2)],
                   color, 2.2, arrow=True, role=f'ops-flow-{i + 1}')

    # Bottom value callout
    co = d['callout']
    color, tint = colors(co)
    s.box(36, 474, 1128, 88, WHITE, LINE)
    s.box(36, 474, 8, 88, color, radius=4)
    s.box(58, 495, 46, 46, tint, radius=11)
    theme.icon(s, co['icon'], 64, 501, 34, color, tint)
    s.text(co['title'], 120, 486, 1020, 19, color, True, h=27)
    s.text(co['body'], 120, 517, 1020, 16, INK, h=38)


# ---------------------------------------------------------------- 11 roadmap (Journey curved route)
def roadmap(s, d):
    ms = d['milestones']
    # Gentle ascending Journey-style curved route across 4 stops
    stops = [(168, 286), (456, 250), (744, 232), (1032, 198)]
    theme.route(s, stops[:2], TEAL, 11)
    theme.route(s, stops[1:3], BLUE, 11)
    theme.route(s, stops[2:], ORANGE, 11, dashed=True)

    gap = 18
    cw = (1128 - gap * 3) / 4
    cy, ch = 336, 224
    for i, (m, (nx, ny)) in enumerate(zip(ms, stops)):
        color, tint = colors(m)
        cx = 36 + i * (cw + gap)
        # Vertical guide from node down to card
        s.path([(nx, ny + 24), (nx, cy - 4)], color, 1.8, dashed=True, role=f'roadmap-drop-{i + 1}')
        theme.node(s, nx, ny, m['num'], color, radius=21)
        # Stage pill above node
        pw = 112
        theme.pill(s, m['stage'], nx - pw / 2, ny - 58, pw, color, tint, size=14)
        # Card below
        s.box(cx, cy, cw, ch, WHITE, LINE)
        s.box(cx, cy, cw, 6, color, radius=3)
        s.text(f"{m['num']}｜{m['title']}", cx + 16, cy + 24, cw - 32, 20, color, True, h=30)
        s.path([(cx + 16, cy + 68), (cx + cw - 16, cy + 68)], LINE, 1)
        s.text(m['body'], cx + 16, cy + 84, cw - 32, 16, INK, h=124)


BUILDERS = {
    'cover': cover,
    'repo-lineage': repo_lineage,
    'landing-poc': landing_poc,
    'dev-poc-flow': dev_poc_flow,
    'feature-grid': feature_grid,
    'lanes': lanes,
    'admin-placeholder': admin_placeholder,
    'platform-arch': platform_arch,
    'platform-vision': platform_vision,
    'ops-automation': ops_automation,
    'roadmap': roadmap,
}


def load_source(path=SOURCE):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    slides = data['slides']
    if slides[0]['kind'] != 'cover' or len({d['title'] for d in slides}) != len(slides):
        raise ValueError('Expected a cover and unique slide titles')
    if any(not d['notes'] or not d['source'] or not d['ribbon'] for d in slides):
        raise ValueError('Every slide requires notes, a source label and a takeaway')
    return data


def make_scenes(data):
    scenes = []
    for i, d in enumerate(data['slides']):
        s = midterm.page(d, i, data, cover=d['kind'] == 'cover')
        BUILDERS[d['kind']](s, d)
        color, tint = colors({'accent': d.get('ribbon_accent', 'teal')})
        theme.ribbon(s, d['ribbon'], color=color, fill=tint)
        scenes.append(s)
    return scenes


def save_pptx(data, scenes, path):
    theme.save_pptx(data, scenes, path)
    prs = Presentation(path)
    prs.core_properties.title = data['title']
    prs.core_properties.subject = 'Aigile 平台階段性回顧、落地 POC 與後續演進方向'
    prs.core_properties.author = 'Aigile adoption team'
    prs.core_properties.keywords = 'Aigile, POC, React, Multi-Workspace, 維運看板, 123客訴'
    prs.save(path)


def speaker_notes(data):
    parts = [f"# {data['title']}｜講者備註\n\n資料基準：{data['baseline']}。\n"]
    for i, d in enumerate(data['slides'], 1):
        parts.append(f"## {i:02d}｜{d['title']}\n\n{d['notes']}\n\n來源：{d['source']}\n")
    return '\n'.join(parts)


def verify_pdf(pdf, scenes):
    import pymupdf

    def norm(text):
        return re.sub(r'\s+', '', text)

    with pymupdf.open(pdf) as doc:
        if len(doc) != len(scenes):
            raise ValueError('PowerPoint export page count mismatch')
        for i, (page, scene) in enumerate(zip(doc, scenes), 1):
            visible = norm(page.get_text())
            for item in scene.items:
                if item['kind'] == 'text' and norm(item['value']) not in visible:
                    raise ValueError(f'PDF missing text on page {i}: {item["value"]}')


def _hex(color: str):
    c = color.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _dashed_line(draw: ImageDraw.ImageDraw, pts, fill, width_px, dash=14, gap=10):
    period = dash + gap
    phase = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dist = math.hypot(x2 - x1, y2 - y1)
        if dist < 1e-6:
            continue
        ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
        pos = 0.0
        while pos < dist:
            in_dash = phase < dash
            remain = (dash - phase) if in_dash else (period - phase)
            step = min(remain, dist - pos)
            if in_dash:
                draw.line(
                    [(x1 + ux * pos, y1 + uy * pos), (x1 + ux * (pos + step), y1 + uy * (pos + step))],
                    fill=fill,
                    width=width_px,
                )
            pos += step
            phase = (phase + step) % period


def _dashed_rect(draw: ImageDraw.ImageDraw, x0, y0, x1, y1, fill, width_px, dash=14, gap=10):
    _dashed_line(draw, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], fill, width_px, dash, gap)


def render_scene_image(scene, scale=2.0) -> Image.Image:
    """Rasterize a Scene directly with Pillow for visual verification when PowerPoint is unavailable."""
    img = Image.new('RGB', (round(W * scale), round(H * scale)), _hex(PAPER))
    draw = ImageDraw.Draw(img)
    font_cache: dict[tuple[float, bool], ImageFont.FreeTypeFont] = {}

    def get_font(size: float, bold: bool):
        key = (round(size * scale * 2) / 2, bold)
        if key not in font_cache:
            ttf = theme.FONT_DIR / ('msjhbd.ttc' if bold else 'msjh.ttc')
            font_cache[key] = ImageFont.truetype(str(ttf), max(8, round(size * scale * 1.0)))
        return font_cache[key]

    for item in scene.items:
        kind = item['kind']
        if kind == 'box':
            x0, y0 = item['x'] * scale, item['y'] * scale
            x1, y1 = (item['x'] + item['w']) * scale, (item['y'] + item['h']) * scale
            fill = _hex(item['fill'])
            stroke = _hex(item['stroke']) if item['stroke'] else None
            lw = max(1, round(1.3 * scale))
            if item['form'] == 'ellipse':
                draw.ellipse([x0, y0, x1, y1], fill=fill, outline=stroke, width=lw if stroke else 0)
            elif item['form'] == 'rect':
                draw.rectangle([x0, y0, x1, y1], fill=fill, outline=None if item['dashed'] else stroke, width=lw if stroke else 0)
                if stroke and item['dashed']:
                    _dashed_rect(draw, x0, y0, x1, y1, stroke, lw, round(8 * scale), round(5 * scale))
            else:
                rad = min(item['radius'] * scale, (x1 - x0) / 2, (y1 - y0) / 2)
                draw.rounded_rectangle(
                    [x0, y0, x1, y1],
                    radius=rad,
                    fill=fill,
                    outline=None if item['dashed'] else stroke,
                    width=lw if stroke else 0,
                )
                if stroke and item['dashed']:
                    _dashed_rect(draw, x0 + 1, y0 + 1, x1 - 1, y1 - 1, stroke, lw, round(8 * scale), round(5 * scale))
        elif kind == 'path':
            pts = [(px * scale, py * scale) for px, py in item['points']]
            col = _hex(item['color'])
            lw = max(1, round(item['thickness'] * scale))
            if item['dashed']:
                _dashed_line(draw, pts, col, lw, round(8 * scale), round(5 * scale))
            else:
                draw.line(pts, fill=col, width=lw, joint='curve')
            if item['arrow'] and len(pts) >= 2:
                (x1, y1), (x2, y2) = pts[-2], pts[-1]
                ang = math.atan2(y2 - y1, x2 - x1)
                alen = max(6, 5.5 * scale)
                p1 = (x2 - alen * math.cos(ang - 0.5), y2 - alen * math.sin(ang - 0.5))
                p2 = (x2 - alen * math.cos(ang + 0.5), y2 - alen * math.sin(ang + 0.5))
                draw.polygon([pts[-1], p1, p2], fill=col)
        elif kind == 'text':
            f = get_font(item['size'], item['bold'])
            col = _hex(item['color'])
            line_step = item['size'] * 1.27 * scale
            for idx, line in enumerate(item['lines']):
                if not line:
                    continue
                ty = item['y'] * scale + idx * line_step
                if item['align'] == 'center':
                    lw_px = f.getlength(line)
                    tx = item['x'] * scale + (item['w'] * scale - lw_px) / 2
                else:
                    tx = item['x'] * scale
                draw.text((tx, ty), line, font=f, fill=col)
    return img


def render_scene_previews(scenes, destination: Path, include_pdf: bool = False):
    images = []
    full_pages = []
    for n, sc in enumerate(scenes, 1):
        hi = render_scene_image(sc, scale=2.0)
        preview = hi.resize((1560, 878), Image.Resampling.LANCZOS)
        preview.save(destination / f'preview-{n:02d}.png')
        full_pages.append(preview)
        thumb = hi.resize((576, 324), Image.Resampling.LANCZOS)
        images.append(thumb)
    cols, rows = 3, math.ceil(len(images) / 3)
    sheet = Image.new('RGB', (cols * 600 + 24, rows * 362 + 24), _hex(PAPER))
    draw = ImageDraw.Draw(sheet)
    label_font = ImageFont.truetype(str(theme.FONT_DIR / 'msjhbd.ttc'), 16)
    for n, thumb in enumerate(images):
        x, y = 24 + (n % cols) * 600, 24 + (n // cols) * 362
        sheet.paste(thumb, (x, y))
        draw.text((x, y + 328), f'{n + 1:02d}', font=label_font, fill=_hex(INK))
    sheet.save(destination / 'overview.png')
    if include_pdf and full_pages:
        full_pages[0].save(
            destination / f'{STEM}.pdf',
            save_all=True,
            append_images=full_pages[1:],
            resolution=150.0,
        )


def build(source=SOURCE, output_dir=None, pptx_only=False, scene_preview=False):
    output = Path(output_dir or SOURCE.parent).resolve()
    if output.is_relative_to(SLIDES) and not output.is_relative_to(SOURCE.parent):
        raise ValueError('Refusing to write into another presentation directory')
    data = load_source(source)
    scenes = make_scenes(data)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aigile-milestone-') as tmp:
        stage = Path(tmp)
        pptx, pdf = stage / f'{STEM}.pptx', stage / f'{STEM}.pdf'
        save_pptx(data, scenes, pptx)
        (stage / 'speaker-notes.md').write_text(speaker_notes(data), encoding='utf-8')
        delivered = [pptx, stage / 'speaker-notes.md']
        if not pptx_only:
            if not scene_preview:
                proc = subprocess.run(
                    [
                        'powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                        '-File', str(ROOT / 'tools/export_presentation_pdf.ps1'),
                        '-InputPath', str(pptx), '-OutputPath', str(pdf),
                    ],
                    capture_output=True,
                    text=True,
                )
                if proc.returncode == 0 and pdf.is_file():
                    verify_pdf(pdf, scenes)
                    theme.previews(pdf, stage)
                    delivered.extend([pdf, stage / 'overview.png'])
                    delivered.extend(sorted(stage.glob('preview-*.png')))
                else:
                    print('Desktop PowerPoint unavailable; falling back to scene preview renderer.')
                    render_scene_previews(scenes, stage, include_pdf=True)
                    delivered.extend([pdf, stage / 'overview.png'])
                    delivered.extend(sorted(stage.glob('preview-*.png')))
            else:
                render_scene_previews(scenes, stage, include_pdf=True)
                delivered.extend([pdf, stage / 'overview.png'])
                delivered.extend(sorted(stage.glob('preview-*.png')))
        for generated in delivered:
            publishing = output / (generated.name + '.publishing')
            try:
                shutil.copyfile(generated, publishing)
                publishing.replace(output / generated.name)
            finally:
                publishing.unlink(missing_ok=True)
    print(f'Built {len(scenes)} slides: {output / pptx.name}')
    return scenes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--pptx-only', action='store_true')
    parser.add_argument('--scene-preview', action='store_true')
    args = parser.parse_args()
    build(args.source, args.output_dir, args.pptx_only, args.scene_preview)

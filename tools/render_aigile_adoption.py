"""Build the editable Aigile adoption deck in the existing Midterm / POC house style."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from pptx import Presentation

import render_midterm_report as midterm
import render_poc_review as theme
from render_poc_review import BLUE, INK, LINE, MINT, MUTED, ORANGE, SAND, SKY, TEAL, WHITE

ROOT = Path(__file__).resolve().parents[1]
SLIDES = ROOT / 'docs/presentations'
SOURCE = SLIDES / 'aigile-oss-adoption/deck.json'
STEM = 'aigile-oss-adoption'
ACCENTS = {'blue': (BLUE, SKY), 'teal': (TEAL, MINT), 'orange': (ORANGE, SAND)}


def colors(item):
    return ACCENTS[item.get('accent', 'blue')]


def cover(s, d):
    s.text(d['title'], 36, 152, 720, 55, INK, True, h=72, role='title')
    s.text(d['subtitle'], 36, 243, 710, 28, TEAL, True, h=39)
    s.path([(36, 325), (122, 325)], ORANGE, 3)
    s.text(d['context'], 36, 349, 690, 20, MUTED, h=60)
    s.box(792, 124, 372, 380, WHITE, LINE)
    for i, item in enumerate(d['items']):
        y = 155 + i * 112
        color, tint = colors(item)
        if i:
            s.path([(814, y-18), (1142, y-18)], LINE, 1)
        s.box(820, y+5, 58, 58, tint, radius=12)
        theme.icon(s, item['icon'], 830, y+15, 38, color, tint)
        s.text(item['title'], 899, y+1, 237, 24, INK, True, h=32)
        s.text(item['body'], 899, y+40, 237, 17.5, MUTED, h=25)


def matrix(s, d):
    columns = ((54, 206), (276, 395), (692, 450))
    for (x, w), label in zip(columns, d['headings']):
        s.text(label, x, 178, w, 17, MUTED, True, h=25)
    row_h = 78 if len(d['rows']) == 4 else 100
    for i, (row, accent) in enumerate(zip(d['rows'], d['accents'])):
        y = 215 + i*(row_h+10)
        color, tint = ACCENTS[accent]
        s.box(36, y, 1128, row_h, WHITE, LINE)
        s.box(36, y, 6, row_h, color, radius=3)
        for j, ((x, w), value) in enumerate(zip(columns, row)):
            if j == 2:
                s.box(x-13, y+7, w+26, row_h-14, tint, radius=9)
            s.text(value, x, y+13, w, 19.5, (color if j == 0 else INK), j != 1,
                   h=row_h-19)


def panel(s, item, x, y, w, h):
    color, tint = colors(item)
    s.box(x, y, w, h, WHITE, LINE)
    s.box(x, y, w, 6, color, radius=3)
    theme.icon(s, item['icon'], x+21, y+27, 44, color, tint)
    s.text(item['tag'], x+80, y+34, w-101, 17, color, True, h=25)
    title_h = 69 if w < 400 else 40
    s.text(item['title'], x+22, y+93, w-44, 27, INK, True, h=title_h)
    body_y = y+99+title_h
    s.text(item['body'], x+22, body_y, w-44, 21, MUTED, h=h-(body_y-y)-78)
    s.box(x+15, y+h-67, w-30, 52, tint, radius=10)
    s.text(item['benefit'], x+25, y+h-59, w-50, 16.5, color, True, h=44)


def cards(s, d):
    n = len(d['items'])
    w = (1128-16*(n-1))/n
    for i, item in enumerate(d['items']):
        panel(s, item, 36+i*(w+16), 183, w, 369)


def flow(s, d):
    steps = d['steps']
    gap = 38
    w = (1128-(len(steps)-1)*gap)/len(steps)
    for i, item in enumerate(steps):
        x = 36+i*(w+gap)
        color, tint = colors(item)
        s.box(x, 191, w, 209, tint)
        theme.icon(s, item['icon'], x+20, 214, 39, color, tint)
        s.text(f'{i+1:02d}', x+w-62, 227, 40, 17, color, True, h=26, align='center')
        s.text(item['title'], x+20, 270, w-40, 24, INK, True, h=32)
        s.text(item['body'], x+20, 318, w-40, 18.5, MUTED, h=58)
        if i+1 < len(steps):
            s.path([(x+w+5, 293), (x+w+gap-6, 293)], color, 2.4,
                   arrow=True, role=f'flow-step-{i+1}')
    item = d['callout']
    color, tint = colors(item)
    s.box(36, 428, 1128, 118, WHITE, LINE)
    s.box(36, 428, 8, 118, color, radius=4)
    theme.icon(s, item['icon'], 61, 459, 50, color, tint)
    s.text(item['title'], 130, 447, 1000, 23, color, True, h=33)
    s.text(item['body'], 130, 490, 1000, 19, MUTED, h=50)


def lanes(s, d):
    for i, item in enumerate(d['items']):
        y = 184 + 125*i
        color, tint = colors(item)
        s.box(36, y, 1128, 109, WHITE, LINE)
        s.box(36, y, 236, 109, tint, radius=14)
        theme.icon(s, item['icon'], 51, y+19, 34, color, tint)
        s.text(item['title'], 94, y+23, 167, 22, color, True, h=57)
        s.text(item['body'], 298, y+20, 840, 21, INK, True, h=54)
        s.text(item['benefit'], 298, y+71, 840, 17.5, MUTED, h=27)


def code_growth(s, d):
    chart_x, chart_w = 60, 642
    s.box(36, 174, 692, 384, WHITE, LINE)
    s.text(d['chart_title'], chart_x, 194, chart_w, 22, INK, True, h=30)
    left, span, scale, bottom = chart_x, 634, d['scale'], 505
    for tick in range(0, scale+1, 5000):
        x = left + span*tick/scale
        s.path([(x, 245), (x, bottom)], LINE, 1, role='chart-grid')
        s.text(f'{tick//1000}k' if tick else '0', x-21, bottom+10, 42, 14,
               MUTED, h=20, align='center', role='chart-tick')
    for i, bar in enumerate(d['bars']):
        y = 247 + i*85
        color, tint = colors(bar)
        s.box(left, y+31, span, 27, tint, radius=5)
        s.box(left, y+31, span*bar['value']/scale, 27, color, radius=5)
        s.text(bar['label'], left, y, 440, 18.5, INK, True, h=26)
        s.text(f"{bar['value']:,} 行", left+495, y-2, 139, 22, color, True,
               h=29, align='center', role='chart-value')
    s.box(746, 174, 418, 384, SKY)
    s.text(d['detail_title'], 770, 194, 370, 22, BLUE, True, h=31)
    for i, item in enumerate(d['details']):
        y = 247 + i*94
        if i:
            s.path([(770, y-11), (1140, y-11)], '#C7DBED', 1)
        theme.icon(s, item['icon'], 770, y+3, 32, BLUE, SKY)
        s.text(item['title'], 813, y, 327, 19.5, INK, True, h=28)
        s.text(item['body'], 813, y+32, 327, 17.5, MUTED, h=48)


def maintenance_load(s, d):
    s.box(36, 174, 680, 384, WHITE, LINE)
    s.box(54, 194, 644, 54, SKY, radius=10)
    s.text(d['change'], 64, 207, 624, 20, BLUE, True, h=29, align='center')
    x_positions = (56, 273, 490)
    for x, label in zip(x_positions, d['engines']):
        cx = x+101
        points = [(374, 252), (374, 290)] if cx == 374 else [(374, 269), (cx, 269), (cx, 290)]
        s.path(points, BLUE, 2, arrow=True, role='database-branch')
        s.box(x, 296, 202, 71, MINT, radius=10)
        theme.icon(s, 'server', x+13, 316, 29, TEAL, MINT)
        s.text(label, x+50, 316, 143, 18, INK, True, h=27)
    s.text(d['verification_title'], 56, 391, 632, 18, INK, True, h=26)
    for i, step in enumerate(d['verification']):
        x = 56+i*160
        s.box(x, 429, 152, 49, WHITE, LINE, radius=9)
        s.text(step, x+5, 443, 142, 16, TEAL, True, align='center', h=23)
    s.text(d['db_example'], 56, 503, 632, 17, MUTED, h=46)

    s.box(734, 174, 430, 384, WHITE, LINE)
    s.text(d['case_title'], 755, 194, 390, 21, INK, True, h=29)
    total = sum(item['count'] for item in d['breakdown'])
    x = 755
    for item in d['breakdown']:
        color, _ = colors(item)
        w = 386*item['count']/total
        s.box(x, 239, w, 53, color, radius=0, form='rect')
        s.text(str(item['count']), x, 246, w, 29, WHITE, True, h=38,
               align='center', role='commit-count')
        x += w
    for i, item in enumerate(d['breakdown']):
        color, _ = colors(item)
        x = 755+i*179
        s.circle(x+6, 311, 5, color)
        s.text(item['label'], x+19, 300, 160, 17, INK, True, h=24)
    s.text(d['case_examples'], 755, 341, 385, 18, MUTED, h=70)
    s.path([(755, 425), (1142, 425)], LINE, 1)
    s.text(d['flaky_title'], 755, 444, 389, 19.5, ORANGE, True, h=28)
    s.text(d['flaky_example'], 755, 477, 388, 17.5, MUTED, h=65)


def tool_mapping(s, d):
    for x, w, label in zip((58, 445, 712), (315, 247, 430), d['headings']):
        s.text(label, x, 175, w, 18, MUTED, True, h=26)
    for i, item in enumerate(d['mappings']):
        y = 214 + 87*i
        s.box(36, y, 1128, 77, WHITE, LINE, radius=12)
        s.box(424, y+5, 732, 67, SKY, radius=9)
        s.text(item['handrolled'], 58, y+9, 310, 21, INK, True, h=29)
        s.text(item['detail'], 58, y+42, 315, 15.5, MUTED, h=23)
        s.path([(382, y+38), (414, y+38)], BLUE, 2, arrow=True, role='tool-mapping')
        s.text(item['tool'], 445, y+22, 246, 21, BLUE, True, h=31)
        s.path([(695, y+17), (695, y+60)], '#C7DBED', 1)
        s.text(item['benefit'], 712, y+12, 429, 18.5, INK, h=52)


BUILDERS = {'cover': cover, 'matrix': matrix, 'cards': cards, 'flow': flow, 'lanes': lanes,
            'code-growth': code_growth, 'maintenance-load': maintenance_load,
            'tool-mapping': tool_mapping}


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
    prs.core_properties.subject = 'Aigile OSS 行內導入回顧與後續版本討論'
    prs.core_properties.author = 'Aigile adoption team'
    prs.core_properties.keywords = 'Aigile, Codex, Active Directory, 行內導入'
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


def build(source=SOURCE, output_dir=None, pptx_only=False):
    output = Path(output_dir or SOURCE.parent).resolve()
    if output.is_relative_to(SLIDES) and not output.is_relative_to(SOURCE.parent):
        raise ValueError('Refusing to write into another presentation directory')
    data = load_source(source)
    scenes = make_scenes(data)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aigile-adoption-') as tmp:
        stage = Path(tmp)
        pptx, pdf = stage/f'{STEM}.pptx', stage/f'{STEM}.pdf'
        save_pptx(data, scenes, pptx)
        (stage/'speaker-notes.md').write_text(speaker_notes(data), encoding='utf-8')
        delivered = [pptx, stage/'speaker-notes.md']
        if not pptx_only:
            subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                            '-File', str(ROOT/'tools/export_presentation_pdf.ps1'),
                            '-InputPath', str(pptx), '-OutputPath', str(pdf)], check=True)
            verify_pdf(pdf, scenes)
            theme.previews(pdf, stage)
            delivered.extend([pdf, stage/'overview.png'])
        for generated in delivered:
            publishing = output/(generated.name+'.publishing')
            try:
                shutil.copyfile(generated, publishing)
                publishing.replace(output/generated.name)
            finally:
                publishing.unlink(missing_ok=True)
    print(f'Built {len(scenes)} slides: {output / pptx.name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--pptx-only', action='store_true')
    args = parser.parse_args()
    build(args.source, args.output_dir, args.pptx_only)

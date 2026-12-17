"""Render a LIGHT deck from a UTF-8 JSON source. All slide objects remain editable."""
import argparse
from collections import Counter
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

PAPER, INK, GRAY, RULE, WHITE = 'F9FAFB', '123448', '405D69', 'C2D4D6', 'FFFFFF'
DONE, MINT = '006451', 'E2F3ED'
PLAN, SKY = '174E91', 'E7F0FC'
WAIT, SAND = '8C430A', 'FFF0D9'
STATES = {'done': (DONE, MINT), 'active': (PLAN, SKY), 'next': (PLAN, SKY), 'wait': (WAIT, SAND)}
FONTS = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
FONT = os.environ.get('LIGHT_FONT', 'Microsoft JhengHei')


@lru_cache(None)
def font(size, bold=False):
    path = os.environ.get('LIGHT_BOLD' if bold else 'LIGHT_REGULAR',
                          FONTS / ('msjhbd.ttc' if bold else 'msjh.ttc'))
    return ImageFont.truetype(str(path), size * 2)


def text(s, value, x, y, w, size=23, color=INK, bold=False, center=False, title=False):
    if not isinstance(value, str) or not value.strip() or '\n' in value:
        raise ValueError(f'Expected a single nonempty line, got {value!r}')
    width = font(size, bold).getlength(value) / 2
    if width > w-2:
        raise ValueError(f'Shorten or split this line ({width:.0f} > {w-2} pt): {value}')
    shape = s.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(size*1.36))
    if title:
        ph = OxmlElement('p:ph')
        ph.set('type', 'title')
        shape._element.nvSpPr.nvPr.append(ph)
    tf = shape.text_frame
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_top = tf.margin_bottom = tf.margin_left = tf.margin_right = 0
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
    p.line_spacing = Pt(size*1.27)
    p.space_before = p.space_after = Pt(0)
    run = p.add_run()
    run.text = value
    run.font.name, run.font.size, run.font.bold = FONT, Pt(size), bold
    run.font.color.rgb = RGBColor.from_string(color)
    ea = OxmlElement('a:ea')
    ea.set('typeface', FONT)
    run._r.get_or_add_rPr().append(ea)


def box(s, x, y, w, h, fill, kind=MSO_SHAPE.RECTANGLE, rotation=0):
    shape = s.shapes.add_shape(kind, Pt(x), Pt(y), Pt(w), Pt(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(fill)
    shape.line.fill.background()
    shape.rotation = rotation
    for ref in shape._element.xpath('p:style/a:effectRef'):
        ref.set('idx', '0')


def symbol(s, key, x, y):
    color, _ = STATES[key]
    if key == 'next':
        box(s, x-12, y-9, 24, 18, color, MSO_SHAPE.RIGHT_ARROW)
    elif key == 'wait':
        for dx in (-8, 2):
            box(s, x+dx, y-10, 6, 20, color)
    else:
        box(s, x-13, y-13, 26, 26, color, MSO_SHAPE.OVAL)
        if key == 'active':
            box(s, x-1.5, y-9, 3, 10, WHITE)
            box(s, x-1, y-1.5, 8, 3, WHITE)
        else:
            box(s, x-9, y, 9, 3, WHITE, rotation=45)
            box(s, x-5, y-2, 15, 3, WHITE, rotation=315)


def badge(s, state, x, y, width):
    key, label = state
    color, bg = STATES[key]
    box(s, x, y, width, 42, bg)
    symbol(s, key, x+23, y+21)
    text(s, label, x+45, y+8, width-49, 19, color, True)


def count(items, low, high):
    if not low <= len(items) <= high:
        raise ValueError(f'Expected {low}–{high} entries, found {len(items)}')


def cover(s, d):
    box(s, 64, 109, 92, 6, INK)
    text(s, d['title'], 64, 145, 1072, 62, bold=True, title=True)
    text(s, d['subtitle'], 64, 263, 1072, 31, GRAY, True)
    items = d['topics']
    count(items, 1, 5)
    step = 1095 / len(items)
    for i, (topic, detail) in enumerate(items):
        x = 64+i*step
        text(s, f'{i+1:02}', x, 371, step-24, 20, GRAY, True)
        box(s, x, 410, step-24, 2, RULE)
        text(s, topic, x, 434, step-20, 28, INK, True)
        text(s, detail, x, 487, step-20, 21, GRAY)
    box(s, 64, 580, 1072, 2, RULE)
    text(s, d['context'], 64, 603, 1072, 19, GRAY)


def evidence(s, d):
    key, _ = d['status']
    color, bg = STATES[key]
    label, number, unit = d['metric']
    box(s, 64, 228, 413, 315, bg)
    text(s, label, 96, 261, 353, 24, color, True)
    text(s, number, 91, 306, 363, 92, INK, True)
    text(s, unit, 96, 465, 353, 24, INK)
    count(d['points'], 2, 3)
    for i, (title, detail) in enumerate(d['points']):
        y = 232 + i*112 + (3-len(d['points']))*55
        symbol(s, key, 540, y+16)
        text(s, title, 577, y, 555, 25, INK, True)
        text(s, detail, 577, y+43, 555, 22, GRAY)


def timeline(s, d):
    steps = d['milestones']
    count(steps, 2, 5)
    step = 1072 / len(steps)
    box(s, 64+step/2, 286, 1072-step, 4, RULE)
    for i, (key, date, label) in enumerate(steps):
        x = 64+i*step
        color = STATES[key][0]
        text(s, date, x, 223, step, 20, color, True, True)
        symbol(s, key, x+step/2, 288)
        text(s, label, x, 324, step, 21, INK, True, True)
    flow = d['flow']
    count(flow, 2, 4)
    span = 1112 / len(flow)
    for i, (title, detail) in enumerate(flow):
        x = 64+i*span
        if i:
            box(s, x-34, 473, 28, 16, GRAY, MSO_SHAPE.RIGHT_ARROW)
        box(s, x, 418, span-40, 128, 'E8EEF3')
        text(s, title, x+6, 441, span-52, 24, INK, True, True)
        text(s, detail, x+6, 492, span-52, 20, GRAY, False, True)


def progress(s, d):
    groups = d['groups']
    count(groups, 2, 2)
    if any(type(group[2]) is not int or group[2] < 0 for group in groups):
        raise ValueError('Use nonnegative integer counts')
    total = sum(g[2] for g in groups)
    if not total:
        raise ValueError('Empty progress bar')
    start = 64
    for i, (key, label, number, detail) in enumerate(groups):
        color, bg = STATES[key]
        width = 1072 * number / total
        if width:
            box(s, start, 247, width, 85, bg if i else color)
            if width > 36*len(str(number)):
                text(s, str(number), start, 265, width, 36, color if i else WHITE, True, True)
        start += width
        x = 64+i*546
        badge(s, (key, label), x, 379, 177)
        text(s, f'{number} / {total} {d["unit"]}', x+204, 382, 315, 25, INK, True)
        text(s, detail, x, 454, 523, 22, GRAY)


def summary(s, d):
    count(d['headers'], 3, 3)
    count(d['rows'], 2, 5)
    for i, row in enumerate([d['headers'], *d['rows']]):
        y = 213+i*56
        box(s, 64, y, 1072, 56, WHITE if i else INK)
        for j, (value, x, w) in enumerate(zip(row, (80, 270, 607), (171, 317, 515), strict=True)):
            text(s, value, x, y+14, w, 21, INK if i else WHITE, not i or not j)
        box(s, 64, y+56, 1072, 1, RULE)


def roadmap(s, d):
    count(d['rows'], 2, 4)
    for i, (key, label, topic, action) in enumerate(d['rows']):
        y = 240+i*88
        box(s, 64, y-18, 1072, 1, RULE)
        badge(s, (key, label), 64, y, 170)
        text(s, topic, 263, y+4, 256, 24, INK, True)
        text(s, action, 534, y+5, 605, 22)


LAYOUTS = {f.__name__: f for f in (cover, evidence, timeline, progress, summary, roadmap)}


def build(data, out):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(1200), Pt(675)
    prs.core_properties.title = data['slides'][0]['title']
    notes = [f'# {prs.core_properties.title}｜逐頁講稿']
    for i, d in enumerate(data['slides'], 1):
        try:
            s = prs.slides.add_slide(prs.slide_layouts[6])
            box(s, 0, 0, 1200, 675, PAPER)
            if d['layout'] != 'cover':
                text(s, d['chapter'], 64, 30, 737, 18, GRAY, True)
                text(s, f'{i:02}', 1092, 30, 65, 18, GRAY, True)
                if d.get('status'):
                    badge(s, d['status'], 859, 21, 195)
                text(s, d['title'], 64, 76, 1072, 37, INK, True, title=True)
                text(s, d['subtitle'], 64, 149, 1072, 23, GRAY)
                if d.get('footer'):
                    key, label, detail = d['footer']
                    badge(s, (key, label), 64, 585, 170)
                    text(s, detail, 258, 590, 879, 22, INK, True)
            LAYOUTS[d['layout']](s, d)
            body = d['notes'].strip()
            if not body:
                raise ValueError('Missing speaker notes')
            s.notes_slide.notes_text_frame.text = body
            notes.extend([f'## {i:02}｜{d["title"]}', body])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f'Slide {i}: {error}') from error
    prs.save(out / 'slides.pptx')
    (out / 'speaker-notes.md').write_text('\n\n'.join(notes)+'\n', encoding='utf-8')
    return prs


def export(prs, out, office):
    import pymupdf
    profile = (out / 'profile').as_uri()
    subprocess.run([office, '-env:UserInstallation='+profile, '--headless', '--convert-to', 'pdf',
                    '--outdir', str(out), str(out/'slides.pptx')], check=True, timeout=120)
    sheet = Image.new('RGB', (1630, 470*math.ceil(len(prs.slides)/2)+10), '#DEE8EE')
    with pymupdf.open(out/'slides.pdf') as doc:
        for i, (page, slide) in enumerate(zip(doc, prs.slides, strict=True)):
            visible = ''.join(sh.text for sh in slide.shapes if sh.has_text_frame)
            if Counter(''.join(visible.split())) != Counter(''.join(page.get_text().split())):
                raise ValueError(f'Slide {i+1}: exported PDF text differs from PPTX')
            pix = page.get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3), alpha=False)
            pic = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
            pic.save(out/f'preview-{i+1:02}.png')
            pic.thumbnail((800, 450), Image.Resampling.LANCZOS)
            sheet.paste(pic, (10+i%2*810, 10+i//2*470))
    sheet.save(out/'overview.png')
    ImageOps.grayscale(sheet).save(out/'grayscale.png')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path, help='New or empty directory')
    cli.add_argument('--office', help='LibreOffice soffice executable')
    cli.add_argument('--pptx-only', action='store_true', help='Skip PDF and previews')
    args = cli.parse_args()
    target = args.output.resolve()
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        cli.error('Choose a new output folder to preserve existing files.')
    office = args.office or shutil.which('soffice') or shutil.which('libreoffice')
    if not office and not args.pptx_only:
        cli.error('Pass --office with a soffice executable or use --pptx-only.')
    data = json.loads(args.source.read_text(encoding='utf-8-sig'))
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve()
        prs = build(data, work)
        if not args.pptx_only:
            export(prs, work, office)
        target.mkdir(parents=True, exist_ok=True)
        for f in work.iterdir():
            if f.is_file() and f.suffix in {'.pptx', '.md', '.pdf', '.png'}:
                shutil.copyfile(f, target/f.name)
        print(f'{len(prs.slides)} slides in {target}')


if __name__ == '__main__':
    main()

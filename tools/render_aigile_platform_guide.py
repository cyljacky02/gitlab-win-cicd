"""Render the Aigile-Switch platform guide & manual deck in LIGHT style.

Reuses the exact LIGHT palette, font measurement, status symbols, and standard
layouts from `.agents/skills/light-slides/scripts/render.py`, and adds native
screenshot demo layouts (`demo` and `demo_pair`) for walkthrough slides.
"""
from __future__ import annotations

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

from PIL import Image, ImageFont, ImageOps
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
STATES = {
    'done': (DONE, MINT),
    'active': (PLAN, SKY),
    'next': (PLAN, SKY),
    'wait': (WAIT, SAND),
}
FONTS = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
FONT = os.environ.get('LIGHT_FONT', 'Microsoft JhengHei')
ROOT = Path(__file__).resolve().parents[1]


@lru_cache(None)
def font(size: float, bold: bool = False):
    path = os.environ.get(
        'LIGHT_BOLD' if bold else 'LIGHT_REGULAR',
        FONTS / ('msjhbd.ttc' if bold else 'msjh.ttc'),
    )
    return ImageFont.truetype(str(path), int(round(size * 2)))


def text(
    s,
    value: str,
    x: float,
    y: float,
    w: float,
    size: float = 23,
    color: str = INK,
    bold: bool = False,
    center: bool = False,
    title: bool = False,
):
    if not isinstance(value, str) or not value.strip() or '\n' in value:
        raise ValueError(f'Expected a single nonempty line, got {value!r}')
    width = font(size, bold).getlength(value) / 2
    if width > w - 2:
        raise ValueError(f'Shorten or split this line ({width:.0f} > {w - 2:.0f} pt): {value}')
    shape = s.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(size * 1.36))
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
    p.line_spacing = Pt(size * 1.27)
    p.space_before = p.space_after = Pt(0)
    run = p.add_run()
    run.text = value
    run.font.name, run.font.size, run.font.bold = FONT, Pt(size), bold
    run.font.color.rgb = RGBColor.from_string(color)
    ea = OxmlElement('a:ea')
    ea.set('typeface', FONT)
    run._r.get_or_add_rPr().append(ea)


def box(
    s,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str,
    kind=MSO_SHAPE.RECTANGLE,
    rotation: float = 0,
    border: str | None = None,
    border_pt: float = 1.0,
):
    shape = s.shapes.add_shape(kind, Pt(x), Pt(y), Pt(w), Pt(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(fill)
    if border:
        shape.line.color.rgb = RGBColor.from_string(border)
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    shape.rotation = rotation
    for ref in shape._element.xpath('p:style/a:effectRef'):
        ref.set('idx', '0')
    return shape


def symbol(s, key: str, x: float, y: float):
    color, _ = STATES[key]
    if key == 'next':
        box(s, x - 12, y - 9, 24, 18, color, MSO_SHAPE.RIGHT_ARROW)
    elif key == 'wait':
        for dx in (-8, 2):
            box(s, x + dx, y - 10, 6, 20, color)
    else:
        box(s, x - 13, y - 13, 26, 26, color, MSO_SHAPE.OVAL)
        if key == 'active':
            box(s, x - 1.5, y - 9, 3, 10, WHITE)
            box(s, x - 1, y - 1.5, 8, 3, WHITE)
        else:
            box(s, x - 9, y, 9, 3, WHITE, rotation=45)
            box(s, x - 5, y - 2, 15, 3, WHITE, rotation=315)


def badge(s, state, x: float, y: float, width: float):
    key, label = state
    color, bg = STATES[key]
    box(s, x, y, width, 42, bg)
    symbol(s, key, x + 23, y + 21)
    text(s, label, x + 45, y + 8, width - 49, 19, color, True)


def count(items, low: int, high: int):
    if not low <= len(items) <= high:
        raise ValueError(f'Expected {low}–{high} entries, found {len(items)}')


def add_screenshot(s, image_path: Path, x: float, y: float, max_w: float, max_h: float):
    """Embed a screenshot preserving exact aspect ratio inside a framed card."""
    if not image_path.exists():
        raise ValueError(f'Missing screenshot: {image_path}')
    with Image.open(image_path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    ox = x + (max_w - w) / 2
    oy = y + (max_h - h) / 2
    box(s, ox - 2, oy - 2, w + 4, h + 4, WHITE, border=RULE, border_pt=1.25)
    s.shapes.add_picture(str(image_path), Pt(ox), Pt(oy), width=Pt(w), height=Pt(h))


def cover(s, d, base_dir: Path):
    box(s, 64, 109, 92, 6, INK)
    text(s, d['title'], 64, 145, 1072, 56, bold=True, title=True)
    text(s, d['subtitle'], 64, 255, 1072, 31, GRAY, True)
    items = d['topics']
    count(items, 1, 5)
    step = 1095 / len(items)
    for i, (topic, detail) in enumerate(items):
        x = 64 + i * step
        text(s, f'{i + 1:02}', x, 365, step - 24, 20, GRAY, True)
        box(s, x, 404, step - 24, 2, RULE)
        text(s, topic, x, 428, step - 20, 26, INK, True)
        if isinstance(detail, list):
            for k, line in enumerate(detail):
                text(s, line, x, 478 + k * 28, step - 20, 19, GRAY)
        else:
            text(s, detail, x, 482, step - 20, 19, GRAY)
    box(s, 64, 580, 1072, 2, RULE)
    text(s, d['context'], 64, 603, 1072, 19, GRAY)


def timeline(s, d, base_dir: Path):
    steps = d['milestones']
    count(steps, 2, 5)
    step = 1072 / len(steps)
    box(s, 64 + step / 2, 286, 1072 - step, 4, RULE)
    for i, (key, date, label) in enumerate(steps):
        x = 64 + i * step
        color = STATES[key][0]
        text(s, date, x, 223, step, 20, color, True, True)
        symbol(s, key, x + step / 2, 288)
        text(s, label, x, 324, step, 20, INK, True, True)
    flow = d['flow']
    count(flow, 2, 4)
    span = 1112 / len(flow)
    for i, (title, detail) in enumerate(flow):
        x = 64 + i * span
        if i:
            box(s, x - 34, 473, 28, 16, GRAY, MSO_SHAPE.RIGHT_ARROW)
        box(s, x, 418, span - 40, 128, 'E8EEF3')
        text(s, title, x + 6, 441, span - 52, 22, INK, True, True)
        if isinstance(detail, list):
            for k, line in enumerate(detail):
                text(s, line, x + 6, 482 + k * 25, span - 52, 18, GRAY, False, True)
        else:
            text(s, detail, x + 6, 492, span - 52, 18.5, GRAY, False, True)


def summary(s, d, base_dir: Path):
    count(d['headers'], 3, 3)
    count(d['rows'], 2, 5)
    col_x = d.get('col_x', [80, 270, 700])
    col_w = d.get('col_w', [176, 415, 420])
    row_h = 56 if len(d['rows']) <= 5 else 50
    for i, row in enumerate([d['headers'], *d['rows']]):
        y = 205 + i * row_h
        box(s, 64, y, 1072, row_h, WHITE if i else INK)
        for j, (value, x, w) in enumerate(zip(row, col_x, col_w, strict=True)):
            text(s, value, x, y + 14, w, 19.5 if i else 20.5, INK if i else WHITE, not i or not j)
        box(s, 64, y + row_h, 1072, 1, RULE)


def roadmap(s, d, base_dir: Path):
    count(d['rows'], 2, 4)
    for i, (key, label, topic, action) in enumerate(d['rows']):
        y = 232 + i * 86
        box(s, 64, y - 16, 1072, 1, RULE)
        badge(s, (key, label), 64, y, 185)
        text(s, topic, 272, y + 6, 210, 22, INK, True)
        text(s, action, 496, y + 7, 640, 20, INK)


def demo(s, d, base_dir: Path):
    """Single crisp screenshot on the left + 3–4 numbered walkthrough points on the right."""
    img = base_dir / d['image']
    add_screenshot(s, img, 64, 196, 600, 375)
    points = d['points']
    count(points, 3, 4)
    n = len(points)
    pitch = 122 if n == 3 else 97
    top = 204 if n == 3 else 194
    title_sz = 21 if n == 3 else 19.5
    body_sz = 18.5 if n == 3 else 18
    body_off = 36 if n == 3 else 32
    line_gap = 25 if n == 3 else 22
    for i, item in enumerate(points):
        heading, lines = item[0], item[1]
        if isinstance(lines, str):
            lines = [lines]
        y = top + i * pitch
        if i:
            box(s, 688, y - 10, 448, 1, RULE)
        box(s, 688, y + 2, 38, 28, SKY)
        text(s, f'{i + 1:02}', 688, y + 4, 38, 18, PLAN, True, True)
        text(s, heading, 738, y, 398, title_sz, INK, True)
        for k, line in enumerate(lines):
            text(s, line, 688, y + body_off + k * line_gap, 448, body_sz, GRAY)


def demo_pair(s, d, base_dir: Path):
    """Two equal-weight screenshots side by side with clear headings and captions."""
    panels = d['panels']
    count(panels, 2, 2)
    for i, panel in enumerate(panels):
        x = 64 + i * 550
        w = 522
        accent_key = panel.get('accent', 'active' if i == 0 else 'done')
        color, bg = STATES[accent_key]
        box(s, x, 194, w, 374, WHITE, border=RULE, border_pt=1.0)
        box(s, x, 194, w, 4, color)
        box(s, x + 14, 204, 34, 26, bg)
        text(s, f'{i + 1:02}', x + 14, 206, 34, 18, color, True, True)
        text(s, panel['title'], x + 56, 203, w - 68, 20, INK, True)
        img = base_dir / panel['image']
        add_screenshot(s, img, x + 14, 238, w - 28, 296)
        text(s, panel['caption'], x + 14, 540, w - 28, 18, GRAY)


LAYOUTS = {
    'cover': cover,
    'timeline': timeline,
    'summary': summary,
    'roadmap': roadmap,
    'demo': demo,
    'demo_pair': demo_pair,
}


def build(data: dict, out: Path, base_dir: Path) -> Presentation:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(1200), Pt(675)
    prs.core_properties.title = data['slides'][0]['title']
    notes = [f'# {prs.core_properties.title}｜逐頁講稿']
    for i, d in enumerate(data['slides'], 1):
        try:
            s = prs.slides.add_slide(prs.slide_layouts[6])
            box(s, 0, 0, 1200, 675, PAPER)
            if d['layout'] != 'cover':
                text(s, d['chapter'], 64, 30, 760, 18, GRAY, True)
                text(s, f'{i:02}', 1092, 30, 65, 18, GRAY, True)
                if d.get('status'):
                    badge(s, d['status'], 859, 21, 195)
                text(s, d['title'], 64, 72, 1072, 35, INK, True, title=True)
                text(s, d['subtitle'], 64, 142, 1072, 21.5, GRAY)
                if d.get('footer'):
                    key, label, detail = d['footer']
                    badge(s, (key, label), 64, 588, 170)
                    text(s, detail, 254, 595, 882, 20.5, INK, True)
            LAYOUTS[d['layout']](s, d, base_dir)
            body = d['notes'].strip()
            if not body:
                raise ValueError('Missing speaker notes')
            s.notes_slide.notes_text_frame.text = body
            notes.extend([f'## {i:02}｜{d["title"]}', body])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f'Slide {i}: {error}') from error
    prs.save(out / 'slides.pptx')
    (out / 'speaker-notes.md').write_text('\n\n'.join(notes) + '\n', encoding='utf-8')
    return prs


def _rgb_tuple(rgb_obj):
    s = str(rgb_obj)
    return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)


def export_pdf_from_pptx_pymupdf(pptx_path: Path, pdf_path: Path):
    """Fallback vector PDF renderer reading shapes directly from the saved PPTX."""
    import pymupdf

    prs = Presentation(str(pptx_path))
    w_pt = prs.slide_width.pt
    h_pt = prs.slide_height.pt
    reg_font = str(os.environ.get('LIGHT_REGULAR', FONTS / 'msjh.ttc'))
    bold_font = str(os.environ.get('LIGHT_BOLD', FONTS / 'msjhbd.ttc'))

    doc = pymupdf.open()
    for slide in prs.slides:
        page = doc.new_page(width=w_pt, height=h_pt)
        page.insert_font(fontname='light_reg', fontfile=reg_font)
        page.insert_font(fontname='light_bold', fontfile=bold_font)
        for sh in slide.shapes:
            x, y, w, h = sh.left.pt, sh.top.pt, sh.width.pt, sh.height.pt
            rect = pymupdf.Rect(x, y, x + w, y + h)
            if sh.shape_type == 13:  # PICTURE
                page.insert_image(rect, stream=sh.image.blob)
                continue
            if sh.shape_type == 1:  # AUTO_SHAPE
                fill = None
                if sh.fill.type == 1:
                    fill = _rgb_tuple(sh.fill.fore_color.rgb)
                stroke = None
                stroke_w = 0.0
                if sh.line.fill.type == 1:
                    stroke = _rgb_tuple(sh.line.color.rgb)
                    stroke_w = sh.line.width.pt if sh.line.width else 1.0
                kind = sh.auto_shape_type
                rot = sh.rotation or 0.0
                if kind == MSO_SHAPE.OVAL:
                    page.draw_oval(rect, color=stroke, fill=fill, width=stroke_w)
                elif kind == MSO_SHAPE.RIGHT_ARROW:
                    shaft_top = y + h * 0.28
                    shaft_bot = y + h * 0.72
                    head_x = x + w * 0.56
                    pts = [
                        pymupdf.Point(x, shaft_top),
                        pymupdf.Point(head_x, shaft_top),
                        pymupdf.Point(head_x, y),
                        pymupdf.Point(x + w, y + h * 0.5),
                        pymupdf.Point(head_x, y + h),
                        pymupdf.Point(head_x, shaft_bot),
                        pymupdf.Point(x, shaft_bot),
                    ]
                    page.draw_polyline(pts, color=stroke, fill=fill, width=stroke_w, closePath=True)
                elif rot:
                    cx, cy = x + w / 2.0, y + h / 2.0
                    rad = math.radians(rot)
                    ca, sa = math.cos(rad), math.sin(rad)
                    corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
                    pts = [pymupdf.Point(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca) for dx, dy in corners]
                    page.draw_polyline(pts, color=stroke, fill=fill, width=stroke_w, closePath=True)
                else:
                    page.draw_rect(rect, color=stroke, fill=fill, width=stroke_w)
            if sh.has_text_frame:
                for p in sh.text_frame.paragraphs:
                    if not p.runs:
                        continue
                    run = p.runs[0]
                    txt = ''.join(r.text for r in p.runs)
                    if not txt:
                        continue
                    sz = run.font.size.pt if run.font.size else 20.0
                    is_bold = bool(run.font.bold)
                    fname = 'light_bold' if is_bold else 'light_reg'
                    col = _rgb_tuple(run.font.color.rgb) if run.font.color and run.font.color.rgb else (0, 0, 0)
                    tw = font(sz, is_bold).getlength(txt) / 2.0
                    if p.alignment == PP_ALIGN.CENTER:
                        tx = x + (w - tw) / 2.0
                    elif p.alignment == PP_ALIGN.RIGHT:
                        tx = x + w - tw
                    else:
                        tx = x
                    # Baseline positioned to match PowerPoint top-anchored Microsoft JhengHei metrics
                    ty = y + sz * 0.92
                    page.insert_text(
                        pymupdf.Point(tx, ty),
                        txt,
                        fontname=fname,
                        fontsize=sz,
                        color=col,
                    )
    doc.subset_fonts()
    doc.save(str(pdf_path), deflate=True, garbage=4)
    doc.close()


def export_pdf(pptx_path: Path, pdf_path: Path, office: str | None) -> str:
    if office:
        profile = (pdf_path.parent / 'profile').as_uri()
        subprocess.run(
            [
                office,
                '-env:UserInstallation=' + profile,
                '--headless',
                '--convert-to',
                'pdf',
                '--outdir',
                str(pdf_path.parent),
                str(pptx_path),
            ],
            check=True,
            timeout=120,
        )
        return 'libreoffice'
    ps1 = ROOT / 'tools' / 'export_presentation_pdf.ps1'
    if ps1.exists():
        proc = subprocess.run(
            [
                'powershell',
                '-NoProfile',
                '-ExecutionPolicy',
                'Bypass',
                '-File',
                str(ps1),
                '-InputPath',
                str(pptx_path),
                '-OutputPath',
                str(pdf_path),
            ],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode == 0 and pdf_path.exists():
            return 'powerpoint-com'
    export_pdf_from_pptx_pymupdf(pptx_path, pdf_path)
    return 'pymupdf-vector'


def render_previews(prs: Presentation, out: Path):
    import pymupdf

    sheet = Image.new('RGB', (1630, 470 * math.ceil(len(prs.slides) / 2) + 10), '#DEE8EE')
    with pymupdf.open(out / 'slides.pdf') as doc:
        if len(doc) != len(prs.slides):
            raise ValueError(f'Page count mismatch: PDF={len(doc)} vs PPTX={len(prs.slides)}')
        for i, (page, slide) in enumerate(zip(doc, prs.slides, strict=True)):
            visible = ''.join(sh.text for sh in slide.shapes if sh.has_text_frame)
            pdf_text = page.get_text()
            if Counter(''.join(visible.split())) != Counter(''.join(pdf_text.split())):
                diff_a = Counter(''.join(visible.split())) - Counter(''.join(pdf_text.split()))
                diff_b = Counter(''.join(pdf_text.split())) - Counter(''.join(visible.split()))
                raise ValueError(f'Slide {i + 1}: PDF text differs from PPTX (missing={diff_a}, extra={diff_b})')
            pix = page.get_pixmap(matrix=pymupdf.Matrix(1.4, 1.4), alpha=False)
            pic = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
            pic.save(out / f'preview-{i + 1:02}.png')
            pic.thumbnail((800, 450), Image.Resampling.LANCZOS)
            sheet.paste(pic, (10 + i % 2 * 810, 10 + i // 2 * 470))
    sheet.save(out / 'overview.png')
    ImageOps.grayscale(sheet).save(out / 'grayscale.png')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path, help='New or empty directory')
    cli.add_argument('--office', help='LibreOffice soffice executable (falls back to PowerPoint COM)')
    cli.add_argument('--pptx-only', action='store_true', help='Skip PDF and previews')
    args = cli.parse_args()
    target = args.output.resolve()
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        cli.error('Choose a new output folder to preserve existing files.')
    office = args.office or shutil.which('soffice') or shutil.which('libreoffice')
    source = args.source.resolve()
    data = json.loads(source.read_text(encoding='utf-8-sig'))
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve()
        prs = build(data, work, source.parent)
        engine = 'pptx-only'
        if not args.pptx_only:
            engine = export_pdf(work / 'slides.pptx', work / 'slides.pdf', office)
            render_previews(prs, work)
        target.mkdir(parents=True, exist_ok=True)
        for f in work.iterdir():
            if f.is_file() and f.suffix in {'.pptx', '.md', '.pdf', '.png'}:
                shutil.copyfile(f, target / f.name)
        print(f'{len(prs.slides)} slides in {target} (export={engine})')


if __name__ == '__main__':
    main()

"""Build the editable probation review with the midterm theme and slide notes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

from pptx import Presentation

import render_midterm_report as midterm
import render_poc_review as theme
from render_poc_review import INK, BLUE, TEAL, MUTED, WHITE, LINE, SKY, MINT, ORANGE, RED

STEM = 'probation-report'
OUT = Path(__file__).resolve().parents[1] / 'docs/presentations' / STEM


def center(s, value, x, y, w, size, color=INK, bold=True):
    s.text(value, x, y, w, size, color, bold, h=size * 1.31, align='center')


def rule(s, x, y, w, color=LINE, thickness=1):
    s.path([(x, y), (x + w, y)], color, thickness)


def flow(s, labels, y, h=88, accents=None):
    gap = 34
    w = (1128 - gap * (len(labels)-1)) / len(labels)
    for i, item in enumerate(labels):
        x = 36 + i * (w+gap)
        color, tint = accents[i] if accents else [(BLUE, SKY), (TEAL, MINT)][i % 2]
        if i:
            s.path([(x-gap+5, y+h/2), (x-6, y+h/2)], MUTED, 2, arrow=True)
        s.box(x, y, w, h, tint, radius=10)
        if isinstance(item, str):
            center(s, item, x+4, y+h/2-13, w-8, 19, color)
        else:
            center(s, item[0], x+5, y+h/2-31, w-10, 21, color)
            center(s, item[1], x+5, y+h/2+7, w-10, 17.5, INK, False)


def table(s, heads, rows, widths, y=173, row_h=67, size=18):
    assert sum(widths) == 1128
    s.box(36, y, 1128, 50, INK, radius=7)
    x = 36
    for label, w in zip(heads, widths):
        s.text(label, x+17, y+12, w-26, 18.5, WHITE, True, h=26)
        x += w
    for i, row in enumerate(rows):
        top = y + 50 + row_h*i
        s.box(36, top, 1128, row_h, WHITE if i % 2 == 0 else '#F0F5F5', form='rect')
        x = 36
        for j, (value, w) in enumerate(zip(row, widths)):
            s.text(value, x+17, top + (row_h-size*1.27)/2 - 1, w-26, size,
                   TEAL if j == 0 else INK, j == 0, h=size*1.32)
            x += w
        rule(s, 36, top+row_h, 1128)


def cover(s, d):
    rule(s, 39, 124, 84, ORANGE, 4)
    s.text(d['title'], 36, 157, 1128, 64, INK, True, h=88, role='title')
    s.text(d['subtitle'], 36, 266, 1128, 31, TEAL, True)
    s.text(d['period'], 36, 337, 700, 20, MUTED)
    s.box(36, 434, 1128, 135, INK, radius=14)
    width = 1128 / len(d['projects'])
    for i, (title, detail) in enumerate(d['projects']):
        x = 36 + width*i
        if i:
            s.path([(x, 463), (x, 540)], '#54707C', 1.5)
        center(s, title, x, 459, width, 26, WHITE)
        center(s, detail, x, 511, width, 19, '#A3E5CF', False)


def review(s, d):
    table(s, d['headers'], d['rows'], [154, 400, 574], size=17.5)


def origins(s, d):
    rule(s, 53, 263, 1090, LINE, 5)
    for i, (date, title, detail) in enumerate(d['events']):
        x = 39 + i * 282
        color = BLUE if i < 3 else TEAL
        s.text(date, x, 194, 278, 21, color, True)
        s.circle(x+13, 263, 12, WHITE, color)
        s.circle(x+13, 263, 6, color)
        s.text(title, x, 294, 278, 22, INK, True)
        s.text(detail, x, 338, 282, 16.5, MUTED, h=25)
    rule(s, 36, 391, 1128)
    s.text(d['diagram'], 36, 414, 780, 19, TEAL, True)
    flow(s, d['steps'], 458, 98)


def rollout(s, d):
    s.text(d['legend'], 36, 177, 900, 17.5, MUTED, True)
    total = d['installed'] + d['planned']
    pitch = 1131 / total
    for i in range(total):
        s.box(36+i*pitch, 216, pitch-3, 41, TEAL if i < d['installed'] else '#DCE9F7', radius=4)
    for i, (site, status, detail) in enumerate(d['sites']):
        x = [36, 580][i]
        color = [TEAL, BLUE][i]
        count = d[['installed', 'planned'][i]]
        s.text(f'{site}　{count} 台', x, 283, 230, 24, color, True)
        s.text(status, x+[160, 247][i], 288, 335, 18.5, color, True)
        s.text(detail, x, 334, 580, 18.5, INK, h=26)
    rule(s, 36, 398, 1128)
    s.text(d['next'], 36, 421, 1000, 19, TEAL, True)
    flow(s, d['steps'], 468, 77)


def case(s, d):
    s.box(36, 178, 449, 371, INK, radius=17)
    center(s, d['label'], 45, 229, 431, 23, '#A3E5CF')
    center(s, d['number'], 45, 270, 431, 94, WHITE)
    rule(s, 92, 423, 337, '#54707C')
    center(s, d['caption'], 48, 457, 425, 24, WHITE)
    for i, (n, unit, detail) in enumerate(d['stats']):
        y = 183 + 127*i
        center(s, n, 515, y+12, 107, 55, TEAL)
        s.text(unit, 648, y+10, 512, 24, INK, True)
        s.text(detail, 648, y+57, 512, 18.5, MUTED)
        if i != 2:
            rule(s, 531, y+109, 628)


def handoff(s, d):
    table(s, d['columns'], d['rows'], [164, 487, 477], row_h=70, size=18.5)
    for i, label in enumerate(d['engine']):
        x = 36 + 402*i
        s.box(x, 477, 324, 72, [MINT, INK, SKY][i], radius=9)
        center(s, label, x+5, 499, 314, 19, [TEAL, WHITE, BLUE][i])
    s.path([(367, 513), (429, 513)], TEAL, 2.5, arrow=True)
    s.path([(833, 513), (771, 513)], BLUE, 2.5, dashed=True, arrow=True)


def vertical_steps(s, steps, x, y, pitch, width):
    s.path([(x+17, y+17), (x+17, y+17+pitch*(len(steps)-1))], LINE, 3)
    for i, (title, description) in enumerate(steps):
        top = y + i*pitch
        color = TEAL if i == len(steps)-1 else BLUE
        s.circle(x+17, top+17, 17, color)
        center(s, str(i+1), x, top+5, 34, 17, WHITE)
        s.text(title, x+52, top, width-52, 21, INK, True)
        s.text(description, x+52, top+36, width-52, 17.5, MUTED, h=26)


def ops(s, d):
    vertical_steps(s, d['steps'], 36, 181, 94, 625)
    x = 680
    s.box(x, 171, 484, 274, WHITE, LINE, radius=14)
    s.text(d['example'], x+27, 193, 406, 17, BLUE, True)
    s.text(d['subject'], x+27, 235, 406, 22, INK, True)
    s.text(d['detail'], x+27, 280, 420, 17.5, INK)
    for i, label in enumerate(d['choices']):
        dx = x+27+i*146
        s.box(dx, 327, 133, 47, [TEAL, '#FCEAE5', '#EFF3F3'][i], radius=7)
        center(s, label, dx, 338, 133, 18, [WHITE, RED, MUTED][i])
    s.text(d['hint'], x+27, 395, 413, 16.5, MUTED)
    rule(s, 36, 470, 1128)
    s.text(d['support'], 36, 506, 149, 18, TEAL, True)
    for x, w, duty in zip([204, 475, 837], [259, 352, 322], d['duties']):
        midterm.status_dot(s, 'done', x, 519, 10)
        s.text(duty, x+20, 506, w-18, 17.5, INK, True, h=24)


def pilot(s, d):
    s.box(36, 178, 423, 371, MINT, radius=15)
    theme.icon(s, 'check', 63, 207, 46, TEAL, MINT)
    s.text(d['card'], 123, 216, 312, 19, TEAL, True)
    s.text(d['task'], 72, 284, 362, 34, INK, True)
    s.text(d['setting'], 72, 354, 362, 19, MUTED)
    rule(s, 72, 410, 350, '#BFDBD2')
    s.text(d['result'], 72, 445, 365, 20, TEAL, True)
    vertical_steps(s, d['steps'], 498, 184, 100, 666)


def adoption(s, d):
    for i, (title, detail) in enumerate(d['areas']):
        y = 181+97*i
        theme.icon(s, ['key', 'people', 'restore', 'code'][i], 38, y+8, 47, TEAL, MINT)
        s.text(title, 106, y, 554, 21, TEAL, True)
        s.text(detail, 106, y+37, 554, 18, INK, h=25)
        if i < 3:
            rule(s, 106, y+78, 516)
    s.box(672, 173, 492, 383, SKY, radius=15)
    s.path([(711, 225), (711, 465)], '#AAC7E2', 3)
    for i, (label, value) in enumerate(d['timeline']):
        y = 210+118*i
        s.circle(711, y+15, 9, TEAL if i == 0 else WHITE, TEAL if i == 0 else BLUE)
        s.text(label, 740, y, 400, 20, BLUE, True)
        s.text(value, 740, y+43, 410, 18, INK, h=49)


def services(s, d):
    s.text(d['label'], 36, 187, 1000, 20, TEAL, True)
    flow(s, d['steps'], 238, 117)
    for i, (head, detail) in enumerate(d['tracks']):
        x = 36+i*580
        rule(s, x, 407, 548, [TEAL, ORANGE][i], 2)
        s.text(head, x, 431, 515, 21, [TEAL, ORANGE][i], True)
        s.text(detail, x, 478, 518, 19, INK, h=55)


def mail(s, d):
    s.text(d['name'], 36, 177, 205, 20, TEAL, True)
    s.text(d['label'], 233, 180, 500, 17.5, MUTED)
    flow(s, d['steps'], 223, 99)
    table(s, d['headers'], d['rows'], [280, 210, 229, 409], y=371, row_h=65, size=19)


def roadmap(s, d):
    table(s, d['headers'], d['rows'], [195, 455, 478], row_h=56, size=17.5)


LAYOUTS = {f.__name__: f for f in (cover, review, origins, rollout, case, handoff, ops,
                                    pilot, adoption, services, mail, roadmap)}


def build(office=None):
    data = json.loads((OUT / 'deck.json').read_text(encoding='utf-8'))
    scenes = []
    notes = [f"# {data['title']}｜講者講稿", data['baseline']]
    for i, d in enumerate(data['slides']):
        scene = midterm.page(d, i, data, cover=d['kind'] == 'cover')
        LAYOUTS[d['kind']](scene, d)
        if 'ribbon' in d:
            theme.ribbon(scene, d['ribbon'])
        scenes.append(scene)
        notes.extend([f"## {i+1:02d}｜{d['title']}", d['notes'], f"_{d['source']}_"])
    deck = OUT / f'{STEM}.pptx'
    with TemporaryDirectory() as temp:
        raw = Path(temp) / deck.name
        theme.save_pptx(data, scenes, raw)
        ppt = Presentation(raw)
        ppt.core_properties.author = ''
        ppt.core_properties.subject = data['baseline']
        ppt.core_properties.keywords = 'Azure DevOps, WinCD, Aigile, MailOps'
        for slide, d in zip(ppt.slides, data['slides']):
            slide.notes_slide.notes_text_frame.text = d['notes']
        ppt.save(deck)
        (OUT / 'speaker-notes.md').write_text('\n\n'.join(notes)+'\n', encoding='utf-8')
        if office:
            profile = (Path(temp) / 'profile').as_uri()
            subprocess.run([office, f'-env:UserInstallation={profile}', '--headless', '--convert-to',
                            'pdf', '--outdir', temp, str(deck)], check=True)
            pdf = raw.with_suffix('.pdf')
            import pymupdf
            with pymupdf.open(pdf) as doc:
                if len(doc) != len(scenes):
                    raise ValueError('PDF page count mismatch')
            copyfile(pdf, deck.with_suffix('.pdf'))
            theme.previews(deck.with_suffix('.pdf'), OUT)
    print(f'Built {len(scenes)} slides in {deck}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--office', help='Path to soffice.com to also export PDF and previews')
    build(cli.parse_args().office)

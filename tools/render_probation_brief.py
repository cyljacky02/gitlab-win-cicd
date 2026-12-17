"""Editable speaker edition. Use --office with a LibreOffice console executable for PDF export."""
import argparse
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from shutil import copyfile

import pymupdf
from pptx import Presentation
from pptx.oxml.xmlchemy import OxmlElement

import render_poc_review as theme

OUT = Path(__file__).resolve().parents[1] / 'docs/presentations/probation-brief'
PPT = OUT / 'probation-brief.pptx'
NAVY, TEAL, GRAY, RULE = '#123448', '#006F63', '#405D69', '#C2D4D6'
PAPER, WHITE, MINT, ICE = '#FAFAF6', '#FFFFFF', '#9BE9D0', '#E0F2EB'
AMBER, BLUE = '#9F4514', '#175E96'


def txt(s, v, x, y, w, pt=24, color=NAVY, bold=False, align='left', role='body'):
    s.text(v, x, y, w, pt, color, bold, align=align, role=role,
           h=pt * 1.27 * (1 + v.count('\n')) + 2)


def rect(s, x, y, w, h, c):
    s.box(x, y, w, h, c, form='rect')


def line(s, x, y, x2, y2, c=RULE, weight=1.5):
    s.path([(x, y), (x2, y2)], c, weight)


def marker(s, x, y, color=TEAL):
    s.circle(x, y, 16, color)
    s.path([(x-7, y), (x-2, y+5), (x+8, y-6)], WHITE, 3)


def cover(s):
    line(s, 64, 111, 152, 111, MINT, 5)
    txt(s, '部署自動化、日常維運與 AI 協作', 64, 270, 1072, 32, MINT, True)
    projects = [('ADO', '部署平台建置'), ('WinCD', '換版工具開發'), ('雷影換版', '正式環境應用'),
                ('Aigile', '人與 AI 協作'), ('MailOps', '來信追蹤與派工')]
    for i, (name, detail) in enumerate(projects):
        x = 64 + i*220
        line(s, x, 404, x+192, 404, '#59808A', 2)
        txt(s, name, x, 430, 200, 29, WHITE, True)
        txt(s, detail, x, 484, 200, 21, '#C9E2E6')
    line(s, 64, 584, 1136, 584, '#50707F')
    txt(s, '試用期間　2026/09/29 – 12/28', 64, 606, 520, 19, MINT)
    txt(s, '進度截至 12/17', 940, 606, 203, 19, MINT)


def release(s):
    txt(s, '我把上版文件中的操作順序寫進部署設定，讓每台主機執行相同步驟。', 64, 151, 1080, 24, GRAY)
    rect(s, 64, 226, 416, 316, NAVY)
    txt(s, '每台部署檔案數', 96, 261, 350, 24, MINT, True)
    txt(s, '3,144', 87, 305, 374, 105, WHITE, True)
    txt(s, '版本包約 300 MB', 97, 468, 350, 26, WHITE)
    for i, (a, b) in enumerate([('備份與清理', '備份受影響的檔案，清理 67 個舊路徑'), ('換檔與編譯', '部署新版檔案，在 4 處執行 Java 編譯'), ('Windows 服務', '停啟 4 個服務，其中 3 個要重新安裝')]):
        y = 223 + i*113
        marker(s, 548, y+19)
        txt(s, a, 585, y, 555, 26, TEAL, True)
        txt(s, b, 585, y+44, 555, 23)
    txt(s, '本次由架構部在主機上啟動並核對結果，平台自動部署仍待串接。', 64, 589, 1080, 23, AMBER, True)


def platform(s):
    txt(s, '正式換版仍由授權人員放行，開發端無法直接操作正式主機。', 64, 151, 1080, 24, GRAY)
    line(s, 83, 253, 83, 530, RULE, 4)
    for i, (date, title, desc) in enumerate([
        ('10 月', '行外驗證', '驗證 GitLab 建置、核准、部署及失敗還原。'),
        ('11–12 月', '行內建置', '我在測試與正式環境各架設一套\nAzure DevOps Server Express（ADO）。'),
        ('接下來', '精誠部署驗證', '確認 Agent 能送檔並觸發既有換版 BAT。')]):
        y = [235, 367, 512][i]
        c = AMBER if i == 2 else TEAL
        if i == 1:
            rect(s, 112, 327, 1024, 136, ICE)
        if i == 2:
            s.circle(83, y+18, 14, PAPER, AMBER)
        else:
            marker(s, 83, y+18)
        txt(s, date, 138, y, 173, 24, c, True)
        txt(s, title, 317, y-3, 246, 27, NAVY, True)
        txt(s, desc, 568, y-(15 if i == 1 else 0), 580, 23)


def rollout(s):
    txt(s, '各站點須先開通防火牆，才能安裝 AZAGENT 並測試連線。', 64, 150, 1080, 24, GRAY)
    w = 1072 * 7 / 46
    rect(s, 64, 257, w, 91, TEAL)
    rect(s, 64+w, 257, 1072-w, 91, '#DFE8EE')
    txt(s, '7 台', 64, 274, w, 40, WHITE, True, 'center')
    txt(s, '39 台', 64+w, 274, 1072-w, 40, NAVY, True, 'center')
    txt(s, '內湖已開通防火牆', 64, 369, 380, 26, TEAL, True)
    txt(s, '已完成安裝與連線測試', 64, 415, 380, 23, GRAY)
    txt(s, '板一、板二待防火牆開通', 458, 369, 600, 26, NAVY, True)
    txt(s, '安裝延至 12/21 – 12/24，開通後再執行', 458, 415, 677, 23, GRAY)
    line(s, 64, 505, 1136, 505)
    txt(s, '下一步驗證', 64, 554, 200, 23, TEAL, True)
    for i, label in enumerate(['送檔至指定路徑', '觸發既有換版 BAT', '核對結果']):
        x = [292, 624, 984][i]
        txt(s, label, x, 550, [253, 282, 162][i], 26, NAVY, True)
        if i < 2:
            left = [516, 881][i]
            s.path([(left, 569), (left+62, 569)], TEAL, 3, arrow=True)


def teams(s):
    txt(s, '我把每天重打公告、回填清單的工作交給系統。', 64, 151, 1080, 24, GRAY)
    for i, (head, value) in enumerate([('同仁登記', '在 Excel Online 填時間與負責人'), ('系統通知', '每天自動找出當日變更並發送卡片'), ('同仁回報', '點選結果，系統寫回原本的清單')]):
        y = 242 + i*121
        txt(s, f'{i+1:02}', 64, y, 63, 24, TEAL, True)
        txt(s, head, 131, y-3, 420, 26, NAVY, True)
        txt(s, value, 131, y+42, 449, 22, GRAY)
    rect(s, 599, 230, 537, 340, WHITE)
    rect(s, 599, 230, 537, 7, '#5356A0')
    txt(s, 'Teams 通知示意', 635, 266, 445, 21, '#5356A0', True)
    txt(s, '今日變更　系統維護', 635, 325, 470, 28, NAVY, True)
    txt(s, '18:00　由值班同仁執行', 635, 378, 470, 22, GRAY)
    for i, label in enumerate(['完成', '失敗', '取消']):
        x = 635+i*159
        rect(s, x, 460, 143, 62, TEAL if i == 0 else '#EDF1F6')
        txt(s, label, x, 475, 143, 23, WHITE if i == 0 else NAVY, True, 'center')


def pilot(s):
    txt(s, '行內測試時，UX Agent 在手機版發現了問題。這張卡留下了完整的交接過程。', 64, 151, 1080, 24, GRAY)
    rect(s, 64, 235, 1072, 336, WHITE)
    rect(s, 64, 235, 9, 336, TEAL)
    txt(s, '登入頁優化', 103, 270, 468, 29, NAVY, True)
    txt(s, '任務歷程示意', 915, 276, 210, 20, GRAY)
    line(s, 105, 333, 1094, 333)
    line(s, 128, 378, 128, 511, RULE, 3)
    for i, (who, action) in enumerate([('UX Agent 驗測', '發現手機版的提示顯示異常，交給開發處理。'), ('PG Agent 修正', '接手問題，修正登入頁的提示。'), ('同仁確認', '在同一張卡核對修正結果，完成任務。')]):
        y = 359+67*i
        if i == 2:
            marker(s, 128, y+17)
        else:
            s.circle(128, y+17, 9, AMBER if i == 0 else BLUE)
        txt(s, who, 167, y, 288, 24, NAVY, True)
        txt(s, action, 465, y, 657, 23)


def adoption(s):
    for i, (question, answer) in enumerate([('誰能登入、開專案？', '串接行內 AD，按角色授權，支援建案審核。'), ('各部門怎麼分開管理？', '設定獨立工作區，自訂看板和專案範本。'), ('交接出了問題怎麼查？', '保留稽核紀錄，修正漏派工和斷線後重複執行。')]):
        y = 202+i*100
        line(s, 64, y-29, 1136, y-29)
        txt(s, question, 64, y, 410, 26, TEAL, True)
        txt(s, answer, 476, y, 660, 24)
    rect(s, 64, 497, 1072, 118, NAVY)
    txt(s, '跨部門試用與協作', 94, 514, 580, 22, MINT, True)
    txt(s, '已邀請專案開發部試用，原開發團隊也已將多項修改整合回主線。', 94, 555, 1000, 24, WHITE, True)


def health(s):
    txt(s, 'Windows Update 後要逐台登入數十台主機。我會先在測試環境驗證以下流程。', 64, 152, 1095, 24, GRAY)
    rect(s, 64, 262, 325, 228, NAVY)
    txt(s, '重啟後', 94, 296, 265, 22, MINT, True)
    txt(s, '依清單檢查\n服務狀態', 94, 353, 266, 32, WHITE, True)
    s.path([(389, 375), (454, 375), (454, 284), (510, 284)], TEAL, 3, arrow=True)
    s.path([(454, 375), (454, 451), (510, 451)], AMBER, 3, arrow=True)
    txt(s, '已符合預期', 544, 247, 580, 27, TEAL, True)
    txt(s, '保留原狀，記錄檢查結果。', 544, 295, 577, 23)
    txt(s, '應該執行，卻已停止', 544, 413, 594, 27, AMBER, True)
    txt(s, '嘗試啟動後再查一次，列出仍異常的主機。', 544, 461, 608, 23)
    line(s, 64, 546, 1136, 546)
    txt(s, '請全景先提出防火牆申請，開通後再安排 Agent 安裝與連線驗證。', 64, 576, 1080, 22, GRAY)


def mail(s):
    txt(s, '我們正在開發 MailOps（暫名），把 Outlook 來信整理成案件，追蹤負責人與回覆期限。', 64, 152, 1095, 23, GRAY)
    txt(s, '交接清單示意', 64, 238, 540, 22, TEAL, True)
    grid(s, [['案件', '負責人', '目前狀態', '下一步'], ['客訴 A', '尚未指派', '待接手', '確認承辦同仁'], ['需求 B', '同仁甲', '待回覆', '確認首次回覆期限']], [202, 235, 241, 394], 288, 78, 24, emphasis=True)
    txt(s, '試用後觀察', 64, 567, 189, 23, TEAL, True)
    txt(s, '未指派案件數、首次回覆時間、逾期件數', 275, 563, 851, 26, NAVY, True)


def closing(s):
    txt(s, '這三個月，我學會先看同仁怎麼做，再挑出最容易漏掉的步驟。', 64, 154, 1080, 25, MINT)
    for i, (tag, condition, aim) in enumerate([('精誠', '板一、板二待防火牆開通', '預計 12/21 – 12/24 安裝 39 台並測試連線。'), ('全景', '先在測試環境實測', '確認應啟動的服務有運行，列出異常。'), ('Aigile', '12/21 月會示範', '明年與專開、資安推動正式導入。')]):
        y = 269+103*i
        line(s, 64, y-30, 1136, y-30, '#496979')
        txt(s, tag, 64, y, 163, 27, MINT, True)
        txt(s, condition, 232, y, 397, 22, WHITE, True)
        txt(s, aim, 648, y, 508, 22, WHITE)
    line(s, 64, 548, 1136, 548, '#496979')
    txt(s, '持續優化 WinCD，開發 MailOps，讓同仁更快找出需要處理的問題。', 64, 584, 1100, 23, WHITE)


def grid(s, rows, widths, y, pitch, pt, emphasis=False):
    for i, row in enumerate(rows):
        top = y+i*pitch
        rect(s, 64, top, sum(widths), pitch, NAVY if i == 0 else WHITE)
        x = 64
        for j, (cell, w) in enumerate(zip(row, widths)):
            focus = emphasis and i == 1 and j == 1
            if focus:
                rect(s, x, top, w, pitch, '#FFE8D2')
            c = WHITE if not i else AMBER if focus else TEAL if j == 0 else NAVY
            txt(s, cell, x+18, top+(pitch-pt*1.27)/2-1, w-28, pt, c, not i or not j or focus)
            x += w
        line(s, 64, top+pitch, 1136, top+pitch)


def checkpoint(s):
    grid(s, [['工作項目', '11/13 期中進度', '12/17 現階段成果'],
             ['部署平台', '完成行外流程驗證', '行內測試與正式環境各建好一套 ADO'],
             ['雷影換版', 'WinCD 通過測試驗收', '架構部用 WinCD 正式換版，每台約 10–15 分鐘'],
             ['精誠', '盤點既有換版流程', '內湖 7 台已完成 AZAGENT 安裝與連線測試'],
             ['日常維運', '負責 OPWEB 權限新增', '支援 MailHunter，將每日變更通知與回報自動化'],
             ['Aigile', '了解人與 AI 協作方式', '4 位同仁在行內測試環境完成登入頁開發與驗測']],
         [176, 298, 598], 156, 65, 21)
    txt(s, '原訂 12/28 前完成雷影與精誠自動部署，兩套系統從平台放行到主機執行仍待驗證。',
        64, 581, 1095, 22, AMBER, True)


LAYOUTS = [cover, release, platform, rollout, teams, pilot, adoption, checkpoint, health, mail, closing]
LABELS = ['工作成果', '雷影　／　第三方弱點修補', '部署平台　／　從行外到行內', '精誠　／　安裝進度',
          '日常維運　／　變更通知', 'Aigile　／　行內試用', 'Aigile　／　導入準備', '階段總結　／　目標回顧',
          '全景　／　優先評估', 'MailOps　／　開發中', '工作心得與下一步']


def make_slides():
    notes = (OUT / 'speaker-notes.md').read_text(encoding='utf-8')
    parts = re.findall(r'^## \d+｜([^\n]+)\n(.*?)(?=^## |\Z)', notes, re.M | re.S)
    data = dict(title=parts[0][0], baseline='2026/12/17', slides=[])
    scenes = []
    for i, ((title, body), layout, label) in enumerate(zip(parts, LAYOUTS, LABELS, strict=True)):
        data['slides'].append(dict(title=title, notes=body.strip(), source=''))
        dark = layout in (cover, closing)
        s = theme.Scene()
        rect(s, 0, 0, 1200, 675, NAVY if dark else PAPER)
        color = MINT if dark else TEAL
        if i:
            txt(s, label, 64, 31, 940, 18, color, True)
            txt(s, f'{i+1:02d}', 1095, 31, 60, 18, color, True)
        txt(s, title, 64, 75 if i else 147, 1095, 37 if i else 67, WHITE if dark else NAVY, True, role='title')
        layout(s)
        scenes.append(s)
    return save_slides(data, scenes, PPT)


def save_slides(data, scenes, target, *, flat=False):
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / target.name
        theme.save_pptx(data, scenes, raw)
        deck = Presentation(raw)
        deck.core_properties.author = ''
        deck.core_properties.keywords = 'WinCD, Aigile, 維運自動化'
        deck.core_properties.subject = '試用期工作回顧及後續計畫'
        for slide, d in zip(deck.slides, data['slides']):
            slide.notes_slide.notes_text_frame.text = d['notes']
            for sh in slide.shapes:
                if sh.name.startswith('title:'):
                    ph = OxmlElement('p:ph')
                    ph.set('type', 'title')
                    sh._element.nvSpPr.nvPr.append(ph)
                elif not sh.has_text_frame or not sh.text:
                    sh._element.spPr.append(OxmlElement('a:effectLst'))
                    if flat:
                        for ref in sh._element.xpath('p:style/a:effectRef'):
                            ref.set('idx', '0')
        deck.save(target)
    return deck


def export(office, deck, target=PPT):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        profile = (Path(tmp) / 'profile').as_uri()
        subprocess.run([office, '-env:UserInstallation='+profile, '--headless', '--convert-to', 'pdf',
                        '--outdir', tmp, str(target)], check=True)
        source = Path(tmp) / target.with_suffix('.pdf').name
        with pymupdf.open(source) as doc:
            def counts(t):
                return Counter(re.sub(r'\s+', '', t))
            for i, (pg, slide) in enumerate(zip(doc, deck.slides, strict=True), 1):
                expected = counts(''.join(sh.text for sh in slide.shapes if sh.has_text_frame))
                if counts(pg.get_text()) != expected:
                    raise ValueError(f'PDF text mismatch on slide {i}')
        copyfile(source, target.with_suffix('.pdf'))
    theme.previews(target.with_suffix('.pdf'), target.parent)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--office')
    args = cli.parse_args()
    presentation = make_slides()
    if args.office:
        export(args.office, presentation)

"""Light meeting-room edition of the probation brief. Original editions stay intact."""
import argparse
import re

from PIL import Image, ImageDraw, ImageFont, ImageOps

import render_probation_brief as brief
from render_probation_brief import NAVY, GRAY, WHITE, line, rect, theme, txt

OUT = brief.OUT.parent / 'probation-light'
TARGET = OUT / 'probation-light.pptx'
PAPER = '#F9FAFB'
DONE, PLAN, WAIT = '#006451', '#174E91', '#8C430A'
MINT, SKY, SAND = '#E2F3ED', '#E7F0FC', '#FFF0D9'
ACCENTS = {'done': (DONE, MINT), 'next': (PLAN, SKY), 'active': (PLAN, SKY), 'wait': (WAIT, SAND)}


def status(s, key, label, x, y, width):
    color, tint = ACCENTS[key]
    rect(s, x, y, width, 40, tint)
    a, b = x+22, y+20
    if key == 'done':
        s.circle(a, b, 11, color)
        s.path([(a-5, b), (a-1, b+4), (a+6, b-5)], WHITE, 2.5)
    elif key == 'next':
        line(s, a-10, b, a+9, b, color, 3)
        s.path([(a+2, b-8), (a+10, b), (a+2, b+8)], color, 3)
    elif key == 'active':
        s.circle(a, b, 11, color)
        rect(s, a, b-8, 4, 8, tint)
        rect(s, a, b, 7, 3, tint)
    else:
        for dx in (-7, 2):
            rect(s, a+dx, b-9, 5, 18, color)
    txt(s, label, x+42, y+7, width-46, 19, color, True)


def cover(s):
    line(s, 64, 110, 158, 110, NAVY, 6)
    txt(s, '部署自動化、日常維運與 AI 協作', 64, 268, 1072, 32, GRAY, True)
    items = [('server', 'ADO', '部署平台建置'), ('code', 'WinCD', '換版工具開發'),
             ('pipeline', '雷影換版', '正式環境應用'), ('people', 'Aigile', '人與 AI 協作'),
             ('check', 'MailOps', '來信追蹤與派工')]
    for i, (icon, name, caption) in enumerate(items):
        x = 64 + 220*i
        theme.icon(s, icon, x-3, 368, 45, NAVY, '#E6EDF3')
        line(s, x, 425, x+187, 425, '#A0B3C3', 2)
        txt(s, name, x, 443, 207, 28, NAVY, True)
        txt(s, caption, x, 493, 205, 21, GRAY)
    line(s, 64, 580, 1136, 580)
    txt(s, '試用期間　2026/09/29 – 12/28', 64, 604, 580, 19, GRAY)
    txt(s, '進度截至 12/17', 940, 604, 206, 19, GRAY)


def release(s):
    txt(s, '這次由架構部在主機啟動 WinCD，我把上版文件的操作順序寫進部署設定。', 64, 151, 1080, 24, GRAY)
    rect(s, 64, 223, 402, 315, MINT)
    txt(s, '每台部署檔案數', 96, 259, 345, 24, DONE, True)
    txt(s, '3,144', 90, 294, 365, 103, NAVY, True)
    txt(s, '版本包約 300 MB', 96, 457, 345, 25, NAVY)
    for i, (title, desc) in enumerate([('備份與清理', '備份受影響的檔案，清理 67 個舊路徑'), ('換檔與編譯', '部署新版檔案，在 4 處執行 Java 編譯'), ('Windows 服務', '停啟 4 個服務，其中 3 個要重新安裝')]):
        y = 226 + 110*i
        brief.marker(s, 540, y+18, DONE)
        txt(s, title, 578, y, 556, 26, NAVY, True)
        txt(s, desc, 578, y+43, 556, 23)
    status(s, 'next', '下一步', 64, 580, 117)
    txt(s, '驗證從平台放行到主機自動換版的完整流程。', 202, 584, 909, 23, PLAN, True)


def platform(s):
    milestones = [
        ('9/29 – 10 月底', '完成行外 POC'),
        ('11/6 – 11/13', '建置測試環境'),
        ('11/16 – 11/20', '測試環境跑通 CI/CD'),
        ('11/27 – 12/4', '建置正式環境'),
        ('12/17　進行中', '分批安裝 AZAGENT'),
    ]
    # One shared axis, one date and one outcome per stage.
    centers = [160 + 220*i for i in range(len(milestones))]
    line(s, centers[0], 237, centers[-2], 237, '#A9C9C1', 4)
    line(s, centers[-2], 237, centers[-1], 237, '#A1BBD6', 4)
    for i, (x, (date, label)) in enumerate(zip(centers, milestones)):
        active = i == len(milestones)-1
        if active:
            s.circle(x, 237, 16, PLAN)
            s.path([(x, 228), (x, 237), (x+8, 241)], WHITE, 3)
        else:
            brief.marker(s, x, 237, DONE)
        txt(s, date, x-108, 166, 216, 21, PLAN if active else DONE, True, 'center')
        txt(s, label, x-108, 276, 216, 21, PLAN if active else NAVY, True, 'center')

    rect(s, 64, 329, 1072, 58, MINT)
    txt(s, '測試環境實測', 79, 344, 144, 20, DONE, True)
    txt(s, 'GitLab Webhook 觸發 ADO Pipeline → 從 GitLab 取回程式碼 → 建置 → 部署至 VM 指定路徑',
        226, 345, 905, 19, NAVY)
    status(s, 'done', 'CI/CD 架構規劃完成', 64, 411, 238)
    txt(s, '測試與正式環境各有一套 Azure DevOps Server，兩套共用同一個 GitLab。',
        321, 417, 840, 20, NAVY)
    rect(s, 64, 488, 223, 145, '#E7EDF2')
    txt(s, 'GitLab', 66, 512, 219, 28, NAVY, True, 'center')
    txt(s, '僅負責 Git 版控', 66, 570, 219, 21, GRAY, False, 'center')
    line(s, 287, 560, 328, 560, GRAY, 2.5)
    for i, env in enumerate(('測試環境', '正式環境')):
        y = 474 + i*94
        s.path([(328, 560), (328, y+39), (371, y+39)], GRAY, 2.5, arrow=True)
        rect(s, 380, y, 756, 78, MINT)
        txt(s, env, 396, y+23, 119, 22, DONE, True)
        line(s, 515, y+16, 515, y+62, '#A5C9BF')
        txt(s, 'CI 建置', 535, y+8, 230, 21, NAVY, True, 'center')
        txt(s, 'Build Agent', 535, y+41, 230, 19, GRAY, False, 'center')
        s.path([(775, y+39), (839, y+39)], DONE, 2.5, arrow=True)
        txt(s, 'CD 部署', 851, y+8, 255, 21, NAVY, True, 'center')
        txt(s, 'Deploy Agent', 851, y+41, 255, 19, GRAY, False, 'center')


def rollout(s):
    txt(s, '各站點須先開通防火牆，才能安裝 AZAGENT 並測試連線。', 64, 149, 1080, 24, GRAY)
    w = 1072 * 7 / 46
    rect(s, 64, 235, w, 90, DONE)
    rect(s, 64+w, 235, 1072-w, 90, SAND)
    txt(s, '7 台', 64, 251, w, 41, WHITE, True, 'center')
    txt(s, '39 台', 64+w, 251, 1072-w, 41, WAIT, True, 'center')
    status(s, 'done', '已完成', 64, 364, 121)
    txt(s, '內湖', 206, 366, 200, 26, NAVY, True)
    txt(s, '防火牆已開通，7 台均已安裝並測試連線。', 64, 428, 509, 22)
    status(s, 'wait', '待開通', 604, 364, 121)
    txt(s, '板一、板二', 746, 366, 361, 26, NAVY, True)
    txt(s, '待防火牆開通，預計 12/21–12/24 安裝 39 台。', 604, 428, 545, 22)
    line(s, 64, 506, 1136, 506)
    status(s, 'next', '下一步驗證', 64, 554, 171)
    for i, (x, label) in enumerate([(274, '送檔至指定路徑'), (612, '觸發既有換版 BAT'), (982, '核對結果')]):
        txt(s, label, x, 556, [254, 297, 168][i], 25, NAVY, True)
        if i < 2:
            u = [510, 881][i]
            s.path([(u, 574), (u+61, 574)], PLAN, 3, arrow=True)


def adoption(s):
    status(s, 'active', '導入初期', 64, 157, 145)
    txt(s, '先讓部門同仁熟悉如何用任務卡分工、回報進度與交接。', 231, 160, 909, 23, PLAN, True)
    status(s, 'done', '已完成', 64, 234, 131)
    txt(s, '行內測試版的功能與修正', 218, 238, 894, 23, DONE, True)
    for i, (question, answer) in enumerate([('誰能登入、開專案？', '串接行內 AD，按角色授權，支援建案審核。'), ('如何追蹤日常任務？', '在工作區自訂看板，依任務性質套用專案範本。'), ('交接出了問題怎麼查？', '保留稽核紀錄，修正漏派工和斷線後重複執行。')]):
        y = 307+i*75
        line(s, 64, y-17, 1136, y-17)
        txt(s, question, 64, y, 410, 25, NAVY, True)
        txt(s, answer, 475, y, 660, 23)
    line(s, 64, 529, 1136, 529)
    txt(s, '交流與邀請', 64, 566, 183, 21, GRAY, True)
    txt(s, '我們與專案開發部交流時，介紹了 Aigile，也邀請對方試用。', 247, 564, 896, 22, GRAY)


def health(s):
    txt(s, 'Windows Update 後要逐台登入數十台主機。我會先在測試環境驗證以下流程。', 64, 152, 1095, 24, GRAY)
    rect(s, 64, 259, 321, 225, SKY)
    txt(s, '重啟後', 96, 289, 265, 22, PLAN, True)
    txt(s, '依清單檢查\n服務狀態', 96, 344, 260, 32, NAVY, True)
    for y, label, detail in [(285, '已符合預期', '保留原狀，記錄檢查結果。'), (447, '應該執行，卻已停止', '嘗試啟動後再查一次，列出仍異常的主機。')]:
        s.path([(385, 372), (447, 372), (447, y), (509, y)], PLAN, 3, arrow=True)
        txt(s, label, 546, y-34, 577, 26, NAVY, True)
        txt(s, detail, 546, y+13, 593, 23)
    line(s, 64, 544, 1136, 544)
    status(s, 'wait', '安裝前提', 64, 576, 144)
    txt(s, '請全景先申請防火牆開通，再安排 Agent 安裝與連線驗證。', 234, 579, 909, 22)


def mail(s):
    txt(s, '我們正在開發 MailOps（暫名），把 Outlook 來信整理成案件，追蹤負責人與回覆期限。', 64, 152, 1095, 23, GRAY)
    txt(s, '交接清單示意', 64, 238, 540, 22, NAVY, True)
    brief.grid(s, [['案件', '負責人', '目前狀態', '下一步'], ['客訴 A', '尚未指派', '待接手', '確認承辦同仁'], ['需求 B', '同仁甲', '待回覆', '確認首次回覆期限']], [202, 235, 241, 394], 288, 78, 24, emphasis=True)
    status(s, 'next', '試用後觀察', 64, 565, 168)
    txt(s, '未指派案件數、首次回覆時間、逾期件數', 262, 567, 853, 25, NAVY, True)


def closing(s):
    txt(s, '這三個月，我學會先看同仁怎麼做，再挑出最容易漏掉的步驟。', 64, 152, 1080, 24, GRAY)
    rows = [('wait', '待開通', '精誠', '板一、板二待防火牆開通', '預計 12/21–12/24 安裝 39 台並測試連線。'),
            ('next', '預計測試', '全景', '先在測試環境驗證', '列出主機重啟後仍未正常運行的服務。'),
            ('next', '預計示範', 'Aigile', '12/21 部門月會', '明年與專開、資安推動正式導入。')]
    for i, (k, label, project, condition, aim) in enumerate(rows):
        y = 257 + i*102
        line(s, 64, y-26, 1136, y-26)
        status(s, k, label, 64, y, 143)
        txt(s, project, 238, y+3, 124, 25, NAVY, True)
        txt(s, condition, 372, y+5, 309, 22, NAVY, True)
        txt(s, aim, 684, y+5, 470, 21)
    line(s, 64, 538, 1136, 538)
    status(s, 'active', '持續開發', 64, 578, 145)
    txt(s, '優化 WinCD，開發 MailOps，讓同仁更快找出需要處理的問題。', 239, 581, 901, 23, NAVY, True)


LAYOUTS = [cover, release, platform, rollout, brief.teams, brief.pilot, adoption, brief.checkpoint, health, mail, closing]
HEADERS = [None, ('done', '正式換版完成'), None, None, ('done', '已自動化'), ('done', '試用案例完成'), None,
           None, ('next', '規劃測試'), ('active', '開發中'), None]


def make_scenes():
    notes = (OUT / 'speaker-notes.md').read_text(encoding='utf-8')
    parts = re.findall(r'^## \d+｜([^\n]+)\n(.*?)(?=^## |\Z)', notes, re.M | re.S)
    data = dict(title=parts[0][0], baseline='2026/12/17', slides=[])
    scenes = []
    for i, ((title, body), layout, header, chapter) in enumerate(zip(parts, LAYOUTS, HEADERS, brief.LABELS, strict=True)):
        data['slides'].append(dict(title=title, notes=body.strip(), source=''))
        s = theme.Scene()
        rect(s, 0, 0, 1200, 675, PAPER)
        if i:
            chapter = {platform: 'CI/CD　／　行內部署平台', mail: 'MailOps　／　案件追蹤'}.get(layout, chapter)
            txt(s, chapter, 64, 31, 716, 18, GRAY, True)
            if header:
                width = 59 + 19*len(header[1])
                status(s, *header, 1056-width, 22, width)
            txt(s, f'{i+1:02d}', 1095, 31, 60, 18, GRAY, True)
        txt(s, title, 64, 75 if i else 147, 1095, 37 if i else 67, NAVY, True, role='title')
        layout(s)
        # Keep example data and column names visually separate from project status.
        for item in s.items:
            if layout in (brief.pilot, brief.teams, mail, brief.checkpoint):
                if item.get('kind') == 'text' and item['color'] == brief.TEAL:
                    item['color'] = NAVY
                if item.get('kind') == 'box' and item['fill'] in (brief.AMBER, brief.BLUE):
                    item['fill'] = GRAY
                if layout is brief.checkpoint and item.get('color') == brief.AMBER:
                    item['color'] = PLAN
        scenes.append(s)
    return data, scenes


def comparison():
    font = ImageFont.truetype(str(theme.FONT_DIR/'msjhbd.ttc'), 24)
    for name, pages, mono in [('comparison', (1, 4, 8, 11), False), ('grayscale', (4, 8, 10, 11), True)]:
        sheet = Image.new('RGB', (1660, 528*len(pages)+24), '#E1E8ED')
        pen = ImageDraw.Draw(sheet)
        for j, page in enumerate(pages):
            for i, folder in enumerate([OUT if mono else brief.OUT, OUT]):
                x, y = 21+i*820, 18+j*528
                label = (['彩色', '灰階'] if mono else ['現場版', '淺底版'])[i]
                pen.text((x, y), f'{page:02}　{label}', font=font, fill=NAVY)
                with Image.open(folder/f'preview-{page:02}.png') as pic:
                    pic = pic.convert('RGB')
                    pic.thumbnail((798, 449), Image.Resampling.LANCZOS)
                    sheet.paste(ImageOps.grayscale(pic) if mono and i else pic, (x, y+45))
        sheet.save(OUT/f'{name}.png')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--office')
    args = cli.parse_args()
    OUT.mkdir(exist_ok=True)
    data, scenes = make_scenes()
    deck = brief.save_slides(data, scenes, TARGET, flat=True)
    if args.office:
        brief.export(args.office, deck, TARGET)
        comparison()

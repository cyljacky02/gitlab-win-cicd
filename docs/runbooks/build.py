"""Rebuild the offline handbook with python docs/runbooks/build.py."""
from html import escape
from pathlib import Path
import re
from urllib.parse import unquote

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent
GROUPS = {
    '現場操作': {
        'ado-shared-cicd': '多應用程式共用 CI/CD',
        'ado-manual-vm-delivery': '手動交付 GitLab 檔案',
        'gitlab-ado-project-vm-quickstart': '專案設定與 VM 驗收',
    },
    '安裝與串接': {
        'ado-server-express-offline-install': 'ADO Server 離線安裝',
        'gitlab-ado-from-scratch': '從零設定自動取碼',
        'gitlab-ado-integration': 'VM1 與 VM2 串接',
    },
    '測試與交付': {
        'gitlab-ado-source-build': '連線測試與指定 SHA 取碼',
        'gitlab-ado-webhook-smoke': 'Webhook 觸發測試',
        'gitlab-ado-file-delivery': '交付完整原始碼 ZIP',
        'gitlab-ado-approval-delivery': '核准後交付 ZIP',
    },
}


def render(name, title, group, names):
    source = (ROOT / f'{name}.md').read_text(encoding='utf-8-sig')
    md = MarkdownIt('commonmark', {'html': False}).enable(['table', 'strikethrough'])
    page = BeautifulSoup(md.render(source), 'html.parser')
    ids = set()
    for h in page.select('h2,h3,h4,h5,h6'):
        slug = re.sub(r'[^\w -]', '', h.get_text().lower()).replace(' ', '-')
        anchor = f'{name}--{slug}'
        while anchor in ids:
            anchor += '-1'
        ids.add(anchor)
        h['id'] = anchor
    for link in page.select('a[href]'):
        path, _, fragment = unquote(link['href']).partition('#')
        if not path or path in names:
            ref = path.removesuffix('.md') or name
            link['href'] = '#' + ref + ('--' + fragment if fragment else '')
    for table in page.select('table'):
        table.wrap(page.new_tag('div', attrs={'class': 'table', 'tabindex': '0'}))
    for li in page.select('li'):
        text = li.find(string=True)
        if text and re.match(r'^\[ \] ', text):
            li['class'] = 'task'
            text.replace_with(page.new_tag('input', attrs={'type': 'checkbox', 'aria-label': str(text)[4:80] or '完成此項'}), str(text)[4:])
    return (f'<article id="{name}" data-title="{escape(title)}" hidden>'
            f'<div class="crumb">{group}　 /　 {escape(title)}</div>{page}</article>')


def build():
    names = {p.name for p in ROOT.glob('*.md')}
    groups = GROUPS.copy()
    extra = names - {name + '.md' for group in groups.values() for name in group}
    if extra:
        groups['其他指南'] = {Path(p).stem: Path(p).stem for p in sorted(extra)}
    nav, pages = [], []
    for group, docs in groups.items():
        nav.append(f'<h2>{group}</h2>')
        for name, title in docs.items():
            nav.append(f'<a href="#{name}">{escape(title)}</a>')
            pages.append(render(name, title, group, names))
    template = (ROOT / 'reader.html.in').read_text(encoding='utf8')
    output = template.replace('<!--NAV-->', '\n'.join(nav)).replace('<!--PAGES-->', '\n'.join(pages))
    html = BeautifulSoup(output, 'html.parser')
    for link in html.select('a[href^="#"]'):
        if not html.find(id=link['href'][1:]):
            raise ValueError(f"Missing heading: {link['href']}")
    (ROOT / 'index.html').write_bytes(output.encode('utf8'))
    print(f'Generated {len(pages)} guides in docs/runbooks/index.html')


if __name__ == '__main__':
    build()

#!/usr/bin/env python3
"""느린 오후(Slow Afternoon) 정책 페이지 렌더러 — 개인정보처리방침·계정 삭제 안내·이용약관.

정본은 같은 폴더의 JSON 세 개다 (10개 언어, 언어별 {name, title, effective, sections}).
  - content.json         → ../privacy.html, ../privacy_ko.md   (ctw·ttm·star_settlers와 같은 형식)
  - account_delete.json  → ../account-delete.html             (Play 데이터 보안 '계정 삭제 URL')
  - terms.json           → ../terms.html, ../terms_ko.md
  - name: 언어 이름 (상단 nav 링크와 섹션 h1 꼬리에 쓰임)
  - title: 섹션 h1 제목
  - effective: 시행일 라벨 (렌더 시 "<라벨>: <EFFECTIVE_DATE>")
  - sections: [[heading, body], ...]  번호는 렌더러가 붙인다. 본문은 일반 텍스트이며
    URL(https://...)과 이메일은 자동으로 링크가 된다. 빈 줄(\n\n)로 문단을 나눈다.
    문단의 모든 줄이 "- "로 시작하면 글머리표 목록, "1. "처럼 숫자로 시작하면 번호 목록이 된다.

사용:
  python3 render.py            # 세 페이지와 _ko.md 생성
  python3 render.py --md-out <path>   # 게임 저장소용 개인정보처리방침 md도 함께 생성
"""
import argparse
import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE.parent

APP_NAME = '느린 오후 (Slow Afternoon)'
PACKAGE = 'com.mkideabox.myparadise.jeju'
DEVELOPER = 'mkideabox'
EMAIL = 'mkideabox@gmail.com'
# 문서별 시행일. 내용을 바꾼 문서만 날짜를 올린다 (2026-12-11: 개인정보처리방침만 바뀜).
# 2026-12-12: 산 코인 서버 지갑 — 개인정보처리방침·계정 삭제 안내. 시행일은 출시(웹훅 등록)일이 정해지면 그 날짜로 바꾼다.
EFFECTIVE_DATES = {'privacy': '2026-12-12', 'delete': '2026-12-12', 'terms': '2026-12-07'}
EFFECTIVE_DATE = EFFECTIVE_DATES['privacy']  # 렌더 중인 문서의 시행일 (main 이 문서마다 바꾼다)
BASE_URL = 'https://rumururu.github.io/mkideabox/slow_afternoon/'
LANGS = ['ko', 'en', 'ja', 'zh', 'es', 'fr', 'de', 'pt', 'ru', 'id']
HTML_LANG = {'zh': 'zh-Hans', 'pt': 'pt-BR'}  # <section lang> 값이 언어 코드와 다른 경우

DOCS = {
    # key: (source json, html file, ko md file or None, page title)
    'privacy': ('content.json', 'privacy.html', 'privacy_ko.md', '개인정보처리방침 &middot; Privacy Policy'),
    'delete': ('account_delete.json', 'account-delete.html', None, '계정 삭제 안내 &middot; Account Deletion'),
    'terms': ('terms.json', 'terms.html', 'terms_ko.md', '이용약관 &middot; Terms of Use'),
}

CSS = """body { font-size: 1.05rem; line-height: 1.7; margin: 0 auto; padding: 1.5rem 1rem 4rem; max-width: 46rem;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans KR', 'Noto Sans JP', 'Noto Sans SC', sans-serif; color: #1a1a1a; background: #fff; }
h1 { font-size: 1.55rem; line-height: 1.35; margin: 2.2em 0 .25em; }
h1:first-of-type { margin-top: 0; }
h2 { font-size: 1.15rem; margin-top: 1.6em; }
.meta { color: #666; font-size: .92rem; margin: 0 0 1.5em; }
.meta code { background: #f2f2f2; padding: .1em .35em; border-radius: 3px; }
nav { margin: 1.2em 0 2em; font-size: .95rem; display: flex; flex-wrap: wrap; gap: .4em 1em; }
section { border-top: 1px solid #e2e2e2; }
li { margin: .25em 0; }
a { color: #2b5fbf; word-break: break-all; }
@media (prefers-color-scheme: dark) {
  body { background: #17181a; color: #e6e6e6; } section { border-color: #333; }
  .meta { color: #9a9a9a; } .meta code { background: #232427; } a { color: #7aa7f0; }
}"""

_LINK = re.compile(r"(https?://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+|[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
_TRAIL = '.,;:!?)»」'
_NUM = re.compile(r'^\d+\.\s')


def linkify(text: str) -> str:
    """일반 텍스트를 HTML 로 이스케이프하고 URL·이메일을 <a> 로 바꾼다."""
    out, pos = [], 0
    for m in _LINK.finditer(text):
        tok = m.group(0)
        while tok and tok[-1] in _TRAIL:
            tok = tok[:-1]
        end = m.start() + len(tok)
        out.append(html.escape(text[pos:m.start()]))
        href = tok if tok.startswith('http') else 'mailto:' + tok
        out.append(f'<a href="{html.escape(href)}">{html.escape(tok)}</a>')
        pos = end
    out.append(html.escape(text[pos:]))
    return ''.join(out)


def render_para(para: str) -> str:
    lines = para.split('\n')
    # 머리 문장 + 목록 (예: "…두 가지입니다.\n- …\n- …")
    first_item = next((i for i, l in enumerate(lines) if l.startswith('- ') or _NUM.match(l)), None)
    if first_item and all(l.startswith('- ') or _NUM.match(l) for l in lines[first_item:]):
        return render_para('\n'.join(lines[:first_item])) + render_para('\n'.join(lines[first_item:]))
    if all(l.startswith('- ') for l in lines):
        return '<ul>' + ''.join(f'<li>{linkify(l[2:])}</li>' for l in lines) + '</ul>'
    if all(_NUM.match(l) for l in lines):
        return '<ol>' + ''.join(f'<li>{linkify(_NUM.sub("", l, 1))}</li>' for l in lines) + '</ol>'
    return '<p>' + '<br>'.join(linkify(l) for l in lines) + '</p>'


def effective(lang: dict) -> str:
    return f"{lang['effective']}: {EFFECTIVE_DATE}"


def render_html(content: dict, page_title: str) -> str:
    nav = ''.join(f'<a href="#{c}">{html.escape(content[c]["name"])}</a>' for c in LANGS)
    others = ' &middot; '.join(f'<a href="{BASE_URL}{DOCS[k][1]}">{DOCS[k][3].split(" &middot; ")[0]}</a>' for k in DOCS)
    lines = [
        '<!DOCTYPE html>',
        '<html lang="ko">',
        '<head>',
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f'<title>{page_title.replace(" &middot; ", " / ")} - {APP_NAME}</title>',
        '<style>',
        CSS,
        '</style>',
        '</head>',
        '<body>',
        f'<h1>{page_title}</h1>',
        f'<p class="meta">{APP_NAME} &middot; <code>{PACKAGE}</code><br>',
        f'개발자 {DEVELOPER} &middot; <a href="mailto:{EMAIL}">{EMAIL}</a> &middot; <a href="https://mkideabox.com">mkideabox.com</a><br>',
        f'시행일 / Effective date: {EFFECTIVE_DATE}<br>',
        f'{others}</p>',
        f'<nav>{nav}</nav>',
    ]
    for c in LANGS:
        lang = content[c]
        lines.append(f'<section id="{c}" lang="{HTML_LANG.get(c, c)}">')
        lines.append(f'<h1>{html.escape(lang["title"])} &middot; {html.escape(lang["name"])}</h1>')
        lines.append(f'<p class="meta">{html.escape(effective(lang))}</p>')
        for i, (heading, body) in enumerate(lang['sections'], 1):
            lines.append(f'<h2>{i}. {html.escape(heading)}</h2>')
            for para in body.split('\n\n'):
                lines.append(render_para(para))
        lines.append('</section>')
    lines += ['</body>', '</html>']
    return '\n'.join(lines) + '\n'


def single_name(html_name: str, c: str) -> str:
    """The one-language page beside the combined one: privacy.html -> privacy_en.html."""
    stem, ext = html_name.rsplit('.', 1)
    return f'{stem}_{c}.{ext}'


def render_single(key: str, c: str, titles: dict) -> str:
    """One language only, for store and in-game links in that language (owner 2026-12-08: 언어별로 따로 연결)."""
    content = titles[key]
    lang = content[c]
    html_name = DOCS[key][1]
    nav = ''.join(
        (f'<strong>{html.escape(content[o]["name"])}</strong>' if o == c else
         f'<a href="{single_name(html_name, o)}" hreflang="{HTML_LANG.get(o, o)}">{html.escape(content[o]["name"])}</a>')
        for o in LANGS)
    others = ' &middot; '.join(f'<a href="{single_name(DOCS[k][1], c)}">{html.escape(titles[k][c]["title"])}</a>' for k in DOCS)
    lines = [
        '<!DOCTYPE html>',
        f'<html lang="{HTML_LANG.get(c, c)}">',
        '<head>',
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f'<title>{html.escape(lang["title"])} - {APP_NAME}</title>',
        f'<link rel="alternate" hreflang="x-default" href="{BASE_URL}{html_name}">',
        '<style>',
        CSS,
        '</style>',
        '</head>',
        '<body>',
        f'<nav>{nav}</nav>',
        f'<h1>{html.escape(lang["title"])}</h1>',
        f'<p class="meta">{APP_NAME} &middot; <code>{PACKAGE}</code><br>',
        f'{DEVELOPER} &middot; <a href="mailto:{EMAIL}">{EMAIL}</a> &middot; <a href="https://mkideabox.com">mkideabox.com</a><br>',
        f'{html.escape(effective(lang))}<br>',
        f'{others}</p>',
    ]
    for i, (heading, body) in enumerate(lang['sections'], 1):
        lines.append(f'<h2>{i}. {html.escape(heading)}</h2>')
        for para in body.split('\n\n'):
            lines.append(render_para(para))
    lines += ['</body>', '</html>']
    return '\n'.join(lines) + '\n'


def render_md(lang: dict, public_url: str, game_doc: bool) -> str:
    out = [f'# {lang["title"]} (느린 오후)', '']
    if game_doc:
        out += [f'- {effective(lang)}',
                f'- 게시 URL: {public_url} (10개 언어, 원본: `~/VSCodeProject/mkideabox/slow_afternoon/source/`)']
    else:
        out.append(effective(lang))
    out.append('')
    for i, (heading, body) in enumerate(lang['sections'], 1):
        out += [f'## {i}. {heading}', body, '']
    return '\n'.join(out)


def main() -> None:
    global EFFECTIVE_DATE
    ap = argparse.ArgumentParser()
    ap.add_argument('--md-out', help='게임 저장소용 개인정보처리방침 md 경로 (선택)')
    a = ap.parse_args()
    titles = {k: json.loads((HERE / v[0]).read_text(encoding='utf-8')) for k, v in DOCS.items()}
    for key, (src, html_name, md_name, title) in DOCS.items():
        EFFECTIVE_DATE = EFFECTIVE_DATES[key]
        content = titles[key]
        assert list(content) == LANGS, (src, list(content))
        for c in LANGS:
            assert len(content[c]['sections']) == len(content['ko']['sections']), (src, c)
        (OUT_DIR / html_name).write_text(render_html(content, title), encoding='utf-8')
        if md_name:
            (OUT_DIR / md_name).write_text(render_md(content['ko'], BASE_URL + html_name, False), encoding='utf-8')
        if key == 'privacy' and a.md_out:
            Path(a.md_out).write_text(render_md(content['ko'], BASE_URL + html_name, True), encoding='utf-8')
        for c in LANGS:
            (OUT_DIR / single_name(html_name, c)).write_text(render_single(key, c, titles), encoding='utf-8')
        print(f'{html_name}: {len(LANGS)} languages (+ one page each), {len(content["ko"]["sections"])} sections')


if __name__ == '__main__':
    main()

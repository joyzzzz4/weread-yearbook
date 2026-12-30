"""Print edition. Only change presentation and keep the report's original evidence."""
from html import escape
from pathlib import Path
import base64
import re

SHEET = re.compile(r'<section\b[^>]*\bclass="sheet\b[^"]*"[^>]*\bdata-page="(\d+)"[^>]*>')
MOTIFS = {"词云图":"pen", "书间对话":"typebar", "阅读性格":"reader", "阅读指纹":"datestamp",
          "阅读生物钟":"stack", "一周阅读节律":"stack", "时间的去向":"watch", "年度阅读花园":"flower", "来年书单":"catalogue"}
SCENES = ("hand","lens","walk","shelf","cloth","gallery","ribbon")
PRINTS = {"lens","cloth","gallery","ribbon","reader","typebar","datestamp","watch"}
ENGLISH = {"阅读书架":"READING<br>SHELF", "来年书单":"WHAT TO<br>READ NEXT", "词云图":"WORDS IN<br>THE MARGINS", "书间对话":"READING IN<br>DIALOGUE",
           "阅读性格":"A READER IN<br>TWELVE MONTHS", "阅读指纹":"DAILY<br>READING PRINT",
           "阅读生物钟":"READING<br>CLOCK", "一周阅读节律":"READING BY<br>WEEKDAY",
           "时间的去向":"WHERE MY<br>TIME WENT", "年度阅读花园":"A GARDEN<br>OF BOOKS"}


def masthead(page, year, title, scene, summary=""):
    latin = ENGLISH.get(title, f'{year} —<br>READING<br>ARCHIVE')
    level = "h2"
    css = "photograph new-print" if scene.split()[0] in PRINTS else "photograph"
    folio = f'<span class="folio">P.{page}</span>'
    note = f'<div class="plate-note">{summary or "WEREAD<br>READING LOG"}</div>'
    return f"""<header class="plate scene-{scene}">
      <div class="{css}" aria-hidden="true"></div>
      <div class="registration" aria-hidden="true"><i></i><b></b></div>
      <div class="letterpress" lang="en">{latin}</div>
      <{level} class="plate-title">{title}<sup aria-hidden="true">*</sup></{level}>
      {note}{folio}
      <div class="proof" aria-hidden="true"></div>
    </header>"""


def apply_page_editions(markup):
    """Reuse the same masthead and numbered margin for snapshots and new reports."""
    markup = re.sub(r' data-edition="(?:light|dark)"', '', markup)
    pieces = []
    starts = list(SHEET.finditer(markup))
    pieces.append(markup[:starts[0].start()])
    year = re.search(r'<h1 class="year">([^<]+)</h1>',markup)[1]
    idx = 0
    occurrences = {}
    for n, found in enumerate(starts):
        page = found[1]
        part = markup[found.end():starts[n+1].start() if n+1<len(starts) else None]
        is_list = 'all-books-page' in found[0]
        chapter = 'analytical' in found[0]
        if page == "00":
            title, scene, summary = "阅读记录", "pages", ""
            cut = part.index('<dl class="stats">')
        elif is_list:
            title, scene = ("无划线书目" if "paired-books-page" in found[0] else "阅读记录"), SCENES[idx % len(SCENES)]
            idx += 1
            cut = part.index('<ol class="book-list')
            summary = re.search(r'<div class="page-summary">(.*?)</div>',part[:cut],re.S)[1].strip()
        elif chapter:
            title = re.search(r'<h2 class="analysis-title">([^<]+)',part)[1]
            scene = MOTIFS[title]
            cut = part.index('</div>',part.index('class="analysis-heading"'))+6
            summary = str(int(year[-4:])+1)+"<br>READING LIST" if title=="来年书单" else year+"<br>READING LOG"
        else:
            title, scene, summary = "阅读书架", "shelf", ""
            cut = part.index('<div class="shelf">')
        part = part[cut:]
        if is_list:
            start = int(re.search(r'<ol class="book-list(?: paired-list)?" start="(\d+)"',part)[1])
            ranks = iter(range(start, start + part.count('class="book-row"')))
            part = re.sub(r'<li class="book-row"[^>]*>',lambda m: m[0]+f'<span class="item-index">[ {next(ranks):02}* ]</span>',part)
        seen = occurrences.get(scene,0)
        occurrences[scene] = seen + 1
        if seen:
            scene += " variation-" + str(1+(seen-1)%3)
        pieces.append(found[0][:-1]+' data-edition="light">'+masthead(page, year, title, scene, summary)+part)
    return ''.join(pieces)


def print_css(assets):
    files = ("posters.css","analytical.css","all_posters.css","dialogue.css","yearbook.css","archive.css")
    css = "\n".join((assets/n).read_text() for n in files)
    for key,name in (("PRINT_ATLAS","reading-print"),("NEW_ATLAS","detail-print"),("INDEX_PHOTO","catalogue")):
        css = css.replace(key,picture(name))
    return css


def picture(name):
    data=(Path(__file__).resolve().parents[1]/"assets"/(name+".png")).read_bytes()
    return "data:image/png;base64,"+base64.b64encode(data).decode("ascii")


def filters():
    return """<svg class="inks" width="0" height="0" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
      <defs><filter id="intaglio" color-interpolation-filters="sRGB">
        <feColorMatrix type="saturate" values="0"/>
        <feComponentTransfer>
          <feFuncR type="linear" slope=".95" intercept=".05"/>
          <feFuncG type="linear" slope=".75" intercept=".25"/>
          <feFuncB type="linear" slope=".75" intercept=".25"/>
        </feComponentTransfer></filter>
</defs></svg>"""



def archive_markup(period):
    def icon(path):
        return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{path}"/></svg>'
    return filters()+f"""
<header class="archive-bar" hidden>
  <a class="archive-name" href="#page-front" aria-label="返回封面">WEREAD <i>/</i> {escape(period)}</a>
  <details class="archive-index">
    <summary>{icon("M2 5h20M2 12h20M2 19h20")}目录</summary>
    <nav aria-label="报告目录"><ol></ol></nav>
  </details>
  <button class="expand" aria-label="全屏" title="全屏" hidden>{icon("M3 9V3h6M15 3h6v6M3 15v6h6M15 21h6v-6")}{icon("M9 3v6H3M21 9h-6V3M3 15h6v6M15 21v-6h6")}</button>
</header>
<nav class="book-nav" aria-label="翻页" hidden>
  <button class="prev" aria-label="上一页" title="上一页 (←)">{icon("M17 2 7 12l10 10")}</button>
  <output aria-live="polite" aria-atomic="true"></output>
  <button class="next" aria-label="下一页" title="下一页 (→)">{icon("M7 2l10 10L7 22")}</button>
</nav>"""


def bind_boards(markup, period):
    """Keep the original interior folios and all statistics intact."""
    year = escape(period)
    spine = f'<span class="spine-title" aria-hidden="true">WEREAD　 /　 READING ARCHIVE　 /　 {year}</span>'
    cloth = f'<img class="bookcloth" src="{picture("linen")}" alt="" decoding="sync" loading="eager" aria-hidden="true">'
    front = f"""
<div class="sheet-frame board-frame">
  <section class="board front-board" data-page="front" aria-label="封面">
    {cloth}
    {spine}
    <div class="deboss">
      <div class="volume-date">{year}</div>
      <h1 lang="en">READING<br>ARCHIVE</h1>
      <p class="zh-title">阅读年鉴</p>
      <p class="imprint">WEREAD</p>
    </div>
  </section>
</div>"""
    back = f"""
<div class="sheet-frame board-frame">
  <section class="board back-board" data-page="back" aria-label="封底">
    {cloth}
    {spine}
    <div class="deboss">
      <div class="sprig" aria-hidden="true"><img class="botanical" src="{picture("botanical")}" alt="" decoding="sync" loading="eager" aria-hidden="true"></div>
      <p class="colophon">阅读年鉴</p>
      <p class="end-year">{year}</p>
      <p class="imprint">WEREAD</p>
    </div>
  </section>
</div>"""
    return front + markup + back

"""Assemble the fixed poster layout; all data and editorial text come from the job."""
import argparse
import base64
from collections import Counter
from datetime import date
import html
from html.parser import HTMLParser
import io
import json
import math
from pathlib import Path
import re
import subprocess

from fontTools import subset
from fontTools.ttLib import TTFont

from archive import apply_page_editions, archive_markup, print_css, bind_boards
from charts import duration_text
from collect import month_starts

ROOT = Path(__file__).resolve().parents[1]


def esc(value):
    return html.escape(str(value), quote=True)


def data_uri(blob, mime):
    return f"data:{mime};base64," + base64.b64encode(blob).decode("ascii")


def title(book):
    if book["imported"]:
        return book["title"]
    name = re.sub(r"[（【].*[）】]$", "", book["title"]).strip() or book["title"]
    return name.split("：",1)[0] if len(name)>12 and "：" in name else name


def cover(book, css):
    name = esc(title(book))
    if book.get("image"):
        return f'<img class="{css}" src="{book["image"]}" alt="{name}封面" title="{name}">'
    return f'<div class="{css} cover-placeholder" role="img" aria-label="{name}封面暂不可取得">{name}<span>封面暂不可取得</span></div>'


def header(page, data):
    year = period_year(data)
    label = "WEREAD · READING LOG" if page == 0 else f"{year} · 阅读记录"
    return f'<header class="running"><span>{label}</span><span>P.{page:02}</span></header>'


def footer(page, last, data, detail=""):
    extra = f'<span class="footer-detail">{esc(detail)}</span>' if detail else ""
    return f'<footer class="footer"><span>数据来源：{esc(data["source"])}</span>{extra}<span>{page:02} / {last:02}</span></footer>'


def period_year(data):
    first, last = data["start"][:4], data["end"][:4]
    return first if first == last else f"{first}–{last}"


def all_sheets_numbers(number):
    if number <= 4:
        return [number] if number else []
    groups = math.ceil(number / 4)
    base, extra = divmod(number, groups)
    return [base + (i < extra) for i in range(groups)]


def shelf(books, label):
    images = "".join(f'<li>{cover(book, "shelf-image")}</li>' for book in books)
    return f'<div class="shelf"><div class="shelf-head"><h2>年度书架</h2><span class="shelf-label lime">{esc(label)}</span></div><ol class="covers" aria-label="按阅读时长排序的全部书封">{images}</ol></div>'


def cover_page(data, last, books, first_chunk):
    total = data["total_seconds"]
    count = len(books)
    longest = max((b["seconds"] for b in books if b["seconds"] is not None), default=None)
    divisor = sum(b["seconds"] is not None for b in books) if data.get("partial_total") else count
    values = [
        ("读过", str(count), "本", ""),
        ("读完", str(sum(b["finished"] for b in books)), "本", ""),
        ("合计阅读时长", hours(total), "小时" if total is not None else "", " lime"),
        ("平均每本", hours(total / divisor if total is not None and divisor else None), "小时" if total is not None and count else "", " lime"),
        ("单本最长", hours(longest), "小时" if longest is not None else "", " lime"),
    ]
    stats = "".join(f'<div class="stat"><dt>{label}</dt><dd><span class="stat-value{accent}">{number}</span><span class="stat-unit">{unit}</span></dd></div>' for label, number, unit, accent in values)
    year = period_year(data)
    range_class = " multi-year" if "–" in year else ""
    caveat = "平均每本按区间总时长除以读过本数计算。" if total is not None and count else "区间总时长或平均每本暂无法核验。"
    if data.get("records_only"):
        caveat = f"书架与统计包括全部 {count} 本，后续分析仅使用选定的 {data['analysis_count']} 本。"
    elif data.get("partial_total"):
        caveat = f"时长与均值仅统计所选书目中有可核验时长的 {divisor} 本。"
    elif data.get("filtered"):
        caveat = "本册仅统计选定书目，阅读时长按单书记录汇总。"
    elif data.get("calendar_end") and total is not None:
        caveat = "平均每本按年度总时长除以读过本数计算。"
    else:
        caveat = f"{data['start']} 至 {data['end']} · {caveat}"
    return f"""
    <section class="sheet cover all-cover{range_class}" data-page="00" aria-label="书架与统计">
      {header(0, data)}
      <div class="cover-heading"><h1 class="year">{year}</h1><p>阅读记录</p></div>
      <dl class="stats">{stats}</dl>
      <p class="cover-method">{caveat}</p>
      {shelf(first_chunk, f'按阅读时长 · 全部 {count} 本')}
      {footer(0, last, data)}
    </section>"""


def continued_shelf(data, page, last, books, offset):
    return f'<section class="sheet cover all-cover shelf-continuation" data-page="{page:02}">{header(page, data)}<div class="page-heading"><span class="page-number">{page:02}</span><h2 class="page-title">阅读书架<span>READING LOG</span></h2></div>{shelf(books, f"第 {offset + 1:02}–{offset + len(books):02} 本")}{footer(page, last, data)}</section>'


def hours(seconds):
    return f"{seconds / 3600:.1f}" if seconds is not None else "—"


def quote_text(book, compact):
    pool = [item["text"].strip() for item in book["highlights"]] + [item["abstract"].strip() for item in book["reviews"] if item.get("abstract")]
    def width(text):
        return sum(1 if ord(c) > 255 else .54 for c in text if not c.isspace())
    limit = 90 if compact else 120
    full = [q for q in pool if q and width(q) <= limit and q.count("\n") <= 2]
    if full:
        return min(full, key=lambda q: (not q.endswith(("。", "！", "？", "”", ".", "!", "?")), abs(width(q) - 62))), False
    for passage in pool:
        for match in re.finditer(r'(?:^|(?<=[。！？.!?]))\s*([^。！？.!?\n]{10,120}[。！？.!?])', passage):
            if width(match[1]) <= limit:
                return match[1], True
    for passage in pool:
        if passage:
            return passage.splitlines()[0][:limit], True
    return "", False


def book_row(book, compact):
    quote, excerpt = quote_text(book, compact)
    note = '<small class="quote-excerpt">原文节选</small>' if excerpt else ""
    paragraphs = "".join(f"<p>{esc(t)}</p>" for t in quote.splitlines() if t.strip())
    quoted = f'<blockquote class="quote"><span class="quote-mark" aria-hidden="true">“</span><div class="quote-body">{note}{paragraphs}</div></blockquote>' if quote else ""
    time = book["seconds"]
    if time is None:
        duration = '<p class="book-time time-missing">时长待归属</p>'
    else:
        hrs, rem = divmod(time, 3600)
        mins, secs = divmod(rem, 60)
        values = [(hrs, "小时"), (mins, "分")] if hrs else [(mins, "分"), (secs, "秒")] if secs and mins<10 else [(mins, "分钟")]
        parts = "".join(f'<span class="time-part"><span class="time-number">{value}</span><span class="time-unit">{unit}</span></span>' for value, unit in values)
        duration = f'<p class="book-time lime" title="{duration_text(time)}">{parts}</p>'
    status = "本年未读完"
    if book["finished"]:
        status = "已读完" + (f' <time datetime="{book["finish"]}">{book["finish"]}</time>' if book["finish"] else "")
    category = "个人导入" if book["imported"] else book["category"]
    category_html = f'<p class="book-kind">{esc(category)}</p>' if category else ""
    author = " ".join(book["author"].split())
    if " 著" in author:
        author = author.split(" 著",1)[0]
    return f"""
    <li class="book-row" data-status="{"finished" if book["finished"] else "read"}" data-imported="{str(book["imported"]).lower()}">
      <div class="book-cover">{cover(book, "book-image")}</div>
      <div class="book-info">
        <h3 class="book-title" title="{esc(book["title"])}"><span>{esc(title(book))}</span></h3>
        <p class="author">{esc(author or "作者资料未提供")}</p>
        {category_html}{duration}<p class="finish-date">{status}</p>
      </div>
      {quoted}
    </li>"""


def list_page(data, page, last, books, start, paired=False):
    times = [b["seconds"] for b in books if b["seconds"] is not None]
    label = "本页已归属" if len(times) < len(books) else "本页合计"
    tally = f'<p class="page-total lime"><span>{label}</span><strong>{hours(sum(times))}</strong><span>小时</span></p>' if times else ""
    compact = False
    rows = "".join(book_row(b, compact) for b in books)
    return f"""
    <section class="sheet inside all-books-page{" paired-books-page" if paired else ""}" data-page="{page:02}" aria-label="{"无划线书目" if paired else "阅读记录"}">
      {header(page, data)}
      <div class="page-heading">
        <span class="page-number">{page:02}</span><h2 class="page-title">阅读记录<span>READING IN {period_year(data)}</span></h2>
        <div class="page-summary">{tally}<p class="page-range">本页 {len(books)} 本 · 第 {start + 1:02}–{start + len(books):02} 本</p></div>
      </div>
      <ol class="book-list{" paired-list" if paired else ""}" start="{start + 1}">{rows}</ol>
      {footer(page, last, data)}
    </section>"""


def analysis_page(data, page, last, name, english, body, sub="", css="", detail=""):
    subtitle = f'<p class="analysis-intro">{esc(sub)}</p>' if sub else ""
    return f"""
    <section class="sheet analytical {css}" data-page="{page:02}" aria-label="{esc(name)}">
      {header(page, data)}
      <div class="analysis-heading"><span class="page-number">{page:02}</span><h2 class="analysis-title">{esc(name)}<span>{esc(english)}</span></h2></div>
      {subtitle}<div class="analysis-body">{body}</div>{footer(page, last, data, detail)}
    </section>"""


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, text):
        self.parts.append(text)


def font_subset(path, text, index=-1):
    font = TTFont(path, fontNumber=index)
    processor = subset.Subsetter()
    processor.populate(text=text)
    processor.subset(font)
    buffer = io.BytesIO()
    font.save(buffer)
    cff = "CFF " in font
    return data_uri(buffer.getvalue(), "font/otf" if cff else "font/ttf"), "opentype" if cff else "truetype"


def folio_font(folder):
    """Only the year and folio digits need the extra-light display face."""
    path = folder / "SourceHanSerifCN-ExtraLight.otf"
    if not path.is_file():
        return ""
    url, fmt = font_subset(path, "0123456789–")
    return f"@font-face{{font-family:Folio;src:url('{url}') format('{fmt}');font-weight:400;font-display:block;}}"


def choose_fonts(folder):
    dirs = [folder] if folder else [ROOT / "assets" / "fonts", Path.home() / "Library" / "Fonts"]
    for directory in dirs:
        if directory is None:
            continue
        regular = directory / "SourceHanSerifCN-Regular.otf"
        collection = directory / "SourceHanSerif.ttc"
        bold = directory / "SourceHanSerifCN-Bold.otf"
        sans = directory / "SourceHanSansCN-Normal.ttf"
        if not sans.is_file():
            sans = directory / "SourceHanSansCN-Regular.otf"
        if bold.is_file() and sans.is_file():
            if regular.is_file():
                return (regular, -1), (bold, -1), (sans, -1)
            if collection.is_file():
                from fontTools.ttLib import TTCollection
                for i, face in enumerate(TTCollection(collection, lazy=True).fonts):
                    names = face["name"]
                    family = names.getDebugName(16) or names.getDebugName(1) or ""
                    style = names.getDebugName(17) or names.getDebugName(2) or ""
                    if (" SC" in family or "思源宋体" in family) and style.casefold() == "regular" and face["OS/2"].usWeightClass == 400:
                        return (collection, i), (bold, -1), (sans, -1)
    raise RuntimeError("找不到思源宋体常规/粗体和思源黑体。请用 --font-dir 指向相应字体目录。")


def render(snapshot, output, editorial_path, font_dir):
    from pages import cloud, dialogue, garden, fingerprint, clock, monthly_exhibit, treemap

    data = json.loads(snapshot.read_text())
    from editorial import build_next
    if data.get("pending") or not data.get("selection_id") or not data.get("books"):
        raise ValueError("请先通过 select_books.py 确认书目，不能直接渲染候选清单。")
    books = list(data["books"])
    for book in books:
        book.pop("image",None)
    archive = dict(data, analysis_count=len(books))
    if data.get("records_only"):
        extra=json.loads(snapshot.with_name("records.json").read_text())
        if extra["selection_id"] != data["selection_id"]:
            raise ValueError("记录页和分析范围不匹配。")
        for b in extra["books"]:
            if b.get("highlights") or b.get("reviews") or not b.get("record_only"):
                raise ValueError("仅保留记录的书不能附带分析素材。")
            books.append(b)
        books.sort(key=lambda b:(b["seconds"] is None,-(b["seconds"] or 0),b["id"]))
        archive.update(total_seconds=extra["total_seconds"],partial_total=False)
    editorial = json.loads(editorial_path.read_text()) if editorial_path else {}
    if editorial.get("selection_id") != data["selection_id"]:
        raise ValueError("请用本次筛选结果重新撰写分析。")
    fonts = choose_fonts(font_dir)
    def embed(book):
        relative = book.get("cover")
        path = (snapshot.parent / relative).resolve() if relative else None
        cover_folder = (snapshot.parent / "covers").resolve()
        if path and path.parent == cover_folder and path.is_file() and path.suffix == ".jpg":
            return data_uri(path.read_bytes(), "image/jpeg")
    for book in books:
        book["image"] = embed(book)
    picks, checked = build_next(data, editorial, snapshot, embed)
    terms = json.loads(subprocess.check_output(["node", str(ROOT / "scripts" / "terms.cjs"), str(snapshot)], text=True))
    end_month = data.get("calendar_end", data["end"])
    months = list(month_starts(date.fromisoformat(data["start"]), date.fromisoformat(end_month)))
    chunks = [months[i:i + 12] for i in range(0, len(months), 12)]
    chunks_shelf = [books[i:i + 48] for i in range(32, len(books), 48)]
    quoted, paired = [], []
    for book in books:
        (quoted if quote_text(book,False)[0] else paired).append(book)
    groups = []
    offset = 0
    for n in all_sheets_numbers(len(quoted)):
        groups.append((quoted[offset:offset+n],False))
        offset += n
    if paired:
        rows = math.ceil(len(paired)/2)
        pages = math.ceil(rows/3)
        offset = 0
        for i in range(pages):
            n = 2*(rows//pages+(i < rows%pages))
            groups.append((paired[offset:offset+n],True))
            offset += n
    last = len(chunks_shelf) + len(groups) + 5 + 3 * len(chunks)
    sheets = [cover_page(archive, last, books, books[:32])]
    for i, portion in enumerate(chunks_shelf):
        sheets.append(continued_shelf(archive, len(sheets), last, portion, 32 + i * 48))
    offset = 0
    for portion,is_pair in groups:
        sheets.append(list_page(archive, len(sheets), last, portion, offset, is_pair))
        offset += len(portion)
    sheets.append(cloud(data, len(sheets), last, terms, fonts[1][0], editorial))
    sheets.append(dialogue(data, len(sheets), last, editorial))
    for group in chunks:
        sheets.append(monthly_exhibit(data, len(sheets), last, group, editorial))
    for group in chunks:
        sheets.append(fingerprint(data, len(sheets), last, group))
    sheets.append(clock(data, len(sheets), last))
    sheets.append(treemap(data, len(sheets), last))
    for group in chunks:
        sheets.append(garden(data, len(sheets), last, group))
    closing = analysis_page(dict(data,source="微信读书　·　"+checked),len(sheets),last,"来年书单","WHAT TO READ NEXT",picks,css="next-page")
    sheets.append(closing.replace('<div class="analysis-body">','<div class="next-list">'))
    assert len(sheets) == last + 1
    if not data.get("calendar_end"):
        sheets = [s.replace('class="finish-date">本年未读完','class="finish-date">本期未读完').replace("<h2>年度书架</h2>","<h2>阅读书架</h2>") for s in sheets]
    markup = apply_page_editions("\n".join(f'<div class="sheet-frame">{sheet}</div>' for sheet in sheets))
    markup = bind_boards(markup, period_year(data))
    viewer = archive_markup(period_year(data))
    visible = VisibleText()
    visible.feed(viewer + markup)
    text = "".join(visible.parts) + "0123456789–— /目录封面封底书架与统计阅读记录[]*+《》"
    embedded = []
    for (path, index), family, weight in zip(fonts, ("HanSerif", "HanSerif", "HanSans"), (400, 700, 400)):
        url, fmt = font_subset(path, text, index)
        embedded.append(f"@font-face{{font-family:{family};src:url('{url}') format('{fmt}');font-weight:{weight};font-display:block;}}")
    embedded.append(folio_font(fonts[1][0].parent))
    assets = ROOT / "assets"
    css = print_css(assets)
    script = (assets / "posters.js").read_text()
    viewer_script = (assets / "archive.js").read_text()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise ValueError("请为新年报选择新的输出文件名，以保留原件。")
    output.write_text(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{period_year(data)} 阅读年鉴</title><style>{"".join(embedded)}\n{css}</style></head>
<body>{viewer}<main class="reading-log">{markup}</main><script>{script}</script><script>{viewer_script}</script></body></html>
""", encoding="utf-8")
    print(f"{len(sheets)+2} 页（含封面封底） · {len(books)} 本 · {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--editorial", type=Path,required=True)
    parser.add_argument("--font-dir", type=Path)
    args = parser.parse_args()
    try:
        render(args.snapshot, args.output, args.editorial, args.font_dir)
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

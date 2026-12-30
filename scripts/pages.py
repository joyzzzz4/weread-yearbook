"""Render period-based analysis pages with explicit evidence and missing-data states."""
from datetime import date
import calendar
import math
import re

from PIL import ImageFont

from charts import FLOWER_STYLES, duration_text, flower, heat_level, polar, sector, squarify
from render import analysis_page, cover, esc, hours, title
from collect import days, month_end


from editorial import personality, observation


def cloud(data, page, last, corpus, bold, editorial):
    words = corpus["words"]
    if not words:
        return analysis_page(data, page, last, "词云图", "WORDS IN THE MARGINS", '<p class="empty-analysis">本期暂无可生成词云的重复词。</p>',css="words-page")
    comment, tints = observation(data,editorial,words)
    placed, coords = [], []
    width, height = 940, 595
    top, bottom = words[0]["weight"], words[-1]["weight"]
    colors = ["#A04875", "#2B2220", "#7F4863", "#63534F", "#925471"]
    for index, word in enumerate(words):
        value = (word["weight"] - bottom) / max(1, top - bottom)
        size = round(32 + 87 * value ** .65)
        metric = ImageFont.truetype(str(bold), size)
        w = metric.getlength(word["word"])
        h = size * 1.03
        for step in range(4500):
            angle = step * 2.39996 + index
            r = 7.3 * math.sqrt(step)
            x = width / 2 + math.cos(angle) * r * 1.45 - w / 2
            y = height / 2 + math.sin(angle) * r - h / 2
            if x < 8 or y < 8 or x + w > width - 8 or y + h > height - 8:
                continue
            if any(x < right + 13 and x + w + 13 > left and y < b + 9 and y + h + 9 > t for left,t,right,b in placed):
                continue
            placed.append((x, y, x + w, y + h))
            accent = f' style="fill:{tints[word["word"]]}"' if word["word"] in tints else ""
            coords.append(f'<text x="{x+w/2:.2f}" y="{y+h/2:.2f}" text-anchor="middle" dominant-baseline="central" font-family="HanSerif" font-weight="700" font-size="{size}" fill="{colors[index % len(colors)]}"{accent}><title>{esc(word["word"])} · 原频 {word["raw"]} · 加权 {word["weight"]}</title>{esc(word["word"])}</text>')
            break
    leading = "".join(f'<li><i>{i:02}</i><strong style="color:{tints.get(row["word"],"var(--green)")}">{esc(row["word"])}</strong><span>{row["raw"]} 次</span><b class="lime">{row["weight"]}</b></li>' for i,row in enumerate(words[:10],1))
    label = "前十词" if len(words)>=10 else "高频词"
    body = f"""
    <svg class="cloud-chart chart-svg" viewBox="0 0 {width} {height}" role="img" aria-label="加权词云">{"".join(coords)}</svg>
    <div class="cloud-key"><div class="rank-label"><h3>{label}</h3><span>原频 · 加权</span></div><ol>{leading}</ol></div>
    <p class="reading-observation">{comment}</p>
    <div class="method rule-top"><p><strong>语料范围</strong>　{data["start"]} 至 {data["end"]}，来自本期读过且留有原文摘录的 {corpus["book_count"]} 本书。{corpus["highlight_count"]} 条个人划线及 {corpus["review_count"]} 条点评所附原文，合并重复后 {corpus["passage_count"]} 段。</p>
    </div>"""
    return analysis_page(data, page, last, "词云图", "WORDS IN THE MARGINS", body, "个人划线与点评所附原文中，反复出现的词", "words-page")


def dialogue(data, page, last, editorial):
    lookup = {book["id"]: book for book in data["books"]}
    topics = editorial.get("dialogue", [])
    if len(topics) > 4:
        raise ValueError("书间对话最多容纳 4 个专题。")
    cards = []
    for index, topic in enumerate(topics, 1):
        theme = topic["theme"].strip()
        if not theme or "?" in theme or "？" in theme or len(theme) > 19:
            raise ValueError("书间对话的标题请写简短的专题名。")
        evidence = topic["evidence"]
        if len(evidence) != 2 or evidence[0]["book_id"] == evidence[1]["book_id"]:
            raise ValueError("每个专题须使用两部不同作品的证据。")
        parts = []
        for item in evidence:
            book = lookup.get(item["book_id"])
            kind = item["kind"]
            if book is None or kind not in {"highlight", "review", "abstract"}:
                raise ValueError("书间对话引用了不存在的公开报告证据。")
            records = book["highlights"] if kind == "highlight" else book["reviews"]
            i = item["index"]
            if type(i) is not int or i < 0 or i >= len(records):
                raise ValueError("书间对话证据序号超出原记录。")
            record = records[i]
            original = record.get("abstract" if kind == "abstract" else "text") or ""
            excerpt = item.get("excerpt", original).strip()
            if not excerpt or excerpt not in original or not data["start"] <= record["date"] <= data["end"]:
                raise ValueError("书间对话引文需逐字匹配区间内的原记录。")
            if sum(1 if ord(c) > 255 else .53 for c in excerpt) > 100:
                raise ValueError("每条证据请用不超过约 100 个汉字宽度的原文节选。")
            label = {"highlight": "划线", "review": "我的点评", "abstract": "划线（点评所附原文）"}[kind]
            parts.append(f'<figure class="dialogue-evidence"><figcaption><span class="evidence-book">{esc(title(book))}</span><span class="evidence-kind">{label}</span></figcaption><blockquote><p>{esc(excerpt)}</p></blockquote></figure>')
        cards.append(f'<article class="dialogue-card" aria-labelledby="dialogue-topic-{index}"><h3 id="dialogue-topic-{index}">{esc(theme)}</h3><p class="dialogue-finding">{esc(topic["finding"])}</p><div class="dialogue-pair">{"".join(parts)}</div></article>')
    body = f'<div class="dialogue-grid">{"".join(cards)}</div>' if cards else '<p class="empty-analysis">本期暂无足够的跨书原文证据。</p>'
    noted = sum(bool(b["highlights"] or b["reviews"]) for b in data["books"])
    period = data["start"][:4]+" 年" if data.get("calendar_end") else data["start"]+" 至 "+data["end"]
    return analysis_page(data, page, last, "书间对话", "READING IN DIALOGUE", body, f"从 {period}的划线和个人点评出发", "dialogue-page", f"纳入分析 {len(lookup)} 本 · 有划线或点评 {noted} 本")


def month_label(month, data):
    return f"{month.month:02}<span>月</span>" if data["start"][:4] == data["end"][:4] else f"{month.year} · {month.month:02}<span>月</span>"


def monthly_exhibit(data, page, last, months, editorial):
    cells = []
    for month in months:
        key = str(month)[:7]
        eligible = [book for book in data["books"] if key in book["months_read"]]
        selected = sorted(eligible, key=lambda book: (-book["month_seconds"].get(key, 0), book["id"]))[:3]
        if selected:
            figures = "".join(f'<figure title="{esc(title(book))}">{cover(book, "mini-cover")}' + ('<small class="mini-import">导入</small>' if book["imported"] else "") + "</figure>" for book in selected)
        else:
            amount = data["month_totals"].get(key)
            if month > date.fromisoformat(data["end"]):
                label = "未来月份"
            elif amount is None:
                label = "月度阅读数据待核验"
            elif amount:
                label = f"有阅读记录 · 书目待归属<br>{duration_text(amount)}"
            else:
                label = "暂无阅读记录"
            figures = f'<span class="month-empty">{label}</span>'
        cells.append(f'<section class="exhibit"><h3>{month_label(month, data)}</h3><div class="mini-shelf">{figures}</div></section>')
    section = personality(data,editorial.get("personality"))
    body = section + f'<div class="mini-exhibits">{"".join(cells)}</div><p class="method shelf-method">每月按可核验的当月阅读时长展示最多 3 本，已读完、未读完和个人导入书籍均可入选。</p>'
    return analysis_page(data, page, last, "阅读性格", "A READER THROUGH THE MONTHS", body, css="personality-page full-monthly-page")


HEAT = ("zero", "under30", "under60", "under120", "over120", "future", "missing-day")
LEVELS = ("0 分钟", "大于 0、不足 30 分钟", "30 分钟至不足 1 小时", "1 小时至不足 2 小时", "2 小时及以上", "未来日期", "缺少数据")


def fingerprint(data, page, last, months):
    cutoff = date.fromisoformat(data["end"])
    start = date.fromisoformat(data["start"])
    today = date.fromisoformat(data["today"])
    cards = []
    for month in months:
        cell = []
        weeks = calendar.Calendar().monthdayscalendar(month.year, month.month)
        values = [v for week in weeks for v in week]
        for day in values + [0] * (42 - len(values)):
            if not day:
                cell.append('<span class="day-space" aria-hidden="true"></span>')
                continue
            d = month.replace(day=day)
            if d > today and d >= start:
                label, mode = "未来日期", "future"
            elif d < start or d > cutoff:
                cell.append('<span class="day-space" aria-hidden="true"></span>')
                continue
            elif (seconds := data["days"].get(str(d))) is None:
                label, mode = "缺少数据", "missing-day"
            else:
                label, mode = duration_text(seconds), HEAT[heat_level(seconds)]
            cell.append(f'<span class="day-tile {mode}" title="{d} · {label}">{day}</span>')
        week = "".join(f"<span>{v}</span>" for v in "一二三四五六日")
        cards.append(f'<section class="heat-month"><h3>{month_label(month,data)}</h3><div class="heat-week">{week}</div><div class="heat-days">{"".join(cell)}</div></section>')
    legend = "".join(f'<li><span class="heat-key {css}"></span>{name}</li>' for css,name in zip(HEAT,LEVELS) if css!="missing-day" or None in data["days"].values())
    active = sum(1 for v in data["days"].values() if v)
    caveat = "仅汇总所选书目可核验的日明细，缺失日期不补零。" if data.get("partial_days") else "空心格为未来日期。"
    body = f'<div class="heat-grid">{"".join(cards)}</div><ul class="heat-legend rule-top">{legend}</ul><p class="method">北京时间 · 截至 {cutoff} · 有 {active} 天记录到阅读时长。{caveat}</p>'
    return analysis_page(data, page, last, "阅读指纹", "DAILY READING PRINT", body, css="heat-page")


def clock(data, page, last):
    hourly = data["hourly_seconds"]
    if hourly:
        values = [time / 60 for time in hourly]
        names = [f"{i:02}" for i in range(24)]
        name, english = "阅读生物钟", "READING CLOCK"
        note = "北京时间。共 24 个小时段，径向长度表示该时段累计阅读分钟。"
        unit = "累计分钟"
    else:
        weights, counts = [0] * 7, [0] * 7
        for raw, value in data["days"].items():
            if value is None:
                continue
            weekday = date.fromisoformat(raw).weekday()
            weights[weekday] += value
            counts[weekday] += 1
        values = [v/(n*60) if n else None for v,n in zip(weights,counts)]
        names = [f"周{x}" for x in "一二三四五六日"]
        name, english = "一周阅读节律", "READING BY WEEKDAY"
        note = f'北京时间 · {data["start"]} 至 {data["end"]}。按星期加总阅读时长，再除以统计期内该星期几有记录的自然日数，含 0 分钟日期。扇形的径向长度表示日均时长。'
        unit = "日均分钟"
    if data.get("partial_days"):
        note="仅统计所选书目有明细的日期，缺失日期不补零，部分天数的时长可能不完整。"
    n = len(values)
    known = [value for value in values if value is not None]
    if not known or max(known) == 0:
        return analysis_page(data, page, last, name, english, f'<p class="empty-analysis">本期暂无可绘制的非零时长。</p><p class="method">{note}</p>')
    max_v = max(known)
    step = max(1, math.ceil(max_v / 4)) if hourly or max_v<=20 else 5*math.ceil(max_v/20)
    scale = 4 * step
    cx, cy, inner, outer = 460, 335, 76, 245
    rings, wedges, labels, ticks = [], [], [], []
    for i in range(5):
        radius = inner + (outer - inner) * i / 4
        rings.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#D6C5BD"/>')
        if i:
            x,y = polar(cx,cy,radius,math.pi / n)
            ticks.append(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" class="clock-tick" dominant-baseline="central">{i * step}</text>')
    for i,(label,value) in enumerate(zip(names, values)):
        angle = 2 * math.pi * i / n
        if value:
            path = sector(cx,cy,inner,inner+(outer-inner)*value/scale,angle,math.pi/n*.72)
            wedges.append(f'<path d="{path}" fill="{"#A04875" if value==max_v else "#D899B7"}"><title>{label} · {value:.1f} 分钟{"" if hourly else "／日"}</title></path>')
        if not hourly or i % 2 == 0:
            x,y = polar(cx,cy,276,angle)
            labels.append(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" dominant-baseline="central" fill="#2B2220" font-family="HanSerif" font-size="24">{label}</text>')
    numbers = ""
    if not hourly:
        cells = "".join(f'<li><span>{label}</span><strong class="{"lime" if value == max_v else ""}">{f"{value:.1f}" if value is not None else "—"}</strong></li>' for label,value in zip(names,values))
        numbers = f'<ol class="week-values">{cells}</ol>'
    body = f'<svg class="clock-chart chart-svg" viewBox="0 0 920 650" role="img" aria-label="{name}">{"".join(wedges+rings+labels+ticks)}<text x="{cx}" y="{cy-6}" class="clock-center">{"累计时长" if hourly else "日均时长"}</text><text x="{cx}" y="{cy+23}" class="clock-center clock-center-unit">分钟</text></svg>{numbers}<p class="method rule-top">{note}</p>'
    return analysis_page(data, page, last, name, english, body, "" if hourly else "阅读生物钟 · 基于日度记录", css="clock-page")


def treemap(data, page, last):
    books = data["books"]
    positive = [book for book in books if (book["seconds"] or 0) > 0]
    attributed = sum(book["seconds"] for book in positive)
    account = data["total_seconds"]
    trusted_total = account is not None and account >= attributed
    total = account if trusted_total else attributed
    remainder = (account - attributed) if trusted_total else 0
    if not total:
        missing = sum(book["seconds"] is None for book in books)
        body = f'<p class="empty-analysis">本期暂无可绘制的非零时长。{missing} 本书时长待归属。</p>'
        return analysis_page(data, page, last, "时间的去向", "WHERE MY TIME WENT", body)
    items = positive + ([{"id": "", "title": "未归属时长", "seconds": remainder, "imported": False}] if remainder else [])
    items.sort(key=lambda b: -b["seconds"])
    rank = {book["id"]: i for i, book in enumerate(positive[:3], 1)}
    tiles = []
    for i,(book,(x,y,w,h)) in enumerate(squarify(items,956,715)):
        assert abs(w*h/(956*715) - book["seconds"]/total) < 1e-9
        name = title(book)
        tooltip = f"{name} · {duration_text(book['seconds'])} · {book['seconds']/total:.2%}"
        mode = "unresolved" if not book["id"] else "podium" if book["id"] in rank else "tint-a" if i%2 == 0 else "tint-b"
        css = f"left:{100*x/956:.9f}%;top:{100*y/715:.9f}%;width:{100*w/956:.9f}%;height:{100*h/715:.9f}%"
        picture = f'<img src="{book["image"]}" alt="">' if book.get("image") and min(w,h) >= 21 else f'<span class="tree-text">{esc(name)}</span>' if min(w,h) >= 32 else ""
        if book["imported"] and min(w,h)>=64:
            picture += '<span class="tree-import">导入</span>'
        if book["id"] in rank:
            picture += f'<span class="rank-tag lime">{rank[book["id"]]:02}</span>'
        tiles.append(f'<div class="tree-tile {mode}" data-imported="{str(book["imported"]).lower()}" style="{css}" title="{esc(tooltip)}" role="img" aria-label="{esc(tooltip)}">{picture}</div>')
    top = "".join(f'<li><span class="leader-rank">{i:02}</span><h3>{esc(title(book))}</h3><strong>{book["seconds"]/total:.1%}</strong></li>' for i,book in enumerate(positive[:3],1))
    residual = f'<p><span class="tree-swatch"></span><strong>未归属时长</strong>　{duration_text(remainder)} · {remainder/total:.2%}</p>' if remainder else ""
    unavailable = sum(book["seconds"] is None for book in books)
    note = "占比按所选书目的已知时长计算。" if data.get("filtered") else ""
    if unavailable:
        names = "、".join(f"《{esc(title(b))}》" for b in books if b["seconds"] is None)
        note += f"书目已收录、单书时长待归属：{names}。" if len(names)<48 else f"有 {unavailable} 本的单书时长待归属。"
    if account is not None and account < attributed:
        note += "书目时长之和高于平台区间汇总，两种口径分别保留。"
    body = f'<div class="tree-map">{"".join(tiles)}</div><ol class="tree-leaders">{top}</ol><div class="tree-method method rule-top">{residual}<p>{note}</p></div>'
    scope = "所选书目" if data.get("filtered") else ("年度阅读" if data.get("calendar_end") else "区间阅读")
    return analysis_page(data, page, last, "时间的去向", "WHERE MY TIME WENT", body, f"{scope} {hours(total)} 小时 · {len(positive)} 本可归属时长", "tree-page")

def bud(style):
    _, outline, fill = FLOWER_STYLES[style]
    return f'<svg viewBox="0 0 72 94" aria-hidden="true"><path d="M37 91Q31 66 36 34M34 66Q24 55 14 59Q20 72 34 66M34 75Q44 63 56 65Q47 79 34 75" fill="none" stroke="#466B60" stroke-width="2" stroke-linecap="round"/><path d="M36 38C22 34 23 20 36 9C48 20 49 34 36 38Z" fill="{fill}" stroke="{outline}" stroke-width="1.4"/><path d="M36 37Q32 28 36 18" fill="none" stroke="{outline}" stroke-width="1.05" stroke-linecap="round"/></svg>'


def garden(data, page, last, months):
    books = data["books"]
    counts = {}
    for book in books:
        category = book["category"].split("-", 1)[0] if book["category"] else "导入·未分类"
        counts[category] = counts.get(category, 0) + 1
    names = sorted(counts,key=lambda k:(k=="导入·未分类", -counts[k],k))
    display_names = names if len(names)<=4 else names[:3]+["其他"]
    styles = dict(zip(display_names,("悬疑推理","外国文学","年代小说","女性小说")))
    by_month = {str(m)[:7]: [] for m in months}
    unresolved = 0
    for book in books:
        if book["finished"]:
            selected = book["finish"][:7] if book["finish"] else None
        else:
            selected = min(book["month_seconds"], key=lambda key: (-book["month_seconds"][key],key)) if book["month_seconds"] else next(iter(book["months_read"]), None)
        if selected in by_month:
            by_month[selected].append(book)
        elif not selected and months[0].isoformat()[:7] == data["start"][:7]:
            unresolved += 1
    cards = []
    legend = "".join(f'<li>{flower(style)}<span>{esc(category)}</span></li>' for category,style in styles.items())
    for month in months:
        rows = []
        all_items = by_month[str(month)[:7]]
        for book in all_items[:18]:
            category = book["category"].split("-", 1)[0] if book["category"] else "导入·未分类"
            style = styles.get(category) or styles.get("其他")
            glyph = flower(style) if book["finished"] else bud(style)
            name = esc(f"{title(book)} · {category} · {'已读完' if book['finished'] else '未读完'}")
            rows.append(f'<li class="bloom garden-pictogram" title="{name}" aria-label="{name}">{glyph}</li>')
        extra = f'<li class="garden-overflow">另 {len(all_items) - 18} 本</li>' if len(all_items) > 18 else ""
        count = f'<span class="month-count">{len(all_items)} 本</span>' if all_items else ""
        cards.append(f'<section class="plot-month"><h3>{month_label(month, data)}{count}</h3><ol class="plot">{"".join(rows)}{extra}</ol></section>')
    missing = f"另有 {unresolved} 本月份待归属。" if unresolved else ""
    body = f'<div class="garden-grid">{"".join(cards)}</div><ul class="garden-legend rule-top">{legend}</ul><p class="method">盛开表示已读完，按读完月排列。花苞表示未读完，放在阅读时长最多的月份，或有明确阅读记录的月份。花色对应书籍类别。{missing}</p>'
    assigned=[b for group in by_month.values() for b in group]
    closed=sum(b["finished"] for b in assigned)
    return analysis_page(data, page, last, "年度阅读花园", "A GARDEN OF BOOKS", body, f"读过 {len(assigned)} 本 · 盛开 {closed} 朵 · 花苞 {len(assigned)-closed} 个", "garden-page full-garden-page")

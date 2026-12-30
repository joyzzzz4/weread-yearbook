"""列出候选书目；只有明确选择后才生成分析快照。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import unicodedata

from collect import attach_material, days, fetch_cover, read_token


def key(text):
    normalized = unicodedata.normalize("NFKC", str(text)).casefold().strip(" 《》")
    normalized = re.sub(r"^【\d+】\s*", "", normalized) or normalized
    return re.sub(r"[\W_]+", "", re.split(r"[(【:]", normalized, 1)[0] or normalized)


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def display(data):
    rows = []
    for i, book in enumerate(data["books"], 1):
        title, author = book["title"], book["author"]
        if data.get("anonymize_imports") and book["imported"]:
            title, author = f"个人导入 {i:02}", ""
        state = "读完" if book["finished"] else "未读完"
        seconds = book["seconds"]
        duration = "时长待核" if seconds is None else f"{seconds // 60} 分 {seconds % 60} 秒"
        rows.append((title, f'{i:02}　《{title}》 {author}　{state} · {duration}'))
    return rows


def picker(path, data):
    markup = (Path(__file__).resolve().parents[1]/"assets"/"choose.html").read_text(encoding="utf-8")
    rows = []
    for i,(title, line) in enumerate(display(data),1):
        detail = line.split(f"《{title}》",1)[1].strip()
        rows.append(f'<li><label><input type="checkbox" value="{i}"><i>{i:02}</i><span><strong>{escape(title)}</strong><small>{escape(detail)}</small></span></label></li>')
    markup=markup.replace("<!--RANGE-->",escape(data["start"]+" – "+data["end"])).replace("<!--ROWS-->","".join(rows))
    with path.open("x",encoding="utf-8") as stream:
        stream.write(markup)


def choose(data, args):
    listing = display(data)
    if not listing:
        raise ValueError("这段时间没有可供选择的书目。")
    if not (args.all or args.exclude is not None or args.title):
        if args.records_only:
            raise ValueError("请提供不参与分析的编号或书名。")
        print(data["start"], "至", data["end"], f"· {len(listing)} 本")
        print("\n".join(line for _, line in listing))
        print("请选出不参与分析的书，可回复编号、书名或「全部保留」。如需在书架与阅读记录中保留这些书，请注明「仅不分析」。")
        return None
    if args.all and (args.exclude is not None or args.title or args.records_only):
        raise ValueError("「全部保留」和排除选项不能同时使用。")
    removed = set()
    if args.exclude is not None:
        pieces = re.split(r"[\s,，、;；]+", args.exclude.strip())
        for piece in pieces:
            match = re.fullmatch(r"(\d+)(?:[-~至–—](\d+))?", piece)
            if not match:
                raise ValueError("编号格式示例 2,4-6")
            lo, hi = int(match[1]), int(match[2] or match[1])
            if not (1 <= lo <= hi <= len(listing)):
                raise ValueError(f"无法匹配编号 {piece}，请核对。")
            removed.update(range(lo, hi+1))
    for name in args.title:
        exact = name.strip().removeprefix("《").removesuffix("》").strip()
        matches = [i for i, (title, _) in enumerate(listing, 1) if title.strip() == exact]
        if not matches and key(exact):
            matches = [i for i,(title,_) in enumerate(listing,1) if key(title)==key(exact)]
        if not exact or len(matches) != 1:
            raise ValueError(f"《{exact}》没有唯一匹配，请根据原清单确认编号。")
        removed.add(matches[0])
    if len(removed) == len(listing):
        raise ValueError("暂未留下可分析的书，请调整范围或取消生成。")
    return removed


def recalculate(data, books):
    """Never distribute a whole-account aggregate across books after removing any."""
    values = [b["seconds"] for b in books if b["seconds"] is not None]
    data["total_seconds"] = sum(values) if values else None
    data["hourly_seconds"] = None
    usual = list(days(date.fromisoformat(data["start"]), date.fromisoformat(data["end"])))
    date_keys = [str(d) for d in usual]
    months = sorted({d[:7] for d in date_keys})
    daily = dict.fromkeys(date_keys, 0)
    totals = dict.fromkeys(months, 0)
    missing, uncertain = set(), set()
    for b in books:
        by_day = b.get("daily_seconds") or {}
        by_month = b.get("month_seconds") or {}
        seen = set(b.get("months_read", [])) | set(by_month)
        observed = {}
        for day, amount in by_day.items():
            if day in daily and amount is not None:
                daily[day] += amount
                observed[day[:7]] = observed.get(day[:7], 0) + amount
        for m in months:
            amount = by_month.get(m, observed.get(m))
            if amount is not None:
                totals[m] += amount
                if observed.get(m, 0) != amount:
                    uncertain.add(m)
            elif m in seen and b["seconds"] != 0:
                missing.add(m)
                uncertain.add(m)
        if b["seconds"] is None or sum(by_month.values()) < b["seconds"]:
            unknown = set(months) if not seen else seen
            if b["seconds"] is None or sum(observed.values()) != b["seconds"]:
                missing.update(unknown)
                uncertain.update(unknown)
    data["month_totals"] = {m: None if m in missing and not v else v for m,v in totals.items()}
    data["days"] = {d: None if d[:7] in uncertain and not v else v for d,v in daily.items()}
    data["partial_days"] = bool(uncertain)
    data["partial_total"] = len(values) < len(books)


def save(target, data):
    with target.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)


def select(path, out, data, removed, records_only, prompt=False):
    if not out:
        raise ValueError("确认后请用 --out 指定新的独立工作目录。")
    all_books = data["books"]
    if len({b["id"] for b in all_books}) != len(all_books):
        raise ValueError("书目编号重复，请核对快照。")
    online = data.get("pending") is True
    anon = data.get("anonymize_imports", False)
    token = read_token(prompt) if online else None
    first, last = date.fromisoformat(data["start"]), date.fromisoformat(data["end"])
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    folder = out/"covers"
    folder.mkdir(mode=0o700)
    identifiers = set(data.get("blocked", []))
    selected, visible = [], []
    for i, book in enumerate(all_books, 1):
        identifiers.update((digest("i:"+book["id"]), digest("t:"+key(book["title"]))))
        if i in removed and not records_only:
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", book["id"]):
            raise ValueError("无效的书目编号。")
        if i in removed:
            book = {k: book.get(k) for k in ("id","title","author","category","imported","finished","finish","seconds","cover","cover_url")}
            book.update(highlights=[], reviews=[], record_only=True)
        else:
            selected.append(book)
        visible.append((i,book))
    def enrich(pair):
        i, b = pair
        if anon and b["imported"]:
            b.update(title=f"个人导入 {i:02}",author="",category="",cover=None,highlights=[],reviews=[])
        elif online:
            if b.get("record_only"):
                b["cover"] = fetch_cover(b.get("cover_url"), folder, b["id"])
            else:
                attach_material(token,b,first,last,folder,False,i)
        else:
            src = (path.parent / (b.get("cover") or "")).resolve()
            if src.parent == (path.parent/"covers").resolve() and src.is_file() and src.suffix == ".jpg":
                dest = folder / (b["id"]+".jpg")
                shutil.copyfile(src, dest)
                b["cover"] = "covers/"+dest.name
            else:
                b["cover"] = None
            for field in ("highlights","reviews"):
                b[field] = [r for r in b.get(field,[]) if data["start"] <= r["date"] <= data["end"]]
        b.pop("cover_url", None)
        b.pop("has_reviews", None)
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(enrich, visible))
    job = {k: data[k] for k in ("start","end","today","calendar_end","source","total_seconds","month_totals","days","hourly_seconds","partial_days","partial_total") if k in data}
    job.update(books=selected, selection_id=secrets.token_hex(16), blocked=sorted(identifiers),
               filtered=bool(removed or data.get("filtered")), records_only=bool(records_only))
    if records_only:
        save(out/"records.json",dict(selection_id=job["selection_id"],total_seconds=data["total_seconds"],
                                     books=[b for _,b in visible if b.get("record_only")]))
    if removed:
        recalculate(job, selected)
    save(out/"reading.json",job)
    print(f"记录 {len(visible)} 本 · 分析 {len(selected)} 本 · 不参与分析 {len(removed)} 本")
    print(out/"reading.json")


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog",type=Path)
    p.add_argument("--picker",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--all",action="store_true")
    p.add_argument("--exclude")
    p.add_argument("--title",action="append",default=[])
    p.add_argument("--records-only",action="store_true")
    p.add_argument("--prompt-key",action="store_true")
    args=p.parse_args()
    try:
        data=json.loads(args.catalog.read_text(encoding="utf-8"))
        removed=choose(data,args)
        if args.picker:
            if removed is not None:
                raise ValueError("请先单独生成选择页面，再按回复确认书目。")
            picker(args.picker,data)
        if removed is not None:
            select(args.catalog,args.out,data,removed,args.records_only,args.prompt_key)
    except (ValueError,RuntimeError,OSError) as exc:
        p.exit(1,str(exc)+"\n")


if __name__=="__main__":
    main()


"""仅采集指定日期内的候选书目与时长，等待书目选择。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import calendar
import getpass
import io
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from zoneinfo import ZoneInfo

from PIL import Image, ImageOps

TZ = ZoneInfo("Asia/Shanghai")
ENDPOINT = "https://i.weread.qq.com/api/agent/gateway"
SERVICE = "codex.weread.api-key"
VERSION = "1.0.7"


def read_token(prompt=False):
    token = os.environ.get("WEREAD_API_KEY", "").strip()
    if not token and os.name == "posix" and Path("/usr/bin/security").is_file():
        result = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", SERVICE, "-w"],
            capture_output=True, text=True, check=False,
        )
        token = result.stdout.strip() if result.returncode == 0 else ""
    if not token and prompt:
        token = getpass.getpass("WeRead API key (hidden): ").strip()
    if not re.fullmatch(r"wrk-[A-Za-z0-9_-]+", token):
        raise RuntimeError("未找到有效的微信读书 API Key。请配置 WEREAD_API_KEY、macOS 钥匙串，或使用 --prompt-key。")
    return token


def allowed_picture(host):
    return host in {
        "cdn.weread.qq.com", "res.weread.qq.com",
        "wfqqreader-1252317822.image.myqcloud.com",
    } or bool(re.fullmatch(r"wrco-\d+\.sh\.gfp\.tencent-cloud\.com", host or ""))


class Redirects(HTTPRedirectHandler):
    def __init__(self, covers=False):
        self.covers = covers

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if self.covers and url.scheme == "https" and allowed_picture(url.hostname) and url.port in (None, 443):
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        return None


def client(covers=False):
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    return build_opener(Redirects(covers), HTTPSHandler(context=context))


def gateway(token, endpoint, **fields):
    request = Request(
        ENDPOINT, data=json.dumps({"api_name": endpoint, "skill_version": VERSION, **fields}).encode(),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    for attempt in range(3):
        try:
            with client().open(request, timeout=22) as response:
                payload = json.load(response)
            code = payload.get("errcode", 0)
            if code not in (0, "0", None):
                safe_code = str(code) if str(code).lstrip("-").isdigit() else "unknown"
                raise RuntimeError(f"{endpoint}: API {safe_code}")
            nested = payload.get("data")
            return nested if isinstance(nested, dict) else payload
        except HTTPError as exc:
            if attempt == 2 or exc.code not in {429, 500, 502, 503, 504}:
                raise RuntimeError(f"{endpoint}: HTTP {exc.code}") from None
        except (URLError, TimeoutError, ValueError):
            if attempt == 2:
                raise RuntimeError(f"{endpoint}: 网络或响应错误") from None
        time.sleep(attempt + 1)


def stamp(value):
    return int(datetime(value.year, value.month, value.day, 12, tzinfo=TZ).timestamp())


def api_date(value):
    if not value:
        return None
    return datetime.fromtimestamp(int(value), TZ).date()


def days(first, last):
    return (first + timedelta(days=i) for i in range((last - first).days + 1))


def month_starts(first, last):
    return (
        date(i // 12, i % 12 + 1, 1)
        for i in range(first.year * 12 + first.month - 1, last.year * 12 + last.month)
    )


def month_end(first):
    return date(first.year, first.month, calendar.monthrange(first.year, first.month)[1])


def ranks(report):
    return {
        str(row["book"]["bookId"]): int(row["readTime"])
        for row in report.get("readLongest", [])
        if row.get("book", {}).get("bookId") and row.get("readTime") is not None
    }


def memberships(report, finished=False):
    field = "finishReadingBookIds" if finished else "hadReadingBookIds"
    return {str(i) for i in (report.get("shareInfo") or {}).get(field, [])}


def daily_report(report, monthly=False):
    raw = report.get("dailyReadTimes")
    if monthly and not isinstance(raw, dict):
        raw = report.get("readTimes")
    if not isinstance(raw, dict):
        return {}
    return {api_date(key): int(value) for key, value in raw.items() if api_date(key) and value is not None}


def reviewed_notes(token, book_id, first, last):
    records, visited = [], set()
    cursor = 0
    while cursor not in visited:
        visited.add(cursor)
        page = gateway(token, "/review/list/mine", bookid=book_id, synckey=cursor, count=40)
        for wrapper in page.get("reviews", []):
            review = wrapper.get("review") or {}
            day = api_date(review.get("createTime"))
            if day and first <= day <= last:
                records.append({"date": str(day), "text": str(review.get("content") or ""), "abstract": str(review.get("abstract") or "")})
        if not page.get("hasMore") or not page.get("synckey"):
            break
        cursor = page["synckey"]
    return records


def fetch_cover(address, folder, book_id):
    url = urlsplit(address or "")
    if not allowed_picture(url.hostname):
        return None
    path = quote(unquote(url.path), safe="/:@!$&'()*+,;=-._~")
    address = url._replace(scheme="https", netloc=url.hostname, path=path).geturl()
    try:
        req = Request(address, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/*"})
        with client(True).open(req, timeout=15) as response:
            original = Image.open(io.BytesIO(response.read(8_000_000)))
        cover = ImageOps.exif_transpose(original).convert("RGB")
        cover.thumbnail((460, 720), Image.Resampling.LANCZOS)
        filename = f"{book_id}.jpg"
        cover.save(folder / filename, quality=93, optimize=True)
        return f"covers/{filename}"
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def collect_stats(token, book_id, first, last, today, annual, monthly, whole_years, whole_months):
    info = gateway(token, "/book/info", bookId=book_id)
    record = gateway(token, "/book/readinfo", bookId=book_id)
    details = record.get("readDetail") or {}
    began = api_date(record.get("readingBookDate") or details.get("beginReadingDate"))
    last_read = api_date(details.get("lastReadingDate"))
    finish = api_date(record.get("finishedDate"))
    reported_finished = any(book_id in memberships(annual[y], True) for y in whole_years) or any(
        book_id in memberships(monthly[m], True) for m in whole_months
    )
    finished = bool(finish and first <= finish <= last) or reported_finished
    daily = {}
    if record.get("showDetail") in (1, "1"):
        for item in details.get("data") or []:
            day = api_date(item.get("readDate"))
            if day and first <= day <= last and int(item.get("readTime", 0)) > 0:
                daily[day] = daily.get(day, 0) + int(item["readTime"])
    year_rank = {y: ranks(annual[y]).get(book_id) for y in whole_years}
    month_rank = {m: ranks(monthly[m]).get(book_id) for m in whole_months}
    accounted = {}
    seen_months = set()
    for month, report in monthly.items():
        known = sum(value for d, value in daily.items() if (d.year, d.month) == (month.year, month.month))
        if known:
            accounted[month] = known
        elif month_rank.get(month) is not None:
            accounted[month] = month_rank[month]
        if month in whole_months and (book_id in memberships(report) or book_id in memberships(report, True)):
            seen_months.add(month)
    seen_months.update(accounted)
    time_parts = dict(accounted)
    # Annual ranked time is a fallback only for a covered year without any single-book day detail.
    for year, value in year_rank.items():
        if value is not None and not any(day.year == year for day in daily):
            already = sum(value for month, value in time_parts.items() if month.year == year)
            if value > already:
                time_parts[date(year, 1, 1)] = time_parts.get(date(year, 1, 1), 0) + value - already
    cumulative = record.get("readingTime", details.get("totalReadingTime"))
    bounded = began is not None and began >= first and (last == today or (last_read and last_read <= last))
    total = sum(time_parts.values()) if time_parts else None
    if total is None and bounded and cumulative is not None:
        total = int(cumulative)
        if total > 0 and (len(seen_months) == 1 or (last_read and last_read.year == began.year and last_read.month == began.month)):
            month = date(began.year, began.month, 1)
            if month in monthly:
                accounted[month] = total
                seen_months.add(month)
    if began and first <= began <= last:
        seen_months.add(date(began.year, began.month, 1))
    if finish and first <= finish <= last:
        seen_months.add(date(finish.year, finish.month, 1))
    read = bool(total is not None or seen_months or finished or any(book_id in memberships(annual[y]) for y in whole_years))
    if not read:
        return None
    return {
        "id": book_id, "title": str(info.get("title") or "书名资料未提供"),
        "author": str(info.get("author") or ""), "category": str(info.get("category") or ""),
        "cover_url": info.get("cover"), "imported": book_id.startswith("CB_"),
        "finished": finished, "finish": str(finish) if finish and first <= finish <= last else None,
        "seconds": total, "months_read": sorted(str(m)[:7] for m in seen_months),
        "month_seconds": {str(m)[:7]: seconds for m, seconds in accounted.items()},
        "daily_seconds": {str(d): v for d, v in daily.items()} if record.get("showDetail") in (1,"1") else None,
        "has_reviews": record.get("reviewCount") != 0,
    }


def attach_material(token, book, first, last, folder, anonymize, index):
    if anonymize and book["imported"]:
        book.update(title=f"个人导入 {index:02}", author="", category="", cover=None, highlights=[], reviews=[])
        book.pop("cover_url", None)
        book.pop("has_reviews", None)
        return
    book["cover"] = fetch_cover(book.pop("cover_url"), folder, book["id"])
    book["highlights"], book["reviews"] = [], []
    notes_limited = []
    try:
        for item in gateway(token, "/book/bookmarklist", bookId=book["id"]).get("updated", []):
            day = api_date(item.get("createTime"))
            if day and first <= day <= last and str(item.get("markText") or "").strip():
                book["highlights"].append({"date": str(day), "text": item["markText"]})
    except RuntimeError:
        notes_limited.append("划线")
    if book.pop("has_reviews"):
        try:
            book["reviews"] = reviewed_notes(token, book["id"], first, last)
        except RuntimeError:
            notes_limited.append("点评")
    if notes_limited:
        book["notes_limited"] = notes_limited


def collect(token, first, last, today, stage, anonymize):
    year_keys = range(first.year, last.year + 1)
    month_keys = list(month_starts(first, last))
    month_bounds = {m: min(month_end(m), today) for m in month_keys}
    whole_years = {y for y in year_keys if first <= date(y, 1, 1) and last >= min(date(y, 12, 31), today)}
    whole_months = {m for m in month_keys if first <= m and month_bounds[m] <= last}
    with ThreadPoolExecutor(max_workers=6) as pool:
        years = {y: pool.submit(gateway, token, "/readdata/detail", mode="annually", baseTime=stamp(date(y, 1, 15))) for y in year_keys}
        months = {m: pool.submit(gateway, token, "/readdata/detail", mode="monthly", baseTime=stamp(m.replace(day=15))) for m in month_keys}
        annual = {y: job.result() for y, job in years.items()}
        monthly = {m: job.result() for m, job in months.items()}
        book_ids = set()
        for report in list(annual.values()) + list(monthly.values()):
            book_ids.update(memberships(report) | memberships(report, True) | ranks(report).keys())
        if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", b) for b in book_ids):
            raise RuntimeError("微信读书返回了无法识别的书目编号。")
        tasks = [pool.submit(collect_stats, token, i, first, last, today, annual, monthly, whole_years, whole_months) for i in sorted(book_ids)]
        books = [book for task in tasks if (book := task.result()) is not None]
        books.sort(key=lambda b: (b["seconds"] is None, -(b["seconds"] or 0), b["id"]))
    normalized_days = {}
    month_totals = {}
    for month, report in monthly.items():
        bounds = month_bounds[month]
        got = {d: v for d, v in daily_report(report, monthly=True).items() if month <= d <= bounds}
        annual_days = {d: v for d, v in daily_report(annual[month.year]).items() if month <= d <= bounds}
        official = report.get("totalReadTime")
        if official is not None and sum(annual_days.values()) == int(official):
            got = annual_days
        if official is not None and sum(got.values()) == int(official):
            got = {d: got.get(d, 0) for d in days(month, bounds)}
        active = [d for d in days(max(first, month), min(last, bounds))]
        normalized_days.update({str(d): got.get(d) for d in active})
        if month in whole_months and official is not None:
            month_totals[str(month)[:7]] = int(official)
        else:
            month_totals[str(month)[:7]] = sum(got[d] for d in active) if all(d in got for d in active) else None
    totals = [
        annual[year].get("totalReadTime") for year in whole_years
    ] + [
        total for month, total in month_totals.items() if int(month[:4]) not in whole_years
    ]
    total = sum(map(int, totals)) if all(value is not None for value in totals) else None
    profile = None
    if len(whole_years) == 1 and first.year == last.year:
        values = annual[first.year].get("preferTime")
        if isinstance(values, list) and len(values) == 24 and all(type(n) in (int, float) and n >= 0 for n in values) and sum(values) > 0:
            profile = values[18:] + values[:18]  # Service orders hours 06–05.
    return {
        "start": str(first), "end": str(last), "today": str(today), "source": "微信读书",
        "total_seconds": total, "days": normalized_days, "month_totals": month_totals,
        "hourly_seconds": profile, "books": books, "pending": True, "anonymize_imports": anonymize,
    }


def interval(args):
    today = datetime.now(TZ).date()
    if args.year is not None and (args.start or args.end):
        raise RuntimeError("请使用 --year，或使用 --start 与 --end。")
    if args.year is not None:
        first, last = date(args.year, 1, 1), date(args.year, 12, 31)
    elif args.start and args.end:
        first, last = args.start, args.end
    else:
        raise RuntimeError("请指定 --year，或使用 --start 与 --end。")
    last = min(last, today)
    if first > last:
        raise RuntimeError("指定范围内没有已经发生的日期。")
    return first, last, today


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--anonymize-imports", action="store_true")
    parser.add_argument("--prompt-key", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        first, last, today = interval(args)
        token = read_token(args.prompt_key)
        args.stage.mkdir(mode=0o700, parents=True, exist_ok=True)
        output = args.stage / "catalog.json"
        if output.exists() or (args.stage / "reading.json").exists():
            raise RuntimeError("请选择新的任务工作目录，避免覆盖已采集的报告数据。")
        snapshot = collect(token, first, last, today, args.stage, args.anonymize_imports)
        if args.year is not None:
            snapshot["calendar_end"] = str(date(args.year, 12, 31))
        output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    except (RuntimeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"{first} 至 {last} · {len(snapshot['books'])} 本 · {sum(b['finished'] for b in snapshot['books'])} 本读完\n{output}")


if __name__ == "__main__":
    main()

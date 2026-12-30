"""为已选书目核验来年书单。历史记录只用于去重。"""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re

from collect import gateway, read_token, fetch_cover, memberships, TZ
from select_books import digest, key


def fingerprint(title):
    return digest("t:"+key(title))


def valid_id(ident):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",ident):
        raise ValueError("无法核对书籍编号。")
    return ident


def is_read(progress, record):
    fields = progress.get("book") or {}
    return (record.get("readingTime") != 0 or
            any(record.get(k) for k in ("readingBookDate","finishedDate","reviewCount","noteCount")) or
            any(fields.get(k) for k in ("recordReadingTime","isStartReading","progress")) or
            fields.get("recordReadingTime") != 0)


def verify(data, titles, folder, token):
    history = gateway(token, "/readdata/detail", mode="overall", baseTime=0)
    if not all(isinstance((history.get("shareInfo") or {}).get(k),list)
               for k in ("hadReadingBookIds","finishReadingBookIds")):
        raise ValueError("历史书单未完整返回，暂不能核验未读状态。")
    read = memberships(history) | memberships(history,True)
    blocked = set(data["blocked"])
    for ident in sorted(read):
        if digest("i:"+ident) in blocked:
            continue
        old = gateway(token, "/book/info", bookId=valid_id(ident))
        if not old.get("title"):
            raise ValueError("历史书目缺少题名，暂不能排除重复版本。")
        blocked.add(fingerprint(old["title"]))
    folder.mkdir(mode=0o700,exist_ok=True)
    seen = set()
    context = "核对阅读年报的来年书单，寻找同作者未读作品、同类近期热门新书和能延伸阅读问题的作品。"
    verified = []
    for query in titles:
        search = gateway(token,"/store/search",keyword=query,scope=10,context=context)
        rows = [r for group in search.get("results",[]) for r in group.get("books",[])]
        for row in rows:
            ref = row.get("bookInfo") or {}
            ident = str(ref.get("bookId") or "")
            if not ident or ref.get("soldout") or ident in seen or ident in read or digest("i:"+ident) in blocked:
                continue
            if not key(query) or key(ref.get("title","")) != key(query):
                continue
            seen.add(ident)
            book = gateway(token, "/book/info", bookId=valid_id(ident))
            if (str(book.get("bookId")) != ident or book.get("soldout") or
                not all(book.get(k) for k in ("title","author","publisher","publishTime","readerLink","cover")) or
                not book["readerLink"].startswith("https://weread.qq.com/") or
                not re.match(r"^\d{4}-\d\d-\d\d",book["publishTime"]) or
                fingerprint(book["title"]) in blocked or key(book["title"]) != key(query)):
                continue
            progress = gateway(token,"/book/getprogress",bookId=ident)
            record = gateway(token,"/book/readinfo",bookId=ident)
            if is_read(progress,record):
                continue
            cover = fetch_cover(book["cover"],folder,ident)
            if not cover:
                continue
            pick = {k:book.get(k) for k in ("title","author","publisher","publishTime","readerLink","isbn","intro","newRatingCount")}
            pick.update(id=ident,cover=cover,readingCount=row.get("readingCount"),unread=True)
            verified.append(pick)
            break
    return dict(selection_id=data["selection_id"],checked=str(datetime.now(TZ).date()),books=verified)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    p.add_argument("titles",nargs="+")
    p.add_argument("--prompt-key",action="store_true")
    args=p.parse_args()
    os.umask(0o077)
    try:
        data=json.loads(args.snapshot.read_text())
        if not data.get("selection_id") or data.get("pending"):
            raise ValueError("请先选择书目。")
        result=verify(data,args.titles,args.snapshot.parent/"covers",read_token(args.prompt_key))
        path=args.snapshot.with_name("candidates.json")
        if path.exists():
            previous=json.loads(path.read_text())
            if previous["selection_id"] == result["selection_id"] and previous["checked"] == result["checked"]:
                result["books"]=list({b["id"]:b for b in previous["books"]+result["books"]}.values())
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2))
        for b in result["books"]:
            print(b["id"],b["title"],b["author"],b["publisher"],b["publishTime"][:10],
                  "在读",b["readingCount"],"评分人数",b["newRatingCount"])
        print(path)
    except (ValueError,RuntimeError,OSError) as exc:
        p.exit(1,str(exc)+"\n")


if __name__=="__main__":
    main()


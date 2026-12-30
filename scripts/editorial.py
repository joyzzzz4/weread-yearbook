"""Validate scoped editorial content before typesetting."""
from datetime import date
from html import escape
import json
import re

from recommend import fingerprint
from select_books import digest, key

LETTERS = dict(I="内倾",E="外倾",N="直觉",S="感觉",F="情感",T="思考",J="判断",P="感知")
CAPTIONS = ("再读熟悉的作者","看看同类新书","沿着一个问题读下去")


def cited(item, data):
    ids = set(item.get("book_ids",[]))
    books = {b["id"]:b for b in data["books"]}
    if not ids or not ids <= books.keys():
        raise ValueError("分析或推荐引用了未入选的书目，请按已确认的范围重新撰写。")
    return [books[i] for i in ids]


def personality(data, profile):
    if not profile:
        return '<p class="method personality-note">这段时间的阅读材料还不足以推测四个维度。</p>'
    code = profile["mbti"]
    parts = profile["dimensions"]
    if not re.fullmatch(r"[IE][NS][TF][JP]",code) or len(parts)!=4:
        raise ValueError("请按四个维度分别撰写阅读性格。")
    items=[]
    for letter,part in zip(code,parts):
        cited(part,data)
        words=part["text"].strip()
        if not words or len(words)>128:
            raise ValueError("每个维度请用一段不超过 128 字的分析。")
        items.append(f'<li class="mbti-dimension"><h4>{letter} · {LETTERS[letter]}</h4><p>{escape(words)}</p></li>')
    return ('<section class="mbti" aria-label="MBTI 阅读性格推测"><div class="mbti-heading">'
            f'<h3>MBTI 阅读性格推测</h3><strong>{code}</strong><span class="mbti-aside">从书单与划线出发的趣味推测</span>'
            f'</div><ol class="mbti-dimensions">{"".join(items)}</ol></section>')


def observation(data, ed, words):
    comment = ed.get("cloud",{})
    cited(comment,data)
    text = comment["text"].strip()
    marked = list(dict.fromkeys(re.findall("「([^」]+)」",text)))
    if not text or len(text)>190 or not marked or not set(marked) <= {w["word"] for w in words}:
        raise ValueError("请给出不超过 190 字的词云解读，用「」标记真实关键词。")
    palette = dict(zip(marked,("#994832","#375e80","#815279","#82602c")))
    safe=escape(text)
    for word,color in palette.items():
        safe=safe.replace("「"+escape(word)+"」", f'<em style="color:{color}">{escape(word)}</em>')
    return safe,palette


def normalize_author(author):
    return re.sub(r'^\[[^]]{1,10}\]\s*','',author).strip()


def build_next(data, ed, snapshot, embed):
    path=snapshot.with_name("candidates.json")
    if not path.is_file():
        raise ValueError("请先用 recommend.py 核对来年书单。")
    pool=json.loads(path.read_text())
    if pool.get("selection_id") != data["selection_id"]:
        raise ValueError("候选书目对应旧的筛选范围，请重新核验。")
    checked=date.fromisoformat(pool["checked"])
    lookup={b["id"]:b for b in pool["books"]}
    groups=ed["next"]
    if len(groups)!=3:
        raise ValueError("来年书单需要三组。")
    seen=set(data["blocked"])
    blocks=[]
    for n,(caption,group) in enumerate(zip(CAPTIONS,groups),1):
        picks=group["picks"]
        if not 2<=len(picks)<=3:
            raise ValueError("每组推荐 2–3 本书。")
        entries=[]
        for pick in picks:
            books=cited(pick,data)
            b=lookup.get(pick["id"])
            if not b or b.get("unread") is not True:
                raise ValueError("候选书未核验为未读。")
            ids={digest("i:"+b["id"]),fingerprint(b["title"])}
            if seen & ids:
                raise ValueError("书单中存在重复、已读或排除的书。")
            seen.update(ids)
            if n==1 and not any(key(normalize_author(b["author"])) in key(normalize_author(x["author"])) or
                                (key(normalize_author(x["author"])) and key(normalize_author(x["author"])) in key(normalize_author(b["author"]))) for x in books):
                raise ValueError("熟悉的作者需要与入选书目的作者对应。")
            url=b["readerLink"]
            if not url.startswith("https://weread.qq.com/") or not b["publisher"]:
                raise ValueError("微信读书版本资料不完整。")
            pubdate=date.fromisoformat(b["publishTime"][:10])
            title=escape(re.split("[（【]",b["title"],1)[0] or b["title"])
            pub=escape(b["publisher"])+f" · {pubdate.year} 年"
            isbn=" · ISBN "+escape(b["isbn"]) if b.get("isbn") else ""
            link=f'href="{escape(url)}" target="_blank" rel="noopener noreferrer"'
            image=embed(b)
            if not image:
                raise ValueError("缺少已核验的推荐书封面。")
            if n==2:
                if any(type(b.get(k)) is not int or b[k]<0 for k in ("readingCount","newRatingCount")):
                    raise ValueError("同类新书需要核验在读人数和评分人数。")
                meta=f'<p class="popularity">{b["readingCount"]:,} 人在读　·　{b["newRatingCount"]:,} 人评分</p>'
            else:
                meta=f'<p class="edition">{pub}</p>'
            reason=pick["because"].strip()
            if not reason or len(reason)>(64 if len(picks)==3 else 83):
                raise ValueError("请为每本书写一句简短推荐理由。")
            entries.append(f'<li class="pick"><a class="jacket" {link} title="{pub}{isbn}" aria-label="在微信读书打开《{title}》">'
                           f'<img alt="{title}封面" decoding="sync" src="{image}"></a><div class="pick-copy">'
                           f'<h4><a {link} title="{pub}">{title}</a></h4><p class="byline">{escape(normalize_author(b["author"]))}</p>'
                           f'<p class="why">{escape(reason)}</p>{meta}</div></li>')
        detail=group.get("detail","").strip()
        if n==3 and not detail:
            raise ValueError("请在第三组点出想继续追问的问题。")
        sub=f'<p>{escape(detail)}</p>' if detail else ""
        cls="next-group three" if len(picks)==3 else "next-group"
        blocks.append(f'<section class="{cls}"><div class="next-heading"><span aria-hidden="true">[ 0{n}* ]</span>'
                      f'<h3>{caption}</h3>{sub}</div><ul>{"".join(entries)}</ul></section>')
    return "".join(blocks),str(checked)


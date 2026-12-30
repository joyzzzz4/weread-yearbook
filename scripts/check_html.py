"""Check page order, assets, and coverage in a generated offline reading report."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path


class Report(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages = []
        self.editions = []
        self.titles = []
        self.sources = []
        self.external = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        item = dict(attrs)
        classes = item.get("class", "").split()
        if tag == "section" and "sheet" in classes:
            self.pages.append(item.get("data-page"))
            self.editions.append(item.get("data-edition"))
            self.titles.append(item.get("aria-label"))
        if tag == "li" and "book-row" in classes:
            self.rows.append(item.get("data-status"))
        if tag == "img":
            self.sources.append(item.get("src", ""))
        if tag in ("script", "link", "iframe", "audio", "video") and (item.get("src") or item.get("href")):
            self.external.append(tag)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("html", type=Path)
    p.add_argument("--snapshot", type=Path)
    args = p.parse_args()
    source = args.html.read_text(encoding="utf-8")
    report = Report()
    report.feed(source)
    assert source.count('data-page="front"') == source.count('data-page="back"') == 1 and "LINEN_BOARD" not in source, "Missing cover boards"
    assert report.pages and report.pages == [f"{i:02}" for i in range(len(report.pages))], "Page numbering"
    assert report.editions == ["light"] * len(report.pages), "Ivory edition"
    assert source.count('class="plate scene-') == len(report.pages) and "PRINT_ATLAS" not in source, "Masthead assets"
    assert 'class="book-nav"' in source and 'class="archive-index"' in source, "Missing book controls"
    assert source.count("@font-face") in (3, 4) and source.rstrip().endswith("</html>"), "Fonts or incomplete HTML"
    assert not report.external and all(x.startswith("data:image/") for x in report.sources), "External resources"
    assert all(f"{i:02} / {len(report.pages)-1:02}" in source for i in range(len(report.pages))), "Footers"
    assert all(name not in source for name in ("INDEX_PHOTO","NEW_ATLAS","PRINT_ATLAS","词频前三","<strong>计算方法")), "旧模板或图片缺失"
    assert report.titles[-2:] == ["年度阅读花园","来年书单"], "末页顺序"
    assert source.count('class="next-group') == 3 and 6<=source.count('class="pick"')<=9, "书单分组"
    assert source.count('class="bookcloth"')==2 and source.count('class="botanical"')==1, "封面封底"
    assert source.count('class="mbti-dimension"') in (0,4), "阅读性格"
    assert all(source.count('class="plate scene-'+x+'"')==1 for x in ("pages","catalogue")), "页眉图案"
    if args.snapshot:
        data = json.loads(args.snapshot.read_text())
        assert data.get("selection_id") and not data.get("pending"), "书目尚未确认"
        if data.get("records_only"):
            extra=json.loads(args.snapshot.with_name("records.json").read_text())
            assert extra["selection_id"] == data["selection_id"] and all(not b["reviews"] and not b["highlights"] for b in extra["books"])
            data["books"].extend(extra["books"])
        assert len(report.rows) == len(data["books"]), "Book coverage"
        assert report.rows.count("finished") == sum(b["finished"] for b in data["books"]), "Finish count"
    print(f"{len(report.pages)+2} 页（含封面封底） · {len(report.rows)} 本 · {len(report.sources)} 处内嵌图片 · 编号和离线资源校验通过")


if __name__ == "__main__":
    main()

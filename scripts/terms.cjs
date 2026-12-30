const fs = require("node:fs");
const data = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
if (data.pending || !data.selection_id) throw new Error("请先确认书目范围");
const segmenter = new Intl.Segmenter("zh-CN", { granularity: "word" });
const stop = new Set(("一些 一切 一个 一个人 一下 一样 一起 一直 一定 一点 一边 一会儿 一种 一件 于是 什么 怎么 怎样 为什么 哪儿 那里 这里 那么 这么 这样 那样 那些 这些 那个 这个 他们 她们 我们 你们 你我 对方 自己 别人 可以 不会 不要 不用 不能 能够 无法 没有 并不 是否 不是 不想 知道 认为 觉得 以为 发现 明白 看见 看到 只能 只是 如果 因为 所以 然而 虽然 但是 还是 而且 其实 当然 大概 或者 然后 也许 而是 以及 甚至 即使 毕竟 因此 如同 仿佛 总是 开始 继续 终于 仍然 已经 现在 当时 过去 之后 以后 以前 最后 最近 当初 对于 事情 时候 东西 不过 结果 只有 所有 很多 更多 许多 可能 必须 应该 程度 情况 反而 另外 重新 同样 知道 发生 做到 说过 说道 意思 想要 什么样 到底 从来 根本 就是 各种 同时 关于 说明 告诉 哪里 一般 特别 我的 你的 他的 她的 我们的 还有 都是 就像 起来 下去 也是 成了 我要 我想 你要 我说 她说 他说 这种 那种 一般的 我们会 的话 尤其 只有 总之 这时").split(/\s+/u));
const passages = new Map();
for (const book of data.books) {
  for (const [records, field, name] of [
    [book.highlights, "text", "highlight"],
    [book.reviews, "abstract", "review"],
  ]) {
    for (const row of records) {
      if (row.date < data.start || row.date > data.end) continue;
      const original = (row[field] || "").normalize("NFKC").trim().replace(/\s+/gu, " ");
      if (!original) continue;
      const key = book.id + "\u0000" + original;
      const p = passages.get(key) || { book: book.id, original, highlight: false, review: false };
      p[name] = true;
      passages.set(key, p);
    }
  }
}
const tallies = new Map();
const books = new Set();
let highlights = 0, reviews = 0;
for (const p of passages.values()) {
  books.add(p.book);
  highlights += +p.highlight;
  reviews += +p.review;
  const weight = 1 + (p.highlight ? 2 : 0) + (p.review ? 3 : 0);
  for (const item of segmenter.segment(p.original)) {
    const word = item.segment.toLocaleLowerCase("en");
    if (!item.isWordLike || !/^(?:\p{Script=Han}{2,6}|[a-z]{4,18})$/u.test(word) || stop.has(word) || /^(?:the|this|that|they|them|with|have|from|your|were|will|what|when|then|there|about|said|because|would|could|been|some|where|into|their|just|only|which|more|than)$/u.test(word)) continue;
    const row = tallies.get(word) || { word, raw: 0, weight: 0 };
    row.raw += 1;
    row.weight += weight;
    tallies.set(word, row);
  }
}
const words = [...tallies.values()].filter(w => w.raw >= 2).sort((a,b) => b.weight-a.weight || b.raw-a.raw || a.word.localeCompare(b.word, "zh-CN")).slice(0,30);
console.log(JSON.stringify({book_count: books.size, passage_count: passages.size, highlight_count: highlights, review_count: reviews, words}));

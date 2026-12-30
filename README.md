# 微信读书年度阅读图鉴 · WeRead Yearbook

[中文](#中文) · [English](#english)

## 中文

在 Codex 里用你的微信读书记录制作一份可离线翻阅的 HTML 阅读年报。可以选一个自然年，也可以指定起止日期。

### 年报内容

- 书架与阅读统计、逐本阅读记录和划线摘录
- 划线词云与高频词解读、书间对话、MBTI 阅读性格趣味推测
- 阅读指纹、一周阅读节律、时长分布与年度阅读花园
- 结合阅读记录、经微信读书核验的来年书单

### 安装

1. 在 GitHub 仓库页面选择 **Code → Download ZIP**，解压后进入包含 `SKILL.md` 的目录。
2. 在 macOS 上，把 `SKILL.md`、`agents/`、`assets/`、`references/` 和 `scripts/` 一起复制到 `~/.codex/skills/weread-yearbook/`。已有旧版时，可以先备份旧目录再更新。
3. 准备 Python 3.10 或更新版本、支持 `Intl.Segmenter` 的 Node.js，以及思源宋体常规和粗体、思源黑体常规。Python 依赖可用 `python3 -m pip install Pillow fonttools` 安装。macOS 默认从 `~/Library/Fonts` 查找字体，手动运行时也可用 `--font-dir`。所需字体文件名见 [版式与统计口径](references/layout.md)。
4. 将自己的微信读书 API Key 配置为运行环境里的 `WEREAD_API_KEY`，或保存在 macOS 钥匙串的 `codex.weread.api-key` 项目中。在本地终端运行采集脚本时也可用 `--prompt-key` 隐藏输入。

### 使用

可以把下面这句发给 Codex。

> 请用 $weread-yearbook 生成我的 2026 年微信读书年报，先列出书单让我挑选哪些书不参与分析。

确认前会先展示书目清单。你可以打开本地页面勾选，或直接回复书名、编号或「全部保留」。勾选后，把页面生成的选择发回对话。默认将勾选的书从整份年报移出。回复「仅不分析」可在书架、基础统计和阅读记录中保留这些书，后续分析按其余书目重算。

生成后，用浏览器打开 HTML 即可离线翻页或打印。点击来年书单中的微信读书链接需要联网。完整工作流程见 [SKILL.md](SKILL.md)。

### 数据与隐私

首次采集阅读记录和核验推荐书目需要访问微信读书。生成的 HTML 可能包含书名、划线或点评节选，分享前请先检查内容。发布此仓库时仅提交源码和通用素材，把个人阅读数据、生成的年报和 API Key 留在自己的环境中。

## English

Turn your WeRead reading history into an offline HTML yearbook with Codex. Use a calendar year or choose a custom date range.

### What’s inside

- A bookshelf, reading totals, individual book records, and selected highlights
- A highlight word cloud, commentary on recurring words, connections between books, and a playful MBTI reading profile
- A reading calendar, weekly reading rhythm, time breakdown, and reading garden
- A next-year reading list based on your history, with titles verified through WeRead

### Installation

1. Choose **Code → Download ZIP** on GitHub, unzip the archive, and open the folder containing `SKILL.md`.
2. On macOS, copy `SKILL.md` plus the `agents/`, `assets/`, `references/`, and `scripts/` folders into `~/.codex/skills/weread-yearbook/`. Back up an existing installation before replacing it if you want to keep a copy.
3. Use Python 3.10 or later, Node.js with `Intl.Segmenter`, Source Han Serif SC Regular and Bold, and Source Han Sans SC Regular or Normal. Install the Python dependencies with `python3 -m pip install Pillow fonttools`. On macOS, the renderer checks `~/Library/Fonts`. For manual runs, use `--font-dir` to specify a font folder. See the [layout reference](references/layout.md) for expected filenames.
4. Set your WeRead API key as `WEREAD_API_KEY` in your runtime environment, or store it in the macOS Keychain under the service name `codex.weread.api-key`. When running collection from a local terminal, use `--prompt-key` to enter the key without echoing it.

### Usage

Try this prompt in Codex.

> Use $weread-yearbook to create my 2026 WeRead yearbook. Show me the book list first so I can choose which books to exclude from the analysis.

You can use the local picker or reply with book titles, numbers, or “keep all.” If you use the picker, copy the selection back into the conversation. Selected books are removed from the yearbook by default. Say “keep these books in the reading records only” to retain them in the bookshelf, basic totals, and reading records while recalculating the analysis from the remaining books.

Open the generated HTML in a browser to read or print it offline. Links to WeRead listings in the recommendation section require internet access. See [SKILL.md](SKILL.md) for the full workflow.

### Data and privacy

Fetching reading records and verifying recommendations requires access to WeRead. The HTML can contain book titles, highlights, and excerpts from your notes, so review it before sharing. When publishing the repository, commit only the source files and reusable assets. Keep your API key, personal reading data, and generated reports in your own environment.

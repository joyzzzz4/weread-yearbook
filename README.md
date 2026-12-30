# 微信读书年度阅读图鉴 · WeRead Yearbook

[中文](#中文) · [English](#english)

## 中文

在 Codex 里用你的微信读书记录制作一份可离线翻阅的 HTML 阅读年报。可以选择阅读数据范围为一个自然年，也可以指定起止日期。

### 年报内容

- 书架与阅读统计、逐本阅读记录和划线摘录
- 划线词云与高频词解读、书间对话、MBTI 阅读性格趣味推测
- 阅读指纹、一周阅读节律、时长分布与年度阅读花园
- 结合阅读记录、经微信读书核验的来年书单

### 直接复制提示词

如果你习惯直接和 AI 对话，可以复制整份提示词，让支持文件生成的助手先列出书目，再制作 HTML 年报。也可以把这份纯文本文件单独发给朋友。它包含数据获取、书目筛选和从封面到封底的逐页排版说明。[完整中文提示词](YEARBOOK-PROMPT.txt)

### 安装

1. **先安装微信读书官方 Skill。** 已安装可跳过。打开终端，粘贴下面这行命令并回车。[微信读书官方安装说明](https://github.com/Tencent/WeChatReading#安装)

   ```sh
   npx skills add Tencent/WeChatReading -g
   ```

2. 在本仓库点击 **Code → Download ZIP**，解压下载的文件。
3. 在 Codex 中打开解压后的文件夹，发送下面这句话。

   > 请安装当前文件夹里的 weread-yearbook Skill，并检查生成微信读书年报需要的配置。

如果 Codex 提示需要授权写入本机 Skill 目录，按提示确认即可。

### 使用

可以把下面这句发给 Codex。

> 请用 $weread-yearbook 生成我的 2026 年微信读书年报，先列出书单让我挑选哪些书不参与分析。

确认前会先展示书目清单。你可以打开本地页面勾选，或直接回复书名、编号或「全部保留」。勾选后，把页面生成的选择发回对话。默认将勾选的书从整份年报移出。回复「仅不分析」可在书架、基础统计和阅读记录中保留这些书，后续分析按其余书目重算。

生成后，用浏览器打开 HTML 即可离线翻页或打印。点击来年书单中的微信读书链接需要联网。完整工作流程见 [SKILL.md](SKILL.md)。

### 首次运行遇到提示

- **需要微信读书授权**。可以让 Codex 指引你在本机的隐藏输入提示中填写 API Key，或通过 `WEREAD_API_KEY` 或 macOS 钥匙串服务 `codex.weread.api-key` 配置。请勿把密钥贴进对话或仓库。[获取微信读书 API Key](https://weread.qq.com/r/weread-skills)
- **缺少运行环境或字体**。让 Codex 根据提示检查 Python 3.10+、Pillow、fonttools、支持 `Intl.Segmenter` 的 Node.js 和思源字体。字体文件名与查找位置见 [版式与统计口径](references/layout.md)。

### 数据与隐私

首次采集阅读记录和核验推荐书目需要访问微信读书。生成的 HTML 可能包含书名、划线或点评节选，分享前请先检查内容。发布此仓库时仅提交源码和通用素材，把个人阅读数据、生成的年报和 API Key 留在自己的环境中。

### 灵感来源

感谢以下小红书作者分享他们的阅读年报。这个项目的页面设计参考了以下笔记。

| 参考笔记  | 参考内容  |
| --- | --- |
| [微信读书 × Codex｜我的年度阅读可视化（一）](https://xhslink.com/o/A4aHpHhPdpW) | 阅读指纹、阅读生物钟、时间的去向、年度阅读花园 |
| [2026年度阅读报告📕](https://xhslink.com/o/AVAUATXgV09) | 整体视觉风格、封面与书目内页排版 |
| [微信读书2026年度报告（Skill 版）](https://xhslink.com/o/2mlkEzl6gVc) | 词云图、阅读性格 |

## English

Turn your WeRead reading history into an offline HTML yearbook with Codex. Use a calendar year or choose a custom date range.

### What’s inside

- A bookshelf, reading totals, individual book records, and selected highlights
- A highlight word cloud, commentary on recurring words, connections between books, and a playful MBTI reading profile
- A reading calendar, weekly reading rhythm, time breakdown, and reading garden
- A next-year reading list based on your history, with titles verified through WeRead

### Installation

1. **Install the official WeRead skill first.** If it’s already installed, skip this step. Open Terminal and run the command below. [Official installation instructions](https://github.com/Tencent/WeChatReading#安装)

   ```sh
   npx skills add Tencent/WeChatReading -g
   ```

2. In this repository, choose **Code → Download ZIP** and unzip the download.
3. Open the extracted folder in Codex and send this prompt.

   > Install the weread-yearbook skill from this folder and check what I need to generate a WeRead yearbook.

If Codex asks for permission to write to your local skills folder, follow the approval prompt.

### Usage

Try this prompt in Codex.

> Use $weread-yearbook to create my 2026 WeRead yearbook. Show me the book list first so I can choose which books to exclude from the analysis.

You can use the local picker or reply with book titles, numbers, or “keep all.” If you use the picker, copy the selection back into the conversation. Selected books are removed from the yearbook by default. Say “keep these books in the reading records only” to retain them in the bookshelf, basic totals, and reading records while recalculating the analysis from the remaining books.

Open the generated HTML in a browser to read or print it offline. Links to WeRead listings in the recommendation section require internet access. See [SKILL.md](SKILL.md) for the full workflow.

### First-run setup

- **WeRead authorization.** Ask Codex to guide you to the hidden local prompt, or configure your API key through `WEREAD_API_KEY` or the macOS Keychain service `codex.weread.api-key`. Keep the key out of chat and the repository. [Get a WeRead API key](https://weread.qq.com/r/weread-skills)
- **Missing dependencies or fonts.** Ask Codex to check for Python 3.10+, Pillow, fonttools, Node.js with `Intl.Segmenter`, and the Source Han fonts. The [layout reference](references/layout.md) lists the required font files and where the renderer looks for them.

### Data and privacy

Fetching reading records and verifying recommendations requires access to WeRead. The HTML can contain book titles, highlights, and excerpts from your notes, so review it before sharing. When publishing the repository, commit only the source files and reusable assets. Keep your API key, personal reading data, and generated reports in your own environment.

### Credits

Thanks to the Xiaohongshu creators whose reading reports inspired these parts of the project.

| Source | Inspiration |
| --- | --- |
| [微信读书 × Codex｜我的年度阅读可视化（一）](https://xhslink.com/o/A4aHpHhPdpW) | Reading heatmap, weekly reading rhythm, time allocation, and reading garden |
| [2026年度阅读报告📕](https://xhslink.com/o/AVAUATXgV09) | Visual style, cover design, and book-entry layouts |
| [微信读书2026年度报告（Skill 版）](https://xhslink.com/o/2mlkEzl6gVc) | Word cloud and reading personality |

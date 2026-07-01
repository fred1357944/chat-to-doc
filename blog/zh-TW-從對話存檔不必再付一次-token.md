# 跟 AI 說「存成 .md」時，為什麼不該讓它再寫一遍？

> 一篇關於 **chat-to-doc** 的實戰筆記：從一次商業化諮詢、一次多付的 token，到一個可開源的小工具。

---

## 起點：一份已經講完的建議

我在用 Grok Build 盤一個旅遊內容專案（shawan）的商業化路線——聯盟、數位白板、B2B Media Kit、PayUni 金流怎麼接。模型回了一大段結構化建議：診斷、借鑑別的產品、分階段路線圖，字數大約四千字。

接著我只說了一句很自然的話：**「先存成 .md」**。

它照做了，檔案進了 `docs/`。任務完成。

但我心裡多了一個問題：**這段內容在上一則回覆裡已經完整出現過了。存檔為什麼還要讓模型把同一份 markdown 再生成一次？**

---

## 問題不在「能不能存」，在「誰付第二次錢」

很多 agent 指南裡都寫：磁碟上已有內容就 `cp`，能腳本生成就別 `Write` 整檔。道理直覺——**同一段字在對話裡已經付過 input/output 的成本，持久化應該是檔案系統的事，不是語言模型的事。**

實務上卻常常變成：

1. 對話裡生成長文（第一次 token）
2. 使用者說「存成文件」
3. Agent 用 `Write` 把全文再打進 tool 參數（第二次 token，還可能順便改幾個字）

第二次不只貴，還有 **漂移**：重寫的檔案和你在聊天裡看到的不一定逐字相同，之後要對照「當時到底說了什麼」會很煩。

我後來用同一個 thread 粗估：那份約三千六百字的 md，若再 `Write` 一次，**單在「存檔」那一輪大概多付一千四到一千九 output token**——接近又把整篇講一遍。改用腳本從 session 抽出原文，同一輪往往只要幾十字的指令加一句確認。

---

## 討論裡釐清的三件事

### 1. 「從對話複製」到底誰來複製？

**你從 UI 複製貼上** → 最省，零 agent 輸出。

**Agent「從對話複製」** → 只有當對話已經落在磁碟（例如 Grok 的 `chat_history.jsonl`）時，才能用程式讀檔、抽出 assistant 那一段，**而不是**讓模型憑記憶重打。

所以關鍵不是口號，是 **SSOT 路徑**：session 檔在哪、要抽哪一則、失敗時怎麼降級。

### 2. 這不是摘要工具，是 ETL

我們刻意不做的事：

- 讓 skill 把長文「再整理一次」再存（又花 token，又改意思）
- 沒有 transcript 還假裝能複製

要做的事很無聊、但很可靠：

**transcript → 選段規則 → 套模板（標題、日期）→ 寫入 `.md`**

模型只當編排器：決定路徑、標題、用 `longest` 還是 `contains "## 某標題"`，然後跑腳本。

### 3. 用 Skill 把紀律寫進觸發條件

光在腦裡記「別重寫」不夠。我們做成 **chat-to-doc** skill，裡面有一條硬規則：

> 使用者要存成 md，且內容已在本次 session 出現過 → **跑 export 腳本**；禁止把長文再 `Write` 一遍。

觸發詞也很口語：`存成 md`、`寫成文件`、`從對話複製`…… 符合真實用法。

---

## Grok 的 session 檔：被低估的 SSOT

Grok 會把對話寫進 `~/.grok/sessions/`（可用 `GROK_HOME` 改）。每個工作目錄一組，底下每個 session 有 `chat_history.jsonl`。

我們選 **`chat_history.jsonl`** 當匯出來源，因為裡面的 assistant 訊息常帶**完整文字**（即使同一輪還有 tool calls）。實測同一個商業化 thread：`longest` 那則約 **4124 字、99 行**；用 `--which contains` 若沒設計好，還可能抽到較短的後續訊息——所以 skill 裡寫了多種選段策略。

進階用法：在要存檔的長文外圍加 HTML 註解 marker：

```markdown
<!-- doc-export:start -->
（只匯出這裡）
<!-- doc-export:end -->
```

---

## chat-to-doc 的強項（為什麼值得裝）

| 強項 | 說明 |
|------|------|
| **省 output token** | 存檔輪次從「再生成一篇」變成「一行 python + 短回覆」 |
| **逐字可重現** | 來自當時 session 的 bytes，不是模型記憶重述 |
| **可 diff、可稽核** | 和對話紀錄對得起來，適合決策稿、商業備忘 |
| **佔位符模板** | `{{TITLE}}`、`{{DATE}}`、`{{BODY}}`，frontmatter 不用手補 |
| **選段規則** | `last-substantial` 跳過「已寫入」短句；`longest` 抓整份報告；`contains` 對標題 |
| **降級清楚** | 沒 session、要重寫、要精簡版 → 才回到正常 `Write` |
| **零依賴** | 標準庫 Python，讀 jsonl 就夠 |

它**不**解決「第一輪生成長文」的成本——那是你本來就要的工作。它解決的是 **「已經生成過，還再付一次」** 這種隱性浪費。一個 session 若存檔三四次長文，累積省下的 output token 很可觀。

---

## 一分鐘上手

```bash
git clone https://github.com/fred1357944/chat-to-doc.git
# 或只複製 scripts/export_chat_to_md.py

python3 scripts/export_chat_to_md.py \
  --cwd /path/to/your/project \
  --out docs/decision.md \
  --title "決策備忘" \
  --which longest
```

裝成 Grok / Claude skill：把 `skill/SKILL.md` 放到 `~/.grok/skills/chat-to-doc/` 或 `~/.claude/skills/chat-to-doc/`（見 repo README）。

---

## 還可以往哪走

- **Claude Code** 的 jsonl 格式適配（目前可手動 `--transcript`）
- **`updates.jsonl` chunk 重組** 當 fallback（resume 用的權威流）
- 和 **md-snapshot / 知識庫** 串：export 完直接進 git，不再經模型转手

---

## 結語

AI 協作最常見的浪費之一，不是問錯問題，而是 **把檔案系統該做的事，又交回給模型用自然語言做一遍**。

chat-to-doc 的哲學很土：**對話付過錢的內容，就用對話的紀錄檔落地。** 模型留給下一個還沒回答的問題。

若你也在寫 agent 全域規範、或常說「把剛才那份存進 repo」，歡迎直接用開源 repo，或告訴我你用的是哪一家 IDE 的 session 格式——下一版可以一起把 ETL 接上去。

**Repo：** [github.com/fred1357944/chat-to-doc](https://github.com/fred1357944/chat-to-doc)（請替換為你的實際網址）

---

*作者：開發筆記，2026。工具以 MIT 授權釋出。*
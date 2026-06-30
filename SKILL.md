---
name: transcript-fix
description: Use when correcting or polishing a speech-to-text transcript or .srt/.vtt subtitle file in any language or topic — fixing misrecognized words, proper nouns, Chinese-English spacing and filler words while keeping every timecode unchanged. Triggers on 修字幕/修逐字稿/校正字幕/SRT 修正, usually with an optional topic glossary or reference file passed as @file.
---

# Transcript Fix · 平行修字幕逐字稿

## Overview
把語音轉文字的 SRT 字幕「**只改文字、零更動時間碼**」地修好：切成多份 → 平行派 Sonnet agent 依規則逐條手動修 → 用原始時間碼重組合併並檢查。主題專有名詞由使用者提供的參考資料（或全片自動掃描）動態決定，故適用**任何主題**。

腳本只做切／合／驗（確定性工作）；**文字修正一律由 agent 逐條手動完成**（才能理解上下文）。

## 輸入
使用者通常以 `/transcript-fix @字幕.srt @參考資料.md` 呼叫：
- **必要**：一個 `.srt` 檔（待修字幕）。
- **可選**：一或多個 `.md/.txt` 參考檔（主題術語表、大綱、講稿），用來統一專有名詞；沒有就靠自動掃描＋主題推斷。

## 工作流程
先在 scratchpad 下建工作目錄 `<work>`（含 `chunks/`、`fixed/`）。`<skill>` = 本 skill 目錄。

### 1. 盤點 + 建主題詞表
- 找出待修 `.srt` 與參考檔；讀 SRT 頭尾確認格式（4 行一塊）。
- `grep -nE "[A-Za-z]"` 掃全片，列出英文／可疑 token，找**高頻誤辨候選**（同一怪詞反覆出現＝主角術語被辨錯）。
- 讀參考檔萃取正確專有名詞；推斷影片主題。
- 寫 `<work>/GLOSSARY.md`：①主題一句話 ②**誤辨→正確對應表**（高頻優先、註明判斷依據）③提醒「跨片段務必統一」。通用排版／硬性限制已在 `<skill>/references/correction-rules.md`，GLOSSARY 只放「本片主題特有」的對應，不必重抄通用規則。

### 2. 切檔
```
python3 <skill>/scripts/split.py <srt> <work>/chunks --per 150
```
在字幕邊界切成 N 份（每份約 150 條、保留絕對 index），產出 `chunk_NN.srt` 與 `manifest.json`。

### 3. 平行派 Sonnet agent
讀 `manifest.json`，依 `<skill>/references/agent-prompt-template.md` 為每份組 prompt（帶入 correction-rules、GLOSSARY、參考檔、chunk 路徑與範圍、輸出 `<work>/fixed/chunk_NN.srt`）。**把全部 N 個 `Agent(subagent_type:"claude", model:"sonnet")` 放在同一則訊息送出（並行）。**

### 4. 合併 + 檢查
```
python3 <skill>/scripts/merge.py <srt> <work>/chunks <work>/fixed <srt 所在目錄>/<原名>_修正.srt
```
merge 用「原始 index+時間碼 + 修正文字」重組，並驗證條數、index 對齊、**時間碼零變動**、**相鄰字幕重複**。退出碼 1 代表有 chunk 待重派——重派那幾個後再跑一次。
再用 `grep` 對 GLOSSARY 左欄掃最終檔，確認**殘留誤辨詞為 0**。

### 5. 回報
告知輸出路徑、修正條數、驗證結果、建議抽看段落。預設**不開瀏覽器**，交由使用者目視。

## Common Mistakes
| 雷 | 防法 |
|---|---|
| agent 改到時間碼 | merge 一律取原始時間碼，不信任 agent 輸出 |
| 跨片段術語不一致 | 先建共用 GLOSSARY，所有 agent 共用 |
| agent 把相鄰字幕文字搬移／複製 → 重複 | rules 第 4 條明禁；merge 掃相鄰重複，對照原文修 |
| 用腳本自動改文字 | 修正必須 agent 逐條手動；腳本只做切／合／驗 |
| chunk 太多、agent 過載 | `--per 150`、份數上限 14 |

## Files
- `scripts/split.py` — 切檔（字幕邊界、結構驗證）
- `scripts/merge.py` — 合併＋全套驗證（條數／對齊／時間碼／相鄰重複）
- `references/correction-rules.md` — 通用修稿原則（主題無關，給 agent 讀）
- `references/agent-prompt-template.md` — 派 agent 的 prompt 模板

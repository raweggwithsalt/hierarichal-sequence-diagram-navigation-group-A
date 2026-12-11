# 人機協作軟體開發系統（`groupctl`）使用說明書
**Version 0.1** | **適用對象：AI 輔助程式設計課程小組成員與助教**

---

## 1. 系統簡介與核心理念

本系統專為解決**「多組（人類學生 + 本機 AI Coding Agent）」**在同一個 GitHub 儲存庫（Repository）協同開發時常見的溝通混亂、分支衝突與邏輯不相容問題。

### 核心原則：
1. **工具負責機械事實，AI 負責智慧判斷**：
   - Git 與 `groupctl` 工具負責追蹤分支、Commit、讀寫事件 JSON、計算測試通過率等「機械式事實」。
   - 本機 AI Agent 負責理解雙方修改意圖、協助解衝突，並進行 **Level 3 語義相容性審查**（確認對方的改動是否破壞了你的假設）。
2. **公開事件不可變（Immutable Events）**：
   - 團隊溝通不依賴通訊軟體的私聊紀錄或複製貼上對話，而是將改動、審查、測試結果寫入 `.group/events/*.json`。
3. **個人分支 vs 權威主分支**：
   - 組員在自己的 `people/<person_id>/<topic>` 分支上自由實驗與開發。
   - `main` 分支代表小組唯一認可且通過驗證的權威狀態（Canonical State）。

---

## 2. 系統架構與角色分工

```text
                       小組作業題目 (.group/assignment/)
                                     │
                           共享 GitHub Repository
                                     │
           ┌─────────────────────────┼─────────────────────────┐
           │                         │                         │
       學生 A (P01)              學生 B (P02)              學生 C (P03)
          ↕                         ↕                         ↕
      本機 AI Agent             本機 AI Agent             本機 AI Agent
          │                         │                         │
          └─────────── groupctl (CLI 協作輔助層) ─────────────┘
                                     │
                        .group/events/*.json (不可變事件)
                                     │
                         main 分支 (權威整合狀態)
                                     │
                         .group/final/ (唯一最終成果)
```

| 角色 / 元件 | 職責說明 |
| :--- | :--- |
| **人類組員 (Human)** | 主導開發方向、決定分工、對 AI 下達簡短協作 Prompt、在重大衝突時做最後決策。 |
| **本機 AI Agent** | 撰寫程式碼、呼叫 Git 與 `groupctl`、閱讀隊友公開的事件、解決衝突與語義審查。 |
| **`groupctl` CLI** | 提供標準化的指令列工具，負責讀寫事件、比對分支狀態、記錄測試與結案。 |
| **Git / GitHub** | 提供版本控制基礎，儲存原始碼、分支歷史與 `.group/` 協作目錄。 |

---

## 3. 環境準備與安裝

本專案使用現代高效能 Python 套件管理工具 **`uv`**：

```powershell
# 1. 檢查 uv 與 git
uv --version
git --version

# 2. 安裝專案依賴與虛擬環境
uv sync
```

---

## 4. 快速上手流程（從零開始到日常開發）

### 步驟 A：專案初始化（組長執行一次）
在全新或現有 Git 專案目錄下：
```powershell
# 初始化 .group 結構
uv run groupctl init --group-id G-12 --canonical-branch main

# 註冊組員名冊
uv run groupctl member add P01 --name "Alice"
uv run groupctl member add P02 --name "Bob"
uv run groupctl member add P03 --name "Charlie"

# 提交並推送到 GitHub
git add .
git commit -m "chore: initialize group collaboration layer"
git push -u origin main
```

### 步驟 B：組員設定本機身分
每位組員 Clone 專案後，在本機設定自己的組員 ID：
```powershell
uv run groupctl config set-person P01
```

### 步驟 C：建立個人工作分支
依規範建立格式為 `people/<person_id>/<主題>` 的分支：
```powershell
git checkout -b people/P01/parser
```

---

## 5. 日常協作工作流（7 大指令詳解）

人類可直接在聊天視窗對 AI 說出簡短代號，AI 將依照 [`COLLABORATION_SKILL.md`](file:///COLLABORATION_SKILL.md) 執行對應的 `groupctl` 指令。

```text
STATUS ─── 檢視狀態與建議下一步
  │
 PUB ───── 發布完成的工作並建立 change_published 事件
  │
 SYNC ──── 抓取團隊最新事件，檢查是否影響目前分支
  │
 REV ───── 審查隊友的程式碼（發布 accept / reject 等評級）
  │
 INT ───── 整合隊友改動，進行三層驗證（Git、測試、語義審查）
  │
 TEST ──── 執行測試並發布 test_result 事件
  │
 FINAL ─── 產出候選報告經審核後正式結案
```

---

### 指令 1：`STATUS`（狀態報告）
* **人類對 AI 說**：`STATUS`
* **AI 執行指令**：
  ```powershell
  uv run groupctl status
  # 或取得 JSON 格式
  uv run groupctl status --json
  ```
* **輸出內容**：當前分支、最新 Commit、未提交檔案、距 `main` 落後/超前 commit 數、新事件數量、目前是否有阻礙（Blocker），以及**下一步行動建議**。

---

### 指令 2：`PUB`（發布成果）
當你完成了一個階段性的好功能，準備讓隊友使用時：
* **人類對 AI 說**：`PUB`，說明是「完成詞法分析器」
* **AI 執行指令**：
  ```powershell
  uv run groupctl pub --summary "完成詞法分析器" \
      --interface-change "Lexer.tokenize() 回傳 TokenList" \
      --test-run "pytest tests/test_lexer.py"
  ```
* **結果**：
  1. 將本地修改 Commit 並推送到你的個人分支。
  2. 自動產生變更代號（如 `C-P01-a1b2`）。
  3. 建立並提交不可變事件檔案 `.group/events/E-xxxx.json`。

---

### 指令 3：`SYNC`（團隊同步）
當聽說隊友有新進展，或想跟上團隊進度時：
* **人類對 AI 說**：`SYNC`
* **AI 執行指令**：
  ```powershell
  uv run groupctl sync
  # 若想順便將 main 最新已接受程式碼 merge 進來：
  uv run groupctl sync --merge-canonical
  ```
* **結果**：
  1. 自動抓取各分支新建立的事件 JSON。
  2. 列出隊友新發布的 Change ID、介面更動與已知限制。
  3. 檢查是否有與自己程式碼相依的語義變更。

---

### 指令 4：`REV <change_id>`（程式碼審查）
審查隊友發布的改動，但不立刻合併進程式碼：
* **人類對 AI 說**：`REV C-P02-9f3a`
* **AI 執行指令**：
  ```powershell
  # 查看該改動的中繼資料與 Diff
  uv run groupctl rev C-P02-9f3a

  # AI 分析後發表審查報告
  uv run groupctl rev-record --change-id C-P02-9f3a \
      --verdict accept \
      --summary "架構完整，邊界條件測試完備"
  ```
* **允許評級**：`accept`, `accept_with_changes`, `reject`, `needs_more_evidence`。

---

### 指令 5：`INT <change_id>`（整合與三層驗證）
將隊友的程式碼整合進你目前的開發分支：
* **人類對 AI 說**：`INT C-P02-9f3a`
* **AI 執行指令**：
  ```powershell
  uv run groupctl int C-P02-9f3a
  ```
* **驗證程序（3-Level Verification）**：
  * **Level 1（Git 整合）**：執行 Git Merge。若乾淨無衝突，進入 Level 2。
  * **Level 2（機械驗證）**：執行專案建置與自動化測試（`uv run pytest`）。
  * **Level 3（語義審查）**：AI 檢查合併後的邏輯，確保彼此的函式簽名、假定邊界相容。
* **記錄結果**：
  ```powershell
  uv run groupctl int-record --change-id C-P02-9f3a \
      --result success \
      --build pass --tests pass --semantic-review pass \
      --summary "無文字衝突，語義相容性確認通過"
  ```

#### 遇到衝突時的處理 SOP：
1. `groupctl int` 會自動列出所有衝突檔案。
2. AI 與人類檢視雙方衝突區塊（`<<<<<<<`），理解彼此意圖並合理解決。
3. 若解決成功：測試後提交，並透過 `groupctl int-record --conflict <file> --conflict-resolution <說明>` 記錄。
4. 若衝突嚴重無法決定：**不可自行瞎猜**，改發布阻礙事件通知全隊：
   ```powershell
   git merge --abort
   uv run groupctl blocker --summary "模型定義格式無法相容" \
       --blocking-change-id C-P02-9f3a \
       --requested-action "需要組員於會議中決定統一介面"
   ```

---

### 指令 6：`TEST [scope]`（測試與證據發布）
* **人類對 AI 說**：`TEST`
* **AI 執行指令**：
  ```powershell
  uv run groupctl test current_branch --cmd "uv run pytest" \
      --human-check "確認 CLI 輸出顏色是否正常"
  ```
* **結果**：跑測試、統計通過數/失敗數，並將測試證據發布為 `test_result` 事件供所有人查閱。

---

### 指令 7：`FINAL`（小組最終結案）
小組工作告一段落，要繳交成果報告時：
1. **切換到權威主分支**：`git checkout main`
2. **第一階段（產出候選報告）**：
   ```powershell
   uv run groupctl final candidate
   ```
   * 檢查 `.group/final/candidate.md`。
   * 列出所有已合併的 Commit、未被合併的分支、測試歷史與已知限制。
   * 展示給組員確認。
3. **第二階段（正式完成結案）**：
   ```powershell
   uv run groupctl final complete
   ```
   * 正式產出 `.group/final/final_report.md` 與機器可讀的 `.group/final/final.json`。
   * 發布 `final_result` 事件並 Push 至 GitHub。

---

## 6. 指令快速對照表

| 操作需求 | CLI 語法範例 |
| :--- | :--- |
| **初始化專案** | `uv run groupctl init --group-id <ID>` |
| **新增組員** | `uv run groupctl member add <PID> --name <Name>` |
| **列出組員** | `uv run groupctl member list` |
| **設定本地身分** | `uv run groupctl config set-person <PID>` |
| **查看狀態** | `uv run groupctl status` (或 `--json`) |
| **同步團隊進度** | `uv run groupctl sync` (或 `--merge-canonical`) |
| **發布改動** | `uv run groupctl pub --summary "<描述>"` |
| **審查改動** | `uv run groupctl rev <Change_ID>` |
| **發布審查結果** | `uv run groupctl rev-record --change-id <ID> --verdict accept --summary "..."` |
| **整合隊友改動** | `uv run groupctl int <Change_ID>` |
| **記錄整合結果** | `uv run groupctl int-record --change-id <ID> --result success --summary "..."` |
| **發布遭遇阻礙** | `uv run groupctl blocker --summary "..." --requested-action "..."` |
| **執行並記錄測試** | `uv run groupctl test current_branch --cmd "uv run pytest"` |
| **準備結案報告** | `uv run groupctl final candidate` |
| **正式結案提交** | `uv run groupctl final complete` |

---

## 7. 作業成果驗收（端對端 15 步模擬）

專案內建符合作業規範第 7 節的自動化演練腳本。助教或老師評分時，只需在終端機執行：

```powershell
uv run pytest tests/test_collaboration_e2e.py -v -s
```

腳本會自動模擬：
1. 3 位組員（Alice, Bob, Charlie）同時在線。
2. 獨立建立個人分支進行功能開發。
3. Alice 使用 `PUB` 發布加法模組。
4. Bob 使用 `SYNC` 發現改動，並透過 `INT` 成功進行無衝突整合。
5. 完成 Level 2 與 Level 3 語義相容性驗證。
6. 故意製造重疊修改引發 Git 衝突。
7. 展示 AI 與人類如何協同化解衝突並通過測試。
8. 執行整合測試並公開 `test_result`。
9. 權威主分支整合並發起 `FINAL` 結案，產出完整報告與 `final.json`。

## Hierarchical diagram navigation (added)

Extract the entire project and double-click `index.html` in Chrome or Edge. No local HTTP server, Node.js or build step is required for normal use. See `README_OFFLINE.md`. Choose **4. Hierarchical Order Navigation (ref, alt, par)** in the preset list. Alternatively import `examples/hierarchy-order-raw.json`, `examples/hierarchy-compact-layout.json`, or `examples/mixed-hierarchy-layout.json`.

- Right-click within four screen pixels of a frame's border. The Interaction Display menu contains commands appropriate for the current mode. Right-click empty canvas to keep the original drawing menu.
- Collapse reduces height but leaves original lifeline span and layout intact; Expand restores it. Fade Contents and Hide Contents retain the original expanded dimensions. Show Normally restores the normal appearance.
- From a collapsed frame choose Expand Compactly. Nested frames can also be compacted. Wheel up/down zooms toward the pointer; Ctrl+Plus and Ctrl+Minus zoom around the viewport center when the canvas is focused. Drag empty background to pan. The root's existing lifeline and message drag controls remain available; child preview content inside a reference is inspected in its own window.
- Click the diagram and press 1, 2 or 3 to change visible hierarchy depth without changing the viewport. The depth shortcut replaces prior manual display overrides. Individual frames can then be changed again.
- Choose Open in New Window on a resolvable ref. The new view displays the original definition and offers Show External Context. A combined-fragment menu opens the same interaction centered on the fragment rather than inventing a new definition. The child is a navigation/local-layout view; behavioral editing stays in the root editor.
- Click Save Layout to persist viewing settings, saved expanded geometry and local layouts. Reload and select the same preset or saved diagram. Child views remember their own settings when saved and reopened. If browser storage is blocked, Save Layout downloads a JSON backup; import the backup to restore it. Child-view JSON includes the target definition ID, original registry, external context and local view state. Open a fresh `index.html` and import it to keep the parent view open. Export JSON includes navigation state; Export SVG exports the current display modes, not the camera crop. Use Reset Auto Layout to restore the initial preset (or the imported starting layout for a saved-layout import).

See `IMPLEMENTATION_REPORT.md` for tests, examples, and known limitations.

# rvcoh：RISC-V 多核心 L1 Cache Coherence 教學模擬器

給大學生看的教學 demo：多核 RV32IM 跑 C 程式（GCC → ELF），每核 private L1 D-cache + snooping bus（MSI/MESI/MOESI），用 pygame 逐 cycle 顯示 cache 狀態與匯流排訊息。以 CHIP-8 模擬器為風格範本，**好讀 > 真實 > 速度**。
同一模擬器以 headless 模式做模擬器驗證：正確性驗證 + RQ1、RQ2、RQ5 趨勢驗證（PROJECT_PLAN.md §1.4，D072），結論以相對比較為主。A 擴充、S3、RQ3、RQ4 為選做。

> **本檔是唯一的規則檔**，人與各種 AI 工具共用（D066）。各工具自己的說明檔（例如 `CLAUDE.md`）只引入本檔，不要在那裡另外寫規則。若你的 AI 工具不會自動讀本檔，請在該工具的設定中指向本檔，並先問它一個本檔的規則（例如「註解要用什麼語言？」）確認它讀到了。

## 每次新對話：先讀這些
1. **本檔**（Codex 等工具自動載入；Claude Code 經由 `CLAUDE.md` 引入）
2. **`docs/STATUS.md`**：目前里程碑、進行中的工作、待決定事項、下一步。開始動手前一定要讀。
3. **`git status`**：確認目前分支。在 `main` 上就先開分支再改（見「Git 與協作規則」）。

## 視任務才讀（不要一開始全讀）
| 任務 | 要讀 |
|---|---|
| 規劃、換里程碑、討論範圍 | `docs/PROJECT_PLAN.md` |
| 認領或完成一個工作項目 | `docs/PROJECT_PLAN.md` §6.1 進度追蹤表（只讀那一節） |
| 改類別互動、`System.step()`、Event 欄位 | `docs/architecture.md` |
| 改 cache、bus、checker、miss 分類，或 protocol 介面 | `docs/cache_and_bus.md` |
| 改 decoder、hart，寫 ISA 測試 | `docs/isa.md` |
| 改 config 欄位或驗證 | `docs/config.md` |
| 改統計、寫實驗的 CSV 輸出 | `docs/metrics.md` |
| 實作或修改某個 protocol | `docs/protocols/<protocol>.md`（只讀那一個） |
| 想推翻或修改既有設計 | `docs/DECISIONS.md` |
| 改某個模組 | 該檔案 + 對應的 `tests/unit/test_<模組>.py`，不要掃整個 `rvcoh/` |
| 做教學情境 | 該情境資料夾的 `main.c`、`config.yaml`、`GUIDE.md` |
| 寫 C 程式、runtime、ELF loader，編譯問題 | `docs/platform.md`、`programs/runtime/`、該測資的 `GUIDE.md` |
| 做某個驗證（正確性或 RQ） | PLAN §1.4 + 該 `experiments/<資料夾>/README.md`（只讀那一個） |
| 寫驗證報告 | `docs/report/` + 各驗證 README 的結論段落 |

## 不要讀
- `*.elf`、`*.o` 等二進位檔：用 `riscv-none-elf-objdump -d <檔案>` 檢查。對本專案的 ELF，也可用 `python -m rvcoh disasm <檔案.elf>`。
- `docs/references/**`：論文/規格 PDF。只有使用者指定某一份時才讀，且只讀需要的頁。
- `results/**/*.csv` 不要整份讀：用 `head`，或寫幾行 Python 只取需要的欄位/彙總。圖片（`*.png`）只有在使用者要求檢查圖表時才看。
- `.venv/`、`__pycache__/`、`*.egg-info/`、`.pytest_cache/`、`.ruff_cache/`

## 資料夾速覽（完整說明在 PROJECT_PLAN.md §3）
```
rvcoh/          模擬器本體（扁平：一個檔案 ≈ 一個硬體元件；protocols/ 放 MSI/MESI/MOESI）
ui/             pygame 介面
programs/       runtime/（crt0、link.ld、rvcoh.h）、isa_tests/、scenarios/<情境>/
experiments/    每個 RQ 一個資料夾（README、run.py、plot.py）
results/        實驗產出 CSV/PNG（gitignore）
tests/          unit/、integration/
docs/           STATUS / PLAN / DECISIONS / architecture / protocols
                細部規格：cache_and_bus / platform / isa / config / metrics
.github/        pull_request_template.md（PR 檢查清單，含「已填追蹤表」）
```
新增頂層資料夾時，同時更新本節與 PROJECT_PLAN.md §3。

## 程式碼風格硬規則（程式碼是教材，要讓大學生讀得懂）
- 一個 class 對應一個硬體元件，欄位用硬體名詞。解碼/執行/protocol 用直白的 `if/elif` 或 `match`。
- 禁止：metaclass、decorator 註冊、動態 `getattr` 分派、超過一層的繼承、為了 DRY 而增加的抽象層。
- 三個 protocol 檔案各自完整、互不繼承；內容與 `docs/protocols/<p>.md` 表格一一對應，改一邊就改另一邊。
- 細部規格文件（`cache_and_bus`、`platform`、`isa`、`config`、`metrics`）是實作的依據：改了其中描述的行為，**同一個 PR 更新文件**。文件中標「待決定」的項目不要自行選一個實作，先提出來討論；定案時把該項改寫成規格，有取捨的記 DECISIONS。
- 函式 ≤ 40 行、檔案 ≤ 400 行；每個檔案開頭用 docstring 說明它對應的硬體概念。
- 註解、識別字、docstring、commit message 用英文；文件（docs/、GUIDE.md、README）用繁體中文。
- 寫完一段程式自問：「大二學生只看這個檔案，看得懂嗎？」看不懂就改寫，不要靠註解補救。

## 架構硬規則
- `rvcoh/` 不得 import `ui/` 或 pygame；`ui/` 只呼叫 `System` 的公開方法並讀取狀態。
- 記憶體：IMEM `0x0000_0000`、DMEM `0x8000_0000`，實體分開。Hart 只從 IMEM fetch（不經 cache、不上 bus）。load/store/AMO 只碰 DMEM；一般模擬經 L1，功能式 golden model（`use_cache=False`，D062）直接存取 DMEM。
- `l1d.size`、`imem.size`、`dmem.size`、line size、assoc、延遲一律來自 config，程式中不得有寫死的大小；相關測試要 parametrize 多組大小。
- `cache.py` 不寫死任何 coherence 狀態名稱；protocol 邏輯只在 `rvcoh/protocols/`。
- 模擬必須確定性（「後退一步」與實驗可重現都靠這點）。
- matplotlib、multiprocessing 只能出現在 `experiments/`，不進 `rvcoh/`。
- 寫實驗結論時：先寫預期趨勢再看數據；結果違反預期先查模擬器 bug；只陳述相對比較，不宣稱真實硬體的絕對效能。
- 範圍外的東西（I-cache、L2、CSR、中斷、OoO、store buffer…）不要自行加入，要做先問。

## 工作流程規則
- 執行環境：Windows。指令以 `python -m ...` 形式寫，路徑用 `/`。
- 測試：`python -m pytest -q`；lint：`ruff check . && ruff format --check .`
- 改了 `programs/` 的 C/組語 → 依該測資 `GUIDE.md` 重新編譯，並一起 commit 新的 `.elf`。
- 宣稱完成前：相關測試要全過；新功能要有測試；UI 功能要說明怎麼手動驗證。
- 每次工作結束（或使用者說「收工」）：**更新 `docs/STATUS.md`**——覆寫「目前狀態」與「下一步」，不要無限累加；舊紀錄交給 git 歷史。若有項目完成，同時**填寫追蹤表**（見下節）。
- 做了有取捨的設計決定 → 在 `docs/DECISIONS.md` **追加**一條（不改舊條目；要推翻就新增一條並註明取代哪條），並寫上提出者。

## Git 與協作規則（多人協作，人與 AI 都要遵守）
- **不在 `main` 上直接改**：`main` 只透過 PR 合併。開工先從最新的 `main` 開分支：
  `git switch main` → `git pull --rebase` → `git switch -c <類型>/<項目編號>-<簡述>`
  - 類型：`feat` 新功能、`fix` 修 bug、`docs` 文件、`test` 測試、`refactor` 重構、`exp` 研究實驗、`chore` 工具/設定。
  - 例：`feat/m1.4-decoder`、`exp/rq1-false-sharing`、`docs/s3-guide`。
- 一個分支對應追蹤表的一個項目；PR 盡量小（建議 ≤ 400 行變更，`.elf` 不計）。不要把格式化、改縮排混進功能 PR。
- Commit message：英文、祈使句、首行 ≤ 72 字元（例：`Add MESI snoop transitions`）；一個 commit 一個邏輯變更。
- 送 PR 前：`git fetch` → `git rebase origin/main`，測試與 lint 全過。PR 標題英文、說明可用繁中，照 `.github/pull_request_template.md` 填寫。
- 合併：**至少一位其他協作者 review 通過**後以 **squash merge** 合併，合併後刪分支。禁止 force-push `main`；自己的分支要 force-push 時用 `--force-with-lease`。
- 衝突處理：
  - `.elf` 衝突 → 不要手動合併，rebase 後依該測資 `GUIDE.md` 重新編譯。
  - `STATUS.md`、追蹤表衝突 → 保留雙方內容再整理，不要直接選一邊。
  - `DECISIONS.md` 編號撞號 → 後合併的人改用下一個編號。
- 不得 commit：`results/`、`.venv/`、`.claude/settings.local.json`、個人 IDE 設定、任何密碼或 token。`.claude/settings.json` 是共用設定，修改要在 PR 說明理由。
- 換行一律 LF、`.elf` 視為二進位，由 `.gitattributes` 控制，不要在本機改掉。
- **AI 額外限制**：只在使用者要求時 commit / push / 開 PR；不得 merge PR、不得 push 到 `main`；發現改動在 `main` 上，先開分支再 commit。

## 進度追蹤表規則（`docs/PROJECT_PLAN.md` §6.1）
- **開工（認領）**：先看表，`進行中` 的項目已有人做，不要重複；要接手先問負責人。認領時在分支第一個 commit 把該項目「狀態」改 `進行中`，填「負責人」與「預計完成」，並開 **draft PR** 讓其他人看得到。
- **完成**：在完成該項目的那個 PR 裡一併填表——「狀態」改 `完成`、「實際完成」填合併日（`YYYY-MM-DD`，送審時先填預計合併日，合併前確認）、「PR」填編號、「協作者」補上參與寫程式/review/測試的人。**沒填表的 PR 不算完成，reviewer 應要求補上。**
- 延期或放棄：更新「預計完成」或把狀態改 `暫停`，在「備註」寫原因。
- 里程碑（§6 表）的狀態在其下所有項目都 `完成` 後才改 `完成`，並填實際完成日。
- 新增成員：在 §0 協作者名單加一列；新增工作項目：在 §6.1 對應里程碑下加一列，編號接續。

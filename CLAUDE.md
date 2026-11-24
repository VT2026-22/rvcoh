# rvcoh：RISC-V 多核心 L1 Cache Coherence 模擬器

用 Python 模擬多核 RV32IA，每核 private L1 D-cache + snooping bus（MSI/MESI/MOESI），研究 coherence 行為，最後做 trace 回放視覺化介面。

## 每次新對話：先讀這些
1. **本檔**（自動載入）
2. **`docs/STATUS.md`**：目前里程碑、進行中的工作、已知問題、下一步。開始動手前一定要讀。

## 視任務才讀（不要一開始全讀）
| 任務 | 要讀 |
|---|---|
| 規劃、換里程碑、討論範圍 | `docs/PROJECT_PLAN.md` |
| 改模組介面、trace 格式、資料流 | `docs/architecture.md` |
| 實作或修改某個 protocol | `docs/protocols/<protocol>.md`（只讀那一個） |
| 想推翻或修改既有設計 | `docs/DECISIONS.md` |
| 改某個模組 | 該模組 + 對應的 `tests/unit/test_<模組>.py`，不要掃整個 `src/` |
| 跑實驗 | 該實驗的 `experiments/expXX_*/README.md` |

## 不要讀
- `results/raw/**`、任何 `*.jsonl` trace：可能很大。要看內容就用 `python tools/trace_summary.py <檔案>`，或 `head -n 20`。
- `docs/references/**`：論文/規格 PDF。只有使用者指定某一份時才讀，且只讀需要的頁。
- `notebooks/**`：個人探索用，不代表專案現況。
- `.venv/`、`__pycache__/`、`*.egg-info/`、`.pytest_cache/`、`.ruff_cache/`
- `results/summary/*.csv` 不要整份讀；用 pandas 或 `head` 看需要的欄位。

（`.claude/settings.json` 對大型產出設了硬性 deny；其餘是本檔的軟性規則。）

## 資料夾速覽（完整說明在 PROJECT_PLAN.md §3）
```
src/rvcoh/{isa,core,memory,coherence,sim}/  模擬器本體
programs/      RISC-V .s 程式（basic/ 功能測試、workloads/ 實驗用）
configs/       YAML 實驗設定
tests/         unit/ 與 integration/
experiments/   每個 RQ 一個資料夾（README + run.py）
tools/         輔助腳本（trace_summary 等）
results/       產出物（gitignore）：raw/ summary/ figures/
viz/           視覺化介面，只讀 results/
docs/          STATUS / PLAN / DECISIONS / architecture / protocols
```
新增頂層資料夾時，同時更新本節與 PROJECT_PLAN.md §3。

## 架構硬規則
- `src/rvcoh` **不得 import** `viz/`；`viz/` 只讀 trace/CSV 檔，不 import 模擬器內部類別（`rvcoh.sim.trace` 的 schema 常數除外）。
- `cache.py` 不寫死任何 protocol 狀態；protocol 邏輯只在 `coherence/`。
- Protocol 轉移表要和 `docs/protocols/<p>.md` 的表格一致；改一邊就要改另一邊。
- Trace schema 改動：先改 `docs/architecture.md`、版本號 +1，再改程式與 viz。
- **哈佛架構（D004）：** IMEM 與 DMEM 是兩個獨立位址空間。hart 只從 IMEM fetch（不經 cache、不上 bus）；load/store/AMO 只碰 DMEM 且一律經過 L1 D-cache。兩條路徑不可互通。
- **L1 大小、IMEM 大小、DMEM 大小**、line size、assoc、各種延遲一律來自 config（欄位見 PROJECT_PLAN.md §2.4），程式中不得出現寫死的大小常數；相關測試要 parametrize 多組大小。
- 模擬結果必須可重現（固定 seed、確定性排程）。

## 工作流程規則
- 執行環境：Windows。指令以 `python -m ...` 形式寫，路徑用 `/`。
- 測試：`python -m pytest -q`；lint：`ruff check . && ruff format --check .`
- 宣稱完成前：相關測試要全過；新增功能要有測試。
- 每次工作結束（或使用者說「收工」）：**更新 `docs/STATUS.md`**——覆寫「目前狀態」與「下一步」，不要無限往下累加；舊紀錄交給 git 歷史。
- 做了有取捨的設計決定 → 在 `docs/DECISIONS.md` **追加**一條（不改舊條目；要推翻就新增一條並註明取代哪條）。
- 文件用繁體中文；程式碼、識別字、註解、commit message 用英文。
- 不要自行擴大範圍（例如加 L2、OoO、store buffer）；範圍見 PROJECT_PLAN.md §1.3，要做先問。

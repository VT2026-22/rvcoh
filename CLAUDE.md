# rvcoh：RISC-V 多核心 L1 Cache Coherence 教學模擬器

給大學生看的教學 demo：多核 RV32IMA 跑 C 程式（GCC → ELF），每核 private L1 D-cache + snooping bus（MSI/MESI/MOESI），用 pygame 逐 cycle 顯示 cache 狀態與匯流排訊息。以 CHIP-8 模擬器為風格範本，**好讀 > 真實 > 速度**。
同一模擬器以 headless 模式做研究實驗 RQ1–RQ5（PROJECT_PLAN.md §1.4），結論以相對比較為主。

## 每次新對話：先讀這些
1. **本檔**（自動載入）
2. **`docs/STATUS.md`**：目前里程碑、進行中的工作、待決定事項、下一步。開始動手前一定要讀。

## 視任務才讀（不要一開始全讀）
| 任務 | 要讀 |
|---|---|
| 規劃、換里程碑、討論範圍 | `docs/PROJECT_PLAN.md` |
| 改類別互動、`System.step()`、Event 欄位 | `docs/architecture.md` |
| 實作或修改某個 protocol | `docs/protocols/<protocol>.md`（只讀那一個） |
| 想推翻或修改既有設計 | `docs/DECISIONS.md` |
| 改某個模組 | 該檔案 + 對應的 `tests/unit/test_<模組>.py`，不要掃整個 `rvcoh/` |
| 做教學情境 | 該情境資料夾的 `main.c`、`config.yaml`、`GUIDE.md` |
| C 執行環境、編譯問題 | `programs/runtime/`、`tools/build_programs.py`、PLAN §2.5 |
| 做某個研究問題 | PLAN §1.4 + 該 `experiments/rqN_*/README.md`（只讀那一個 RQ） |
| 寫研究報告 | `docs/report/` + 各 RQ 的 README 結論段落 |

## 不要讀
- `*.elf`、`*.o` 等二進位檔：要看內容用 `riscv-none-elf-objdump -d` 或 `python -m rvcoh --disasm <檔案>`。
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
tools/          build_programs.py（呼叫 riscv-none-elf-gcc）
tests/          unit/、integration/
docs/           STATUS / PLAN / DECISIONS / architecture / protocols
```
新增頂層資料夾時，同時更新本節與 PROJECT_PLAN.md §3。

## 程式碼風格硬規則（程式碼是教材，要讓大學生讀得懂）
- 一個 class 對應一個硬體元件，欄位用硬體名詞。解碼/執行/protocol 用直白的 `if/elif` 或 `match`。
- 禁止：metaclass、decorator 註冊、動態 `getattr` 分派、超過一層的繼承、為了 DRY 而增加的抽象層。
- 三個 protocol 檔案各自完整、互不繼承；內容與 `docs/protocols/<p>.md` 表格一一對應，改一邊就改另一邊。
- 函式 ≤ 40 行、檔案 ≤ 400 行；每個檔案開頭用 docstring 說明它對應的硬體概念。
- 註解、識別字、docstring、commit message 用英文；文件（docs/、GUIDE.md、README）用繁體中文。
- 寫完一段程式自問：「大二學生只看這個檔案，看得懂嗎？」看不懂就改寫，不要靠註解補救。

## 架構硬規則
- `rvcoh/` 不得 import `ui/` 或 pygame；`ui/` 只呼叫 `System` 的公開方法並讀取狀態。
- 記憶體：IMEM `0x0000_0000`、DMEM `0x8000_0000`，實體分開。hart 只從 IMEM fetch（不經 cache、不上 bus）；load/store/AMO 只碰 DMEM，一律經過 L1。
- `l1d.size`、`imem.size`、`dmem.size`、line size、assoc、延遲一律來自 config，程式中不得有寫死的大小；相關測試要 parametrize 多組大小。
- `cache.py` 不寫死任何 coherence 狀態名稱；protocol 邏輯只在 `rvcoh/protocols/`。
- 模擬必須確定性（「後退一步」與實驗可重現都靠這點）。
- matplotlib、multiprocessing 只能出現在 `experiments/`，不進 `rvcoh/`。
- 寫實驗結論時：先寫預期趨勢再看數據；結果違反預期先查模擬器 bug；只陳述相對比較，不宣稱真實硬體的絕對效能。
- 範圍外的東西（I-cache、L2、CSR、中斷、OoO、store buffer…）不要自行加入，要做先問。

## 工作流程規則
- 執行環境：Windows。指令以 `python -m ...` 形式寫，路徑用 `/`。
- 測試：`python -m pytest -q`；lint：`ruff check . && ruff format --check .`
- 改了 `programs/` 的 C/組語 → 執行 `python tools/build_programs.py`，並一起 commit 新的 `.elf`。
- 宣稱完成前：相關測試要全過；新功能要有測試；UI 功能要說明怎麼手動驗證。
- 每次工作結束（或使用者說「收工」）：**更新 `docs/STATUS.md`**——覆寫「目前狀態」與「下一步」，不要無限累加；舊紀錄交給 git 歷史。
- 做了有取捨的設計決定 → 在 `docs/DECISIONS.md` **追加**一條（不改舊條目；要推翻就新增一條並註明取代哪條）。

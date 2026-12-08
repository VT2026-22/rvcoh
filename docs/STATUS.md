# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準；這裡只記整體狀態與需要交接的細節。

**最後更新：** 2026-12-08
**目前里程碑：** M3 / M4 進行中——cache 接入已隨 #20 進入 #19 分支，待 #19 進 main；之後接 stats / miss classifier / checker

## 目前狀態
- 已定案的總體設計見 DECISIONS D005–D055（`main`）；D056～D058 在 #20、D059 在 #22。開發環境：`python -m venv .venv` → `pip install -e ".[dev]"`；`python -m pytest -q`、`ruff check . && ruff format --check .`。`main`（#21）上 1497 tests 通過；#19 整合 Checker 與 cache 接入後 1577 tests、Ruff lint／format 均通過。
- **M0**（進行中）：M0.1 repo 設定（#2）、M0.2 runtime（#4，D017、D018）、M0.4 README 工具鏈（#7）完成；M0.3、M0.5 進行中；M0.8 config.md 定案在 #22；M0.6、M0.7（platform / isa 文件定案）未開始。
- **M1**（#5，吳宗喬）：config、ELF loader、IMEM / DMEM、decoder、hart（RV32IM + FENCE + ECALL）、暫時性 Bus、System、CLI；尚有待補項目（見「進行中」）。
- **規格已定案**：`cache_and_bus.md` §3（D034～D042）、`metrics.md` MET-1～MET-10（D041、D045～D053；MET-8 的 ROI 仍待決定）、CFG-5（D049）；`config.md` 全份以 M1.1 實作定案（#22，D059，已合併至 #19 分支，尚未進入 main）。
- **已合併的元件**：`cache.py`（#11）、可插拔替換策略（#15，D055）、`protocols/msi.py`（#12，測試讀文件表格 D054）、`miss_classifier.py`（#13）、`stats.py`（#17）、延遲抖動（#10，D043）、獨立 Checker（#21，尚未接入 System）。
- **cache 接入後的模型（#20 已合併至 #19，尚未進 main；main 仍是暫時性 Bus、無 cache）**：
  - 預設 `Hart → L1 → SnoopBus → DMEM`；`System.step()` 依 §3.1（匯流排完成 → hart 0…N−1 → 匯流排選中）；`SnoopBus` 一次一筆、round-robin，選中時依 §3.7 一次完成。
  - `System(..., use_cache=False)` 保留暫時性 Bus（直接 DMEM）給 golden model（D058）；讀最終記憶體一律用 `System.debug_read()`（dirty L1 優先，PF-8 / D056）。
  - 預設 protocol 暫為 MSI（D057）；**MESI 已可選**（M5.3，分支 `feat/m5.3-mesi`），MOESI 選了會報「尚未實作」；`use_cache=False` 不使用 protocol。
  - two_harts：742 → 293 cycles；hello_harts 在 cache 模式下核之間的輸出交錯會隨時序改變。
- **Workload 注意事項**：無鎖 `counter++` 若是緊迴圈，MSI + round-robin 下匯流排從不空閒、兩核嚴格輪流，開了抖動也是任何 seed 結果相同；共享存取之間放一段不碰記憶體的運算，且 `bus.latency_jitter` > 0，seed 才會改變結果（`test_race_jitter.py`）。**M6 race 情境與 RQ workload 要照做，並寫進 GUIDE。**

## 進行中與合併狀態
- **#19 M4.6**（楊凱鈞）：`bus.c2c_latency`（由 `l1d` 移來，預設 5）、`bus.upgrade_latency`（預設 1），皆 ≥ 1；暫時性 Bus 不使用這兩個欄位，#20 的 SnoopBus 已接上。#19 現包含 #20、#22，已同步 main 的 #21 並解決文件衝突。
- **#20 M4.1 第二部分已合併至 #19，尚未進 main**（楊凱鈞，與吳宗喬共同負責）：SnoopBus、Hart 走 L1、§3.1 順序、PF-8、D056～D058。
- **#22 M0.8 已合併至 #19 分支，尚未進入 main**（楊凱鈞）：config.md 以 M1.1 的 `config.py` 定案（D059）：不提供 `system.max_cycles`（PF-2 deadlock 判定標為尚未實作）、CFG-4 不做警告、指令 cycle 的 YAML 格式移到 M0.7。
- **#21 M4.3 已合併至 main**（楊凱鈞）：`checker.py` 元件與單元測試已完成：byte 影子記憶體（`record_store` / `check_load`）、`check_states` 以 protocol 介面檢查 Single-Writer / 單一 owner，違規拋 `CoherenceViolation`。已同步 main；尚未接入 System，M4.3 維持「進行中」直到 golden model 測試完成。

- #5 的待補項目（吳宗喬，見 PLAN §6.1 備註）：
  - M0.3：GUIDE 改 xPack；用 xPack 15.2.0-1 重編 ELF 後 3 個整合測試因寫死 cycle 數失敗（742→744、880→879；#20 後這兩個數字在無 cache 模式的測試裡），需改測試或重編並更新數字。
  - M0.5 Event 欄位、M1.1 `test_config.py` 其餘部分、M1.5 EBREAK（等 ISA-6）、M1.6 正式 headless；`rvcoh/` 約 100 行中文註解待改英文（無對應項目）。

## 下一步
1. **待 review／合併 #19。** #18、#21 已進 main；#20 與 #22 已合併至 #19，將隨 #19 進 main，不需再切換 #20 的 base。保留 D056～D059 與雙方追蹤資料。
2. **通知吳宗喬**：已接手 M4.1 並列為共同負責人；#20 改到對方寫的 Hart / Bus / System，最好請對方 review。
3. **M4.1 第三部分**（#19 合併後）：照 `stats.py` 檔頭時點呼叫 `record_*()`、接 `MissClassifier`、在第 4 步呼叫 `Checker.check_states()`，hit 路徑呼叫 `record_store()` / `check_load()`；加「`check_invariants` 開關結果完全相同」與 golden model 比對測試，完成後 M4.1、M4.3 改「完成」。
4. **M5.3 MESI**（楊凱鈞，分支 `feat/m5.3-mesi`）：`mesi.md` + `mesi.py` + 讀表格的單元測試 + System 整合測試已完成。預設 protocol 仍是 MSI：改成 MESI 會讓 #23 的 `test_system_monitoring.py` 兩個手算測試失敗（它們假設讀完再寫要送 `BusUpgr`），所以等 #23 合併後再改預設（新增 DECISIONS 取代 D057，並把那兩個測試固定 `protocol: MSI` 或改數字）。之後做 M5.4 MOESI。
5. `main` 不設分支保護（D015），合併前務必有一位其他協作者 review。

## 待決定
- M1 完成前：isa.md ISA-6（EBREAK）、ISA-5 的 config 格式（M0.7）。
- 實作 deadlock 判定時（M1.6 / M7.0）：cycle 上限放 config 欄位或 `run_headless()` 參數（PF-2、config.md CFG-3，D059）。
- PF-8 已由 #20 採用 debug read（D056），目前在 #19 分支，待 #19 進 main。
- M5 前：isa.md ISA-2～ISA-4、ISA-7（LR/SC、AMO）；platform.md PF-1b（mark 標記的 ecall 編號）、PF-3、PF-4（lock / barrier 寫法）。
- M7.0 前：metrics.md MET-8 要不要加量測區段（ROI）。
- 4 核時的畫面版面——原訂 M4 前，已逾期；M2 / M4.4（`bus_panel`）開工前一定要定。
- 尚無負責人的項目（M2、M3.4、M4.4、M5、M6、M7 等）——分工會議後填入 PLAN §6.1。

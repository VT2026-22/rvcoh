# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準；這裡只記整體狀態與需要交接的細節。

**最後更新：** 2026-12-05
**目前里程碑：** M3 / M4 的獨立元件已完成，下一步是把 cache 接進 Hart / Bus（M4.1）

## 目前狀態
- 已定案的總體設計見 DECISIONS D005–D055；開發環境：`python -m venv .venv` → `pip install -e ".[dev]"`；`python -m pytest -q`、`ruff check . && ruff format --check .`。`main` 上全專案 1406 tests 通過。
- **M0**：repo 設定（#2）、runtime（#4，ecall 採 Linux 慣例 D017、`.bss` 由 loader 清零 D018）、README 工具鏈（#7）完成。
- **M1**（#5，吳宗喬）：config、ELF loader、IMEM / DMEM、decoder（48 條）、hart（RV32IM + FENCE + ECALL exit / write）、暫時性 Bus、System cycle 模型、CLI。
  - 目前 `System.step()` 順序：DMEM → Bus → Hart（依 ID）；Bus 允許多筆重疊、不仲裁（D029～D032）。尚無 cache / snoop / checker / Event。
- **規格已定案**：`cache_and_bus.md` §3（#6，D034～D042）、`metrics.md` MET-1～MET-10（#14，D041、D045～D053）、CFG-5（D049）。
- **已合併、尚未接入 Hart / Bus 的元件**：
  - `cache.py`（#11）：`access()`（hit / upgrade / miss）、`allocate()`、`fill()`、`snoop()`、`debug_read()`；只經 protocol 介面得知狀態意義（D044）。
  - `miss_classifier.py`（#13）：依 §3.9 分 coherence / cold / capacity / conflict，影子 cache 全關聯 LRU。
  - `protocols/msi.py` + `docs/protocols/msi.md`（#12）：測試直接讀文件表格（D054），MESI / MOESI 照此慣例。
  - 匯流排延遲抖動（#10，D043）：`system.seed` + `bus.latency_jitter`，目前加在暫時性 Bus 的 DMEM 交易上。

## 進行中
- **M4.3 `checker.py`**（楊凱鈞，分支 `feat/m4.3-checker`）：元件與單元測試完成——byte 影子記憶體（`record_store` / `check_load`）與每 cycle 的 Single-Writer / 單一 owner 檢查（`check_states`），以 `on_cpu` / `on_evict` 推導、不寫死狀態名稱；違規拋 `CoherenceViolation`。尚未接入 System；golden model 整合測試等 M4.1。
- **M3.2 `stats.py`**（楊凱鈞，分支 `feat/m3.2-stats`，draft PR）：計數元件、`check_consistency()`（metrics.md §3 第 1～7、9 條）與 CSV 列；metrics.md 補了三個邊界情況（stall 只在該段結束時計、檢查 1 只對已 exit 的核、未配對的標記報錯）。尚未接入 System。
- **M8.4 可插拔替換策略**（PR #15，D055，謝旻晏）：已依 2026-12-04 review 修正，待再次 review。Cache 在 grant 時判斷是否插入，Hart 以一般 `access()` 重試。YAML 選項與 PLRU 仍屬 M8.3。
- #5 的待補項目（吳宗喬，細節見 PLAN §6.1 備註）：
  - M0.3：GUIDE 改用 xPack `riscv-none-elf-gcc`；xPack 15.2.0-1 重編後有 3 個整合測試因寫死 cycle 數失敗。
  - M1.1：補 `tests/unit/test_config.py`。M1.5：EBREAK（等 ISA-6）。M1.6：正式 headless。M0.5：Event 欄位。M4.1：round-robin / snoop。
  - 程式碼清理（尚無對應項目）：`rvcoh/` 約 100 行中文註解違反「註解用英文」規則；`Hart.step()` 與 `Bus.read/write` 的零延遲路徑只有測試使用。

## 下一步
1. **`config.py` 跟上規格**（小 `chore` PR）：`l1d.c2c_latency` 改名為 `bus.c2c_latency`、新增 `bus.upgrade_latency`（預設 1）。目前 YAML 寫 `bus.c2c_latency` 會因「不認得的欄位」報錯。
2. **M3.2 `stats.py`** 送審、合併後填追蹤表；接入 System 時照 `stats.py` 檔頭的時點呼叫 `record_*()`。
3. **M4.1 把 Cache 接進 Hart / Bus**（需與吳宗喬協調分工）：Hart 的 load / store 改走 `Cache.access()`；Bus 依 §3.5 / §3.7 用 `allocate` / `snoop` / `fill` 執行交易、改為一次一筆＋round-robin；`System.step()` 把匯流排「選中」移到 hart 之後（§3.1，D034）；延遲抖動改為每次選中抽一次（§3.4，D043）；接上 `MissClassifier`。
4. **M5.3 MESI / M5.4 MOESI** 可先做成獨立元件 + 單元測試。
5. `main` 不設分支保護（D015），合併前務必有一位其他協作者 review。

## 待決定
- M1 前：isa.md ISA-2～ISA-4 / ISA-6～ISA-7、ISA-5 的 config 格式；config.md CFG-3 的 `system.max_cycles`、CFG-4 其餘規則。
- M4.1 前：platform.md PF-8（ECALL write 的 buffer 要經 L1 的 debug read）。
- M7.0 前：metrics.md MET-8 要不要加量測區段（ROI）。
- M5 前：platform.md PF-1b（mark 標記的 ecall 編號）、PF-3、PF-4（lock / barrier 寫法）。
- 4 核時的畫面版面——M4 前決定。
- 各項目的負責人與預計完成日——分工會議後填入 PLAN §6.1。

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
- **M4.1 第二部分：cache 接入**（楊凱鈞，與吳宗喬共同負責，分支 `feat/m4.1-snooping-bus`，疊在 M4.6 上）：新增 `SnoopBus`（`snoop_bus.py`），Hart 的 load / store 走 L1，`System.step()` 依 §3.1；`use_cache=False` 保留暫時性 Bus 給 golden model（D058）；ECALL write 依 PF-8 debug read（D056）；預設 protocol 暫改 MSI（D057）。two_harts 由 742 降為 293 cycles。觀察：無鎖 `counter++` 若是緊迴圈，在 MSI + round-robin 下匯流排從不空閒、兩核嚴格輪流，任何 seed 都是 20；每次累加後加一段不碰記憶體的延遲迴圈，不同 seed 又會得到不同結果（`test_race_jitter.py`）。**M6 的 race 情境與 RQ workload 要在共享存取之間放其他運算。**
- **M4.6 bus 延遲欄位**（楊凱鈞，分支 `chore/m4.6-bus-latency-config`）：`BusConfig` 新增 `c2c_latency`（由 `l1d` 移來，預設 5）與 `upgrade_latency`（預設 1），皆 ≥ 1；Bus 尚未使用，M4.1 接 cache 時再接上。
- **M3.2 `stats.py`**（楊凱鈞，分支 `feat/m3.2-stats`，draft PR）：計數元件、`check_consistency()`（metrics.md §3 第 1～7、9 條）與 CSV 列；metrics.md 補了三個邊界情況（stall 只在該段結束時計、檢查 1 只對已 exit 的核、未配對的標記報錯）。尚未接入 System。
- **M8.4 可插拔替換策略**（PR #15，D055，謝旻晏）：已依 2026-12-04 review 修正，待再次 review。Cache 在 grant 時判斷是否插入，Hart 以一般 `access()` 重試。YAML 選項與 PLRU 仍屬 M8.3。
- #5 的待補項目（吳宗喬，細節見 PLAN §6.1 備註）：
  - M0.3：GUIDE 改用 xPack `riscv-none-elf-gcc`；xPack 15.2.0-1 重編後有 3 個整合測試因寫死 cycle 數失敗。
  - M1.1：補 `tests/unit/test_config.py`。M1.5：EBREAK（等 ISA-6）。M1.6：正式 headless。M0.5：Event 欄位。
  - 程式碼清理（尚無對應項目）：`rvcoh/` 約 100 行中文註解違反「註解用英文」規則；`Hart.step()` 與 `Bus.read/write` 的零延遲路徑只有測試使用。

## 下一步
1. **M4.6** 送審、合併後填追蹤表。
2. **M3.2 `stats.py`** 送審、合併後填追蹤表；接入 System 時照 `stats.py` 檔頭的時點呼叫 `record_*()`。
3. **M4.1 第三部分**：M3.2 / M4.3 合併後，接上 `Stats`、`MissClassifier`、`Checker`（第 4 步），加「`check_invariants` 開關結果相同」與 golden model 整合測試。
4. **M5.3 MESI / M5.4 MOESI**、**M4.3 `checker.py`**（§3.10）可先做成獨立元件 + 單元測試。
5. `main` 不設分支保護（D015），合併前務必有一位其他協作者 review。

## 待決定
- M1 前：isa.md ISA-2～ISA-4 / ISA-6～ISA-7、ISA-5 的 config 格式；config.md CFG-3 的 `system.max_cycles`、CFG-4 其餘規則。
- M7.0 前：metrics.md MET-8 要不要加量測區段（ROI）。
- M5 前：platform.md PF-1b（mark 標記的 ecall 編號）、PF-3、PF-4（lock / barrier 寫法）。
- 4 核時的畫面版面——M4 前決定。
- 各項目的負責人與預計完成日——分工會議後填入 PLAN §6.1。

# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準；這裡只記整體狀態與需要交接的細節。

**最後更新：** 2026-12-01
**目前里程碑：** M0 工具鏈與 M1 模擬器基礎元件進行中

## 目前狀態
- 已定案的總體設計見 DECISIONS D005–D044；開發環境：`python -m venv .venv` → `pip install -e ".[dev]"`；`python -m pytest -q`、`ruff check . && ruff format --check .`。
- M0.1 repo 設定（#2）、M0.2 runtime（#4）完成。runtime 的 ecall 採 Linux 慣例（D017）；`.bss` 由 ELF loader 清零（D018）。
- PR #5（吳宗喬，2026-11-30 合併）：config、ELF loader、IMEM / DMEM、decoder（48 條）、hart（47 條，RV32IM + FENCE + ECALL exit / write）、暫時性 Bus、System cycle 模型、CLI，以及 two_harts / hello_harts / isa_tests/rv32im 範例。全專案 1239 tests 通過。
  - 目前 `System.step()` 順序：DMEM → Bus → Hart（依 ID）；Bus 允許多筆重疊、不仲裁、不加延遲（D029～D032）。尚無 cache / snoop / checker / Event。
- **M3.0 cache_and_bus.md 定案**（PR #6，D034～D042），規格在 §3：
  - §3.1 每 cycle 順序：匯流排完成 → hart 0…N−1 → 匯流排選中 → checker → events
  - §3.2 交易在**被選中時**一次生效，請求方 stall、匯流排保持忙碌
  - §3.3 miss 完成時只重新存取 L1（不重算基本 cycles），重新存取不計統計
  - §3.4 延遲：DMEM / `bus.c2c_latency` / `bus.upgrade_latency`；WriteBack + fill 一次選中
  - §3.5 佇列每 hart 一格，被選中時才決定交易種類；round-robin 從上次 + 1 開始
  - §3.6 只有 dirty 的 M、O 供應資料；§3.7 miss 流程與 victim 規則；§3.8 真正的 LRU
  - §3.9 hit / miss / upgrade 互斥、coherence 優先的 miss 分類；§3.10 checker（不是硬體，不影響模擬）
  - 同時定案：config.md CFG-3 的 `bus` section（D036）、metrics.md MET-1（D041）。
- M0.4 README 工具鏈安裝說明（PR #7）已於 2026-11-30 合併。
- **M3.3 `miss_classifier.py`**（分支 `feat/m3.3-miss-classifier`）：依 §3.9 分 coherence / cold / capacity / conflict；`record_access` / `record_fill` / `record_invalidate` 三個事件，影子 cache 全關聯 LRU、不跟著 invalidate。不是硬體、不影響模擬；尚未接入。全專案 1271 tests 通過。
- **M4.2 MSI**（分支 `feat/m4.2-msi`）：`docs/protocols/msi.md`（狀態、CPU / fill / snoop / evict 四張表、S1 範例）與 `rvcoh/protocols/msi.py`。`tests/unit/test_msi.py` 讀文件表格逐列比對、檢查 §3.6 供應規則與純函式。慣例見 D054（不可能組合報錯、`on_evict(I)` 為 false），MESI / MOESI 照做。全專案 1284 tests 通過。
- **M4.5 匯流排延遲抖動**（D043，取代 D014 第 2 項）：`system.seed` + `bus.latency_jitter`（預設 0 = 關閉，既有 cycle 數不變）。Bus 以私有 `random.Random(seed)` 每筆 request 抽 `0..N` 額外 cycles；同 seed 結果完全相同，換 seed 改變交錯。`tests/integration/test_race_jitter.py`：雙核無鎖 `counter++` ×20，jitter 0 時同步、counter = 20；jitter 10 時依 seed 得到 20–22。全專案 1268 tests 通過。
- **M3.1 `cache.py`**（PR #11）：Cache 元件完成——位址切分、`access()`（hit / upgrade / miss）、`allocate()`（最小 `INVALID` way → LRU victim，回傳 `Eviction`）、`fill()`、`snoop()`、無副作用的 `debug_read()`；只經 protocol 介面得知狀態意義。依 review 修正：`line_size` ≥ 4、存取參數在改動狀態 / LRU 前先驗證（D044）。尚未接入 Hart / Bus。全專案 1329 tests 通過。

## 進行中
- PR #5（吳宗喬）已於 2026-11-30 合併，楊凱鈞事後 review：M1.2、M1.3、M1.4 完成；其餘項目仍有待補（細節見 PLAN §6.1 備註）：
  - M0.3：GUIDE 改用 xPack `riscv-none-elf-gcc`；xPack 15.2.0-1 重編後有 3 個整合測試因寫死 cycle 數失敗，需處理。
  - M1.1：補 `tests/unit/test_config.py`。
  - M1.5：EBREAK 執行（等 ISA-6）。M1.6：正式 headless 與其餘逐指令 ELF。M0.5：Event 欄位。M4.1：round-robin / snoop。
  - 程式碼清理（尚無對應項目）：`rvcoh/` 約 100 行中文註解違反「註解用英文」規則；`Hart.step()` 與 `Bus.read/write` 的零延遲路徑只有測試使用。
- 楊凱鈞的 draft PR：#10 M4.5 延遲抖動、#11 M3.1 `cache.py`、#12 M4.2 MSI，待 review；M3.3 程式、測試、文件完成，尚未 commit / 開 PR。

## 下一步
1. **`config.py` 跟上規格**（小 `chore` PR，或併入 M4.1）：`l1d.c2c_latency` 改名為 `bus.c2c_latency`、新增 `bus.upgrade_latency`（預設 1）。在此之前照文件在 YAML 寫 `bus:` 會因「不認得的 section」報錯。
2. **接線（M4.1，需與吳宗喬協調）**：#11 Cache、#12 MSI、M3.3 分類器到位後，Bus 改一次一筆＋round-robin，Hart 改走 `Cache.access()`，並在第一次存取 / fill / snoop invalidate 時通知 `MissClassifier`。
3. **接 cache 時調整 `System.step()`**：把匯流排「選中」移到 hart 之後（§3.1，D034）；Bus 改為一次一筆＋round-robin（§3.5）。
4. PF-8（ECALL write 的 buffer 要經 L1 的 debug read）在 M3 接 cache 前要定。
5. 協作者：4 人皆已加入 repo，wdfw、chullukechul、BunanSia 皆有寫入權限。`main` 不設分支保護（D015），合併前務必有一位其他協作者 review。
- M3.1（楊凱鈞）：PR #11（draft），已依張毓倫的 review（P2 / P3）修正並 rebase 到 `main`，待再次 review。

## 下一步
1. **`config.py` 跟上規格**（小 `chore` PR，或併入 M4.1）：`l1d.c2c_latency` 改名為 `bus.c2c_latency`、新增 `bus.upgrade_latency`（預設 1）。`BusConfig` 已隨 M4.5 建立（目前只有 `latency_jitter`），在此之前 YAML 寫 `bus.c2c_latency` 會因「不認得的欄位」報錯。
2. **把 Cache 接進 Hart / Bus**（M4.1，需與吳宗喬協調）：Hart 的 load / store 改走 `Cache.access()`，Bus 依 §3.5 / §3.7 用 `allocate` / `snoop` / `fill` 執行交易。需要先有一個 protocol（M4.2 MSI）。M3.2 `stats.py`、M3.3 `miss_classifier.py` 可平行開工。
3. **接 cache 時調整 `System.step()`**：把匯流排「選中」移到 hart 之後（§3.1，D034）；Bus 改為一次一筆＋round-robin（§3.5）；延遲抖動改為每次選中抽一次（§3.4，D043）。
4. M0.4 README 工具鏈安裝說明；PF-8（ECALL write 的 buffer 要經 L1 的 debug read）在 M3 接 cache 前要定。
5. 協作者：謝旻晏（BunanSia）的邀請待接受。`main` 不設分支保護（D015），合併前務必有一位其他協作者 review。

## 待決定
- M1 前：isa.md ISA-2～ISA-4 / ISA-6～ISA-7、ISA-5 的 config 格式；config.md CFG-3 的 `system.max_cycles`、CFG-4 其餘規則、CFG-5。
- M3 前：metrics.md 其餘項目（MET-2～MET-7，M3.5）；platform.md PF-8。
- M5 前：platform.md PF-1b（mark 標記的 ecall 編號）、PF-3、PF-4（lock / barrier 寫法）。
- 4 核時的畫面版面——M4 前決定。
- 各項目的負責人與預計完成日——分工會議後填入 PLAN §6.1。

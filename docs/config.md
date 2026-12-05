# Config 參考

> **狀態：骨架**——「待決定」項目討論中。定案後把該項改寫成規格；有取捨的另記 DECISIONS。
> **讀者：** 寫 `config.py` 的人、寫情境 `config.yaml` 的人、寫 `experiments/*/run.py` 的人。
> **上層文件：** PLAN §2.4。
> 新增或修改 config 欄位，要在同一個 PR 更新本文件的欄位表。

---

## 1. 欄位表（目前已知；預設值皆為暫定）

| 欄位 | 型別 / 單位 | 預設 | 驗證 | 說明 |
|---|---|---|---|---|
| `system.num_cores` | 整數 | 1 | ~~1–8~~ 1–256（D021） | 預設單核；UI 最多顯示 4 核；5–256 核只用於 headless |
| `system.protocol` | 字串 | `MSI`（暫定，D057） | `MSI` / `MESI` / `MOESI` | MESI 完成（M5.3）前預設 MSI；選 MESI / MOESI 時 `System` 報「尚未實作」 |
| `system.check_invariants` | 布林 | `true` | | 實驗時可關閉以加速 |
| `system.seed` | 整數 | 0 | ≥ 0 | 模擬器所有隨機選擇的種子；目前只用於 `bus.latency_jitter`（D043） |
| `imem.size` | bytes | 16KiB | 2 的冪；放得下 `.text` | |
| `dmem.size` | bytes | 64KiB | 2 的冪；放得下資料段 + 所有 stack | main memory |
| `dmem.latency` | cycles | 20 | ≥ 1 | DMEM 讀取或寫回 |
| `dmem.stack_size` | bytes | 1KiB | `line_size` 的倍數 | 每核 |
| `l1d.size` | bytes | 1KiB | 2 的冪；≥ `line_size × assoc` | 每核 |
| `l1d.line_size` | bytes | 16 | 2 的冪；≥ 4（D044，CFG-4） | |
| `l1d.assoc` | 整數 | 2 | 2 的冪 | 1 = direct-mapped |
| `bus.c2c_latency` | cycles | 5 | ≥ 1 | cache-to-cache 傳輸（cache_and_bus.md §3.4）；原 `l1d.c2c_latency`，已移到 `bus`（D036），YAML 再寫 `l1d.c2c_latency` 會報「不認得的欄位」 |
| `bus.upgrade_latency` | cycles | 1 | ≥ 1 | `BusUpgr` 的延遲（cache_and_bus.md §3.4，D036） |
| `bus.latency_jitter` | cycles | 0 | ≥ 0 | 每筆匯流排交易額外等待 `0..N` cycles，由 `system.seed` 決定；0 = 關閉（D043）。目前加在 DMEM 交易上，接 cache 後見 cache_and_bus.md §3.4 |

### 指令 cycle 設定（格式待定）
- 依 ISA-5 / D028，每條指令有各自的基本執行 cycle 設定；目前暫定的 stub config 對每條指令都提供 1 cycle。
- 正式欄位名稱、資料結構、序列化與驗證規則尚未定義，因此暫不加入上方 YAML 欄位表，也不提供可載入的 YAML 範例。
- `config.py` 已提供 `STUB_INSTRUCTION_CYCLES`，涵蓋 48 條非 atomic 指令且各為 1（含 EBREAK 預留值，其執行行為待 ISA-6）；Hart 複製成自己的 `instruction_cycles`，目前只在 Python 層使用。每次開始指令時驗證其值為正整數，不增加 YAML 欄位。
- 基本執行 cycle 與額外等待分開計算。System / Hart 已接入 stub；DMEM 交易使用既有 `dmem.latency`，IMEM / Decode 無額外延遲。Bus 暫時只轉送；除 `bus.latency_jitter` 抽出的額外 cycles（D043）外不加延遲；cache / round-robin 尚未實作（D032）。

## 2. 已定案與待決定

### CFG-1 大小的寫法
- **規格：** YAML 中的大小一律使用字串，不接受裸整數。接受以下兩種格式：
  - 二進位單位：正整數後接 `KiB` 或 `MiB`，例如 `"1KiB"`、`"16KiB"`、`"1MiB"`。
  - 2 的冪：`"2^x"`，其中 `x` 是非負十進位整數，結果以 bytes 計算；例如 `"2^4"` = 16 bytes、`"2^10"` = 1 KiB。
- 格式區分大小寫且不得包含空白。不接受 `B`、`KB`、`MB`、`k`、裸整數或其他算式；解析後仍須通過各欄位的驗證規則。
- **狀態：** 定案（D019）

### CFG-2 預設值與情境 config 的合併
- **規格：** 預設值定義在 `config.py` 的 dataclass。情境 `config.yaml` 只寫需要修改的欄位；載入時依 section 逐欄覆蓋，未提供的欄位保留 dataclass 預設值。
- 不認得的 section 或欄位一律報錯，以便抓出拼字錯誤；合併完成後再執行型別與欄位間的驗證。
- 實驗腳本載入完整 config 後，使用 `dataclasses.replace()` 修改參數；不提供命令列覆寫語法。
- **狀態：** 定案（D020）

### CFG-3 需要新增的欄位
- **已定案（D036）：** 新增 `bus` section，放匯流排傳輸的延遲：
  - `bus.c2c_latency`：由 `l1d.c2c_latency` 移過來，它描述的是匯流排傳輸，不是 cache 本身。
  - `bus.upgrade_latency`（預設 1）：`BusUpgr` 的延遲（cache_and_bus.md §3.4）。
  - `dmem.latency` 留在 `dmem`。`config.py` 已實作（M4.6）；Bus 在 M4.1 接 cache 時才開始使用這兩個延遲。
- **已定案（D043）：** `system.seed`、`bus.latency_jitter`（皆預設 0），`config.py` 已實作。
- **其餘建議待決定：**
  - `system.max_cycles`（預設例如 1,000,000）：超過即視為 deadlock 停止（platform.md PF-2）。
- **狀態：** 部分定案：`bus` section 已採用（D036）；`system.max_cycles` 仍待決定。

### CFG-4 驗證規則補完
- **已定案（D025）：** 載入 ELF 前檢查所有 Hart 預留的 stack，與 ELF 資料段不得重疊；不符合就報 `ValueError`，不寫入任何 segment。
  - `stack_bytes = num_cores × stack_size` 不得超過 `dmem.size`。
  - `stack_bottom = DMEM_BASE + dmem.size − stack_bytes`；每個非空 DMEM segment 的 `p_vaddr + p_memsz` 必須 ≤ `stack_bottom`，相等允許。
  - 計入 `.bss`、唯讀資料與位址空洞，不能只加總 `p_filesz`。這是初始配置檢查，不是執行時的 stack overflow 偵測。
- **已定案（D044）：** `l1d.line_size` 必須 ≥ 4（至少一個 word）；小於 4 時 `CacheConfig.validate()` 報 `ValueError`。單次存取不得跨越 line（architecture.md §2 Cache），line 小於 4 bytes 時對齊的 `LW` / `SW` 也無法執行。
- **其餘建議待決定：**
  - `line_size` > 64 時發出**警告**：D014 的 padding 是 64 bytes，超過後 S2 / RQ1 的 padding 失效。
  - `bus.c2c_latency` > `dmem.latency` 時發出警告（不合理但不禁止，留給敏感度測試）。
- **狀態：** 部分定案：stack / ELF 重疊檢查已採用（D025）、`line_size` ≥ 4（D044）；line size 與 latency 的警告規則仍待決定。

### CFG-5 config 與實驗結果的綁定
- **規格：** 實驗記錄**合併預設值後的完整 config**（不是只記情境檔）：攤平成 `runs.csv` 的欄位，每次執行一列，不另存 config 檔。格式見 metrics.md MET-6。
- **狀態：** 定案（D049）

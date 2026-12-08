# Config 參考

> **狀態：定案（M0.8，D059）**——以 M1.1 的 `config.py` 實作為準。之後新增或修改欄位，照下方規則在同一個 PR 更新，有取捨的另記 DECISIONS。
> **讀者：** 寫 `config.py` 的人、寫情境 `config.yaml` 的人、寫 `experiments/*/run.py` 的人。
> **上層文件：** PLAN §2.4。
> 新增或修改 config 欄位，要在同一個 PR 更新本文件的欄位表。

---

## 1. 欄位表（規格）

預設值定義在 `config.py` 的 dataclass，與下表一致。

| 欄位 | 型別 / 單位 | 預設 | 驗證 | 說明 |
|---|---|---|---|---|
| `system.num_cores` | 整數 | 1 | ~~1–8~~ 1–256（D021） | 預設單核；UI 最多顯示 4 核；5–256 核只用於 headless |
| `system.protocol` | 字串 | `MSI`（暫定，D057） | `MSI` / `MESI` / `MOESI` | MESI 已實作（M5.3），預設何時改回 MESI 見 STATUS；cache 模式選 MOESI 時 `System` 報「尚未實作」（M5.4） |
| `system.check_invariants` | 布林 | `true` | 必須是 `true` / `false`（不接受 `0` / `1`） | 實驗時可關閉以加速 |
| `system.seed` | 整數 | 0 | ≥ 0 | 模擬器所有隨機選擇的種子；目前只用於 `bus.latency_jitter`（D043） |
| `system.max_cycles` | 整數 / cycles 或 `null` | `null` | `null` 或 ≥ 1 的整數 | `null`（Python None）不設上限；達指定上限仍有 Hart 未 exit 時拋 TimeoutError（D061） |
| `imem.size` | bytes | 16KiB | 2 的冪；放得下 `.text`（載入 ELF 時檢查） | |
| `dmem.size` | bytes | 64KiB | 2 的冪；放得下資料段 + 所有 stack（載入 ELF 時檢查，CFG-4） | main memory |
| `dmem.latency` | cycles | 20 | ≥ 1 | DMEM 讀取或寫回；golden model（無 cache）不計時間、不使用（D062） |
| `dmem.stack_size` | bytes | 1KiB | ≥ 1；`l1d.line_size` 的倍數 | 每核；倍數規則避免不同核的 stack 共用一條 line |
| `l1d.size` | bytes | 1KiB | 2 的冪；≥ `line_size × assoc` | 每核 |
| `l1d.line_size` | bytes | 16 | 2 的冪；≥ 4（D044，CFG-4） | |
| `l1d.assoc` | 整數 | 2 | ≥ 1；2 的冪 | 1 = direct-mapped |
| `bus.c2c_latency` | cycles | 5 | ≥ 1 | cache-to-cache 傳輸（cache_and_bus.md §3.4）；原 `l1d.c2c_latency`，已移到 `bus`（D036），YAML 再寫 `l1d.c2c_latency` 會報「不認得的欄位」 |
| `bus.upgrade_latency` | cycles | 1 | ≥ 1 | `BusUpgr` 的延遲（cache_and_bus.md §3.4，D036） |
| `bus.latency_jitter` | cycles | 0 | ≥ 0 | 每筆匯流排交易額外等待 `0..N` cycles，由 `system.seed` 決定；0 = 關閉（D043）。每次匯流排選中加一次，見 cache_and_bus.md §3.4；golden model 不使用（D062） |

**共通的型別規則**（所有欄位）：
- 整數欄位只接受 YAML 整數；`true` / `false`、小數、字串都報 `TypeError`。
- 大小欄位只接受 CFG-1 的字串寫法。
- YAML 的根與每個 section 都必須是 mapping，否則報 `TypeError`。
- 數值超出範圍報 `ValueError`。

### 指令 cycle 設定（不屬本文件）
- 每條指令的基本執行 cycle 數屬 isa.md ISA-5（D028）。YAML 格式尚未定義，歸 M0.7 處理（D059），本文件不列欄位。
- 目前只有 Python 層的 `STUB_INSTRUCTION_CYCLES`（48 條非 atomic 指令各為 1），Hart 複製成自己的 `instruction_cycles`；每次開始指令時驗證其值為正整數。

## 2. 各項規格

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

### CFG-3 欄位的增減
- **`bus` section（D036）：** 放匯流排傳輸的延遲。`bus.c2c_latency` 由 `l1d.c2c_latency` 移過來（它描述的是匯流排傳輸，不是 cache 本身），新增 `bus.upgrade_latency`；`dmem.latency` 留在 `dmem`。
- **`system.seed`、`bus.latency_jitter`（D043）。**
- **取代的舊規則（D059）：** ~~不提供 `system.max_cycles`；上限放 config 或函式參數待實作時再定。~~
- **新規格（D061）：** 上限放 config 的 `system.max_cycles`，預設 `null`（Python `None`），代表不設上限；啟用時填正整數，不使用浮點 `inf`。以 `System.cycle` 計算整次執行，分段呼叫 `run(steps)` 不重置上限；`step()` 也受限制。最後允許的 cycle 若全部 Hart exit，正常結束；否則立即拋 `TimeoutError`，不執行下一 cycle。這是 timeout，不證明 deadlock。
- `--steps` / `run(steps)` 仍是本次執行的步數預算：未達全域上限時，用完只暫停；不另外提供函式的 max_cycles 參數。
- **狀態：** 定案（D036、D043、D059、D061）

### CFG-4 驗證規則補完
- **已定案（D025）：** 載入 ELF 前檢查所有 Hart 預留的 stack，與 ELF 資料段不得重疊；不符合就報 `ValueError`，不寫入任何 segment。
  - `stack_bytes = num_cores × stack_size` 不得超過 `dmem.size`。
  - `stack_bottom = DMEM_BASE + dmem.size − stack_bytes`；每個非空 DMEM segment 的 `p_vaddr + p_memsz` 必須 ≤ `stack_bottom`，相等允許。
  - 計入 `.bss`、唯讀資料與位址空洞，不能只加總 `p_filesz`。這是初始配置檢查，不是執行時的 stack overflow 偵測。
- **已定案（D044）：** `l1d.line_size` 必須 ≥ 4（至少一個 word）；小於 4 時 `CacheConfig.validate()` 報 `ValueError`。單次存取不得跨越 line（architecture.md §2 Cache），line 小於 4 bytes 時對齊的 `LW` / `SW` 也無法執行。
- **不發出警告（D059）：** 合法但可疑的設定（例：`l1d.line_size` > 64，或 `bus.c2c_latency` > `dmem.latency`）照常執行，不印警告。相關限制寫在用到它的地方：S2 的 GUIDE 與 RQ1 的 README 要寫明 padding 是 64 bytes（D014），line size 只掃 16 / 32 / 64。
- **狀態：** 定案（D025、D044、D059）

### CFG-5 config 與實驗結果的綁定
- **規格：** 實驗記錄**合併預設值後的完整 config**（不是只記情境檔）：攤平成 `runs.csv` 的欄位，每次執行一列，不另存 config 檔。格式見 metrics.md MET-6。
- **狀態：** 定案（D049）

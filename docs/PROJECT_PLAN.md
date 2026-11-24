# 專案計劃：RISC-V 多核心 L1 Cache Coherence 模擬器（rvcoh）

> 本文件是專案的「藍圖」，不常變動。目前做到哪裡、下一步是什麼，請看 [STATUS.md](STATUS.md)。
> 設計決策的理由記在 [DECISIONS.md](DECISIONS.md)。

---

## 1. 目標與研究問題

### 1.1 目標
用 Python 寫一個**多核心 RISC-V 指令集模擬器**，每顆核心有自己的 **private L1 data cache**，透過**共享匯流排（snooping bus）**維持一致性，用來：

1. 實際跑 RISC-V 組合語言程式（不是只餵 address trace），觀察程式行為如何造成 coherence 流量。
2. 比較不同 coherence protocol（MSI / MESI / MOESI）的行為與成本。
3. 最後提供**視覺化介面**，可以逐 cycle 回放每顆核心的 cache line 狀態與匯流排交易。

### 1.2 研究問題（Research Questions）
| 編號 | 問題 | 主要變因 | 觀察指標 |
|---|---|---|---|
| RQ1 | False sharing 對效能的影響有多大？ | cache line 大小、資料擺放（padding 與否） | coherence miss、invalidation 數、總 cycle |
| RQ2 | MSI → MESI → MOESI 各省下了什麼？ | protocol | 匯流排交易數（BusRd/BusRdX/BusUpgr）、write-back 數、cache-to-cache 傳輸 |
| RQ3 | 不同 lock 實作的 coherence 成本？ | LR/SC spin、test-and-set、test-and-test-and-set | lock 取得延遲、匯流排流量 |
| RQ4 | 核心數增加時 coherence 流量如何成長？ | 核心數 2/4/8 | 每指令匯流排交易數、匯流排使用率 |
| RQ5 | L1 容量改變時，miss 組成如何變化？ | L1 大小（如 1/2/4/8/16 KiB）、associativity | capacity/conflict miss vs. coherence miss 的比例、總 cycle |

### 1.3 範圍（Scope）
**做：**
- RV32I 基本整數指令 + **A extension**（LR.W / SC.W / AMO*.W）+ FENCE（視為 no-op 或 drain，見 DECISIONS）
- 自寫的簡易組譯器（支援本專案用到的子集與 label、常用 pseudo-instruction），`.text` 進指令記憶體、`.data` 進資料記憶體
- **哈佛架構：指令記憶體（IMEM）與資料記憶體（DMEM，即 main memory）分開**，各自獨立定址、大小各自可設定（見 §2.4）
- 每核心 private L1 D-cache：**容量**、line size、associativity 皆為 config 變數；LRU；write-back + write-allocate
- Snooping bus + MSI / MESI / MOESI
- Coherence invariant checker（每 cycle 檢查 SWMR、data-value invariant）
- 事件 trace（JSONL）、統計（CSV）、圖表、視覺化回放介面

**不做（至少在主線不做）：**
- I-cache coherence、L2/L3、TLB/虛擬記憶體、特權模式、中斷
- Out-of-order、store buffer、弱記憶體模型（主線假設 **in-order、blocking cache → sequential consistency**）
- 精確 cycle-accurate 到 RTL 等級的時序

**延伸（有時間才做）：** directory-based protocol、store buffer + 記憶體一致性實驗、載入 GCC 編譯出的 ELF、L2 共享 cache。

---

## 2. 系統架構

```
                 ┌──────────────────────────────────────────┐
                 │  Instruction Memory (IMEM, 唯讀, imem_size) │   ← .text
                 └───────┬──────────────┬──────────────┬────┘
                   fetch │        fetch │        fetch │      （不經過 cache、不參與 coherence）
                 ┌───────┴──┐   ┌───────┴──┐        ┌──┴───────┐
                 │  Core 0  │   │  Core 1  │  ...   │  Core N  │   (RV32IA hart, in-order)
                 └────┬─────┘   └────┬─────┘        └────┬─────┘
                load/ │store         │                   │
                 ┌────┴─────┐   ┌────┴─────┐        ┌────┴─────┐
                 │ L1 D$ 0  │   │ L1 D$ 1  │        │ L1 D$ N  │   (l1_size 可變；cache controller + protocol FSM)
                 └────┬─────┘   └────┬─────┘        └────┬─────┘
        ══════════════╧══════════════╧═══════════════════╧════════  Snooping Bus（atomic, round-robin 仲裁）
                                          │
                              ┌───────────┴────────────┐
                              │ Data Memory / Main Memory │   ← .data（dmem_size 可變）
                              └────────────────────────┘

  旁路：TraceWriter（事件）、Stats（計數）、InvariantChecker（每 cycle 驗證）
```

### 2.1 關鍵設計原則
1. **模擬核心與視覺化完全分離**：`src/rvcoh` 不得 import `viz/`。模擬器只輸出 trace 檔與統計檔；視覺化只讀這些檔。這樣 UI 換技術也不用動模擬器。
2. **Protocol 是可插拔的**：所有 protocol 實作同一個介面（`coherence/base.py`），由狀態轉移表驅動，cache 本身不寫死任何狀態名稱。
3. **可重現**：同一個 config + 程式 + seed 一定得到同一個 trace。
4. **正確性優先於速度**：每個 protocol 都要通過 invariant checker 與「無 cache 的 golden model」比對（最終記憶體內容必須一致）。

### 2.2 時序模型（簡化版）
- 每 cycle 每顆核心最多執行一條指令；cache hit = 1 cycle。
- Miss 時核心 stall，向匯流排請求；匯流排一次服務一個交易（atomic bus），round-robin 仲裁。
- 延遲參數（hit、memory、cache-to-cache）寫在 config，不寫死在程式。

### 2.3 Trace 事件格式（JSONL，schema 有版本號）
第一行是 header：`{"schema": 1, "config": {...}, "program": "...", "seed": 0}`
之後每行一個事件，例如：
```json
{"cyc": 120, "core": 1, "ev": "access", "op": "W", "addr": "0x1004", "hit": false}
{"cyc": 120, "core": 1, "ev": "bus",    "tx": "BusRdX", "line": "0x1000"}
{"cyc": 121, "core": 0, "ev": "state",  "line": "0x1000", "from": "M", "to": "I", "cause": "snoop BusRdX"}
```
Schema 的正式定義與變更規則寫在 `docs/architecture.md`。

### 2.4 記憶體組織與可變參數
**哈佛架構（見 DECISIONS D004）：**
- **IMEM（指令記憶體）**：所有核心共用、唯讀、只放 `.text`。PC 只能定址 IMEM；fetch 固定延遲（`imem_latency`），不經 cache、不產生匯流排交易，所以不會干擾 coherence 統計。
- **DMEM（資料記憶體 = main memory）**：只放 `.data`/`.bss`/stack。load/store/LR/SC/AMO 只能定址 DMEM，一律經過該核心的 L1 D-cache。
- 兩者是**各自獨立的位址空間**，都從 `0x0` 開始。load/store 不能讀到指令、程式也不能改寫自己（無 self-modifying code）。
- 越界存取（PC ≥ imem_size、資料位址 ≥ dmem_size）→ 模擬器丟出明確錯誤並停止，回報 core、PC、位址。

**可變參數（全部在 `configs/*.yaml`，不寫死）：**
```yaml
system:
  num_cores: 4
imem:
  size: 16KiB            # 指令記憶體大小
  latency: 1
dmem:                    # = main memory
  size: 64KiB            # 資料記憶體大小
  latency: 100           # miss 到記憶體的延遲（cycle）
l1d:
  size: 4KiB             # L1 容量（每核心）
  line_size: 32          # bytes
  assoc: 2               # 1 = direct-mapped
  hit_latency: 1
  c2c_latency: 20        # cache-to-cache 傳輸延遲
coherence:
  protocol: MESI         # MSI | MESI | MOESI
```
大小欄位接受整數（bytes）或 `B/KiB/MiB` 字串。`sim/config.py` 載入時驗證：
- `l1d.size`、`line_size`、`assoc` 皆為 2 的冪，且 `size % (line_size × assoc) == 0`（算出 set 數）
- `dmem.size` 是 `line_size` 的倍數；`imem.size`、`dmem.size` 是 4 的倍數
- 程式的 `.text` 放得進 IMEM、`.data` + stack 放得進 DMEM，否則載入時報錯
- `l1d.size > dmem.size` 合法但會發出警告（整個 DMEM 都放得進 cache）

**Stack 配置：** 每個核心的 stack 從 DMEM 尾端往下切，每核一段（`stack_size_per_core` 也在 config）；`sp` 由模擬器初始化。

### 2.5 Miss 分類
每個 miss 標記為 `cold` / `capacity` / `conflict` / `coherence`（再細分 true sharing / false sharing），這是 RQ1 的核心資料。

---

## 3. 專案資料夾地圖

```
FP/
├── CLAUDE.md                    # AI 每次新對話自動載入的規則（保持精簡）
├── README.md                    # 給人看：安裝、執行、範例指令
├── pyproject.toml               # 套件設定、依賴、pytest 設定
├── .gitignore
├── .claude/
│   └── settings.json            # AI 讀取限制（硬性 deny 大型產出）
│
├── docs/
│   ├── PROJECT_PLAN.md          # 本文件：藍圖、範圍、里程碑
│   ├── STATUS.md                # 目前進度 + 下一步（AI 每次必讀，≤ 60 行）
│   ├── DECISIONS.md             # 設計決策紀錄（只追加，不改舊條目）
│   ├── architecture.md          # 模組介面、資料流、trace schema 正式定義
│   ├── protocols/
│   │   ├── msi.md               # 狀態轉移表（processor 事件 × snoop 事件）
│   │   ├── mesi.md
│   │   └── moesi.md
│   ├── report/                  # 期末報告草稿、圖表引用
│   └── references/              # 論文 PDF、RISC-V spec（AI 預設不讀）
│
├── src/rvcoh/
│   ├── __init__.py
│   ├── cli.py                   # `python -m rvcoh run ...` 入口
│   ├── isa/
│   │   ├── instructions.py      # 指令定義表（opcode/funct/格式）
│   │   ├── decoder.py           # 32-bit word → Instruction
│   │   └── assembler.py         # .s → (text image, data image)，兩段分開輸出
│   ├── core/
│   │   ├── hart.py              # 單一核心：fetch/decode/execute，stall 狀態
│   │   └── regfile.py
│   ├── memory/
│   │   ├── instruction_memory.py  # IMEM：唯讀、大小可變、只供 fetch
│   │   ├── data_memory.py       # DMEM（main memory）：大小可變、以 line 為單位供 bus 存取
│   │   ├── cache.py             # set/way/LRU、line 資料（容量由 config 決定）；不含 protocol 邏輯
│   │   └── bus.py               # 仲裁、廣播 snoop、交易計數
│   ├── coherence/
│   │   ├── base.py              # Protocol 介面 + 共用型別（BusTx、State）
│   │   ├── msi.py
│   │   ├── mesi.py
│   │   └── moesi.py
│   └── sim/
│       ├── config.py            # 讀 configs/*.yaml → dataclass
│       ├── system.py            # 組裝 N 核 + cache + bus + memory
│       ├── scheduler.py         # 主迴圈（cycle 推進）
│       ├── trace.py             # TraceWriter（JSONL）
│       ├── stats.py             # 計數器、miss 分類、輸出 CSV
│       └── checker.py           # Invariant checker、golden model 比對
│
├── programs/                    # RISC-V 組合語言測試/實驗程式
│   ├── basic/                   # 單核功能測試用
│   └── workloads/
│       ├── false_sharing.s
│       ├── true_sharing_counter.s
│       ├── spinlock_lrsc.s
│       ├── spinlock_ttas.s
│       └── producer_consumer.s
│
├── configs/                     # 實驗設定（YAML）
│   ├── default.yaml             # 欄位見 §2.4
│   └── sweeps/                  # 參數掃描用（如 l1d.size、dmem.size、line_size）
│
├── tests/
│   ├── unit/                    # 每個模組對應一個 test_*.py
│   └── integration/             # 多核 + protocol 端到端、golden model 比對
│
├── experiments/                 # 每個實驗一個資料夾，對應一個 RQ
│   └── exp01_false_sharing/
│       ├── README.md            # 實驗目的、變因、怎麼跑、結論
│       └── run.py               # 跑 sweep → 寫到 results/
│
├── tools/                       # 輔助腳本（例如 trace_summary.py：摘要大型 trace）
│
├── results/                     # 全部是產出物，gitignore
│   ├── raw/                     # *.jsonl trace（可能很大，AI 不直接讀）
│   ├── summary/                 # *.csv 統計
│   └── figures/                 # *.png / *.svg
│
├── viz/                         # 視覺化介面（只讀 results/，不 import 模擬器內部）
│   ├── app.py
│   └── components/
│
└── notebooks/                   # 個人探索用（AI 預設不讀）
```

---

## 4. 技術選擇

| 項目 | 選擇 | 理由 |
|---|---|---|
| Python | 3.11+ | dataclass、match 語法、效能較好 |
| 測試 | pytest | 標準 |
| 設定檔 | YAML（PyYAML） | 實驗參數好讀好改 |
| 程式碼品質 | ruff（lint + format） | 一個工具搞定 |
| 圖表 | matplotlib | 報告用靜態圖 |
| 視覺化介面 | Streamlit（MVP） | 純 Python、快速；因為只讀 trace 檔，日後要換成 HTML/JS 或其他框架不影響模擬器 |
| RISC-V 程式來源 | 自寫組譯器（主線）；ELF 載入（延伸） | Windows 上裝 GCC toolchain 麻煩，且實驗程式都很小 |

---

## 5. 里程碑

每個里程碑都要符合「完成定義」：**有測試、測試全過、STATUS.md 已更新**。

| 里程碑 | 內容 | 完成條件 |
|---|---|---|
| **M0 骨架** | pyproject、資料夾、pytest、ruff、CLI 空殼、git init | `pytest` 可跑、`python -m rvcoh --help` 可用 |
| **M1 單核 ISS** | RV32I decoder/執行、組譯器（text/data 分段）、**IMEM/DMEM 分離**（尚無 cache）、config 載入與驗證（含 imem/dmem 大小） | `programs/basic/` 全部跑出正確結果；每類指令都有單元測試；越界存取與放不下的程式會正確報錯 |
| **M2 單核 + L1** | cache.py（set/way/LRU/write-back，**容量/line/assoc 由 config 決定**）、stats、miss 分類（cold/capacity/conflict） | 與無 cache 版本結果一致；hit/miss 數與手算一致；同一程式在多種 l1d.size 下都正確 |
| **M3 多核 + MSI** | system/scheduler/bus、MSI、trace、invariant checker | 多核 workload 的最終記憶體與 golden model 一致；checker 全程無違規 |
| **M4 A 擴充 + MESI/MOESI** | LR/SC、AMO、FENCE；MESI、MOESI；所有 workload | 三種 protocol 都通過 M3 的同一套整合測試 |
| **M5 實驗** | experiments/exp01–05 對應 RQ1–RQ5，輸出 CSV + 圖 | 每個實驗 README 寫有結論；圖可重現 |
| **M6 視覺化** | trace 回放：各核 cache 表格（狀態上色）、匯流排時間軸、逐 cycle 前進/後退、統計圖 | 能載入任一 trace 並回放；大 trace（>10 萬事件）不卡死 |
| **M7 延伸（選做）** | directory protocol / store buffer / ELF 載入 | 視時間決定 |

**建議順序的理由：** M1–M2 先在單核把 ISA 與 cache 做對，M3 才引入 coherence；否則 bug 會分不清是 ISA、cache 還是 protocol 的問題。

---

## 6. 驗證策略

1. **單元測試**：每條指令、cache 的 set/way 對應、LRU、每個 protocol 的每一列狀態轉移、config 驗證（各種不合法的 l1d/imem/dmem 大小組合要被拒絕）。
   - cache 與記憶體測試用 `pytest.mark.parametrize` 跑多組 `l1d.size` / `dmem.size`，確保沒有偷偷寫死大小。
   - IMEM/DMEM 隔離測試：load 一個 `.text` 標籤的位址不能讀到指令、store 不能改到指令。
2. **Protocol 轉移表測試**：`docs/protocols/*.md` 的表格與程式中的轉移表一對一對應，測試逐列檢查。
3. **Invariant checker**（每 cycle）：
   - SWMR：任一 line 同時最多一個 M（或 E），有 M/E 時其他核必為 I。
   - Data-value：讀到的值 = 最後一次寫入的值。
4. **Golden model**：同一程式在「無 cache 單一共享記憶體」模式下執行，最終記憶體與暫存器需一致（在確定性排程下）。
5. **Regression**：每個 workload 的關鍵統計數存成 snapshot，改程式後比對，避免無意間改變行為。

---

## 7. 風險與對策

| 風險 | 對策 |
|---|---|
| 組譯器範圍蔓延 | 只支援 `programs/` 實際用到的指令與 pseudo；需要新的才加 |
| Python 太慢、trace 太大 | 事件可依類型開關；workload 迭代數可調；先求正確再求快 |
| Protocol 有 race/邊界情況 bug | atomic bus 簡化模型 + 每 cycle invariant checker |
| AI 協作時上下文爆掉、讀到大檔 | 見 CLAUDE.md 讀取規則與 `.claude/settings.json` deny 清單 |
| 視覺化拖垮進度 | M6 放最後；M5 先用 matplotlib 產出報告所需的圖 |

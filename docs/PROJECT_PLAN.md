# 專案計劃：RISC-V 多核心 L1 Cache Coherence 教學模擬器（rvcoh）

> 本文件是專案的「藍圖」，不常變動；唯一經常更新的是 **§0 協作者名單** 與 **§6.1 進度追蹤表**（每個項目開工與完成時都要填，規則見 AGENTS.md）。
> 目前做到哪裡、下一步是什麼，請看 [STATUS.md](STATUS.md)。
> 設計決策的理由記在 [DECISIONS.md](DECISIONS.md)。

---

## 0. 協作者
| 名稱 | GitHub 帳號 | git 名稱（commit 作者） | 主要負責範圍 | 加入日期 |
|---|---|---|---|---|
| 謝旻晏 | BunanSia | （待填） | （待填） | 2026-11-24 |
| 楊凱鈞 | jackson8994 | JacksonYang | （待填） | 2026-11-24 |
| 張毓倫 | chullukechul | （待填） | （待填） | 2026-11-24 |
| 吳宗喬 | wdfw | wdfw | RISC-V Emulator | 2026-11-24 |

新成員加入時在此加一列。DECISIONS 的「提出者」與追蹤表可能出現 git 名稱，以本表對照。各工作項目的負責人與協作者記在 §6.1 進度追蹤表。

---

## 1. 目標

### 1.1 一句話
做一個**給大學生看的 cache coherence 教學 demo**：多顆 RISC-V 核心跑 C 程式，用 pygame 畫面逐 cycle 顯示每顆核心的 L1 cache 狀態、匯流排上的訊息，讓學生「看見」MSI / MESI / MOESI 在做什麼。

同一個模擬器也用來做**模擬器驗證**（§1.4，D072）：以無畫面批次執行，證明模擬器正確（正確性驗證），並確認 RQ1、RQ2、RQ5 的量測趨勢與教科書的預測方向一致（趨勢驗證），產出 CSV 與圖表。教學情境負責「看見現象」，驗證負責「證明畫面上看到的現象可信」，兩者共用同一組 C 程式。

### 1.2 設計哲學：以 CHIP-8 模擬器為範本，但複雜一級
典型的 CHIP-8 模擬器是一個 class、一個 `memory = [0] * 4096`、一個 `cycle()` 裡用 `if/elif` 解碼，pygame 畫畫面，300–500 行，學生一個下午讀得完。本專案保留這種**直白、可逐行講解**的風格，只是內容更多：

| | CHIP-8 | rvcoh |
|---|---|---|
| 核心數 | 1 | ~~1–8~~ 1–256（可設定；UI 最多顯示 4 核，5–256 核只用於 headless 實驗；D021） |
| 指令 | 35 條自訂指令 | RV32IM（48 條真實 RISC-V 指令，清單見 `isa.md`）；A 擴充（11 條）為選做（D072） |
| 記憶體 | 一塊 4 KiB | IMEM + DMEM（大小可設定）+ 每核 L1 D-cache（大小可設定） |
| 程式來源 | ROM 檔 | C 程式 → GCC → ELF |
| 新概念 | — | 匯流排、snooping、coherence 狀態機、atomic 指令 |
| 畫面 | 64×32 像素 | 各核暫存器 / 反組譯 / cache 表格（狀態上色）/ 匯流排訊息 / 記憶體 |
| 程式碼規模目標 | ~500 行 | 模擬器 ~2500 行 + UI ~1000 行，**單檔 ≤ 400 行** |

**取捨原則：好讀 > 真實 > 速度。** 遇到「更真實但更難懂」的選擇，預設選好懂的，並在文件裡說明真實硬體的差異。

### 1.3 教學情境（每個情境 = 一支 C 程式 + 一份 config + 一份觀察指南）
| # | 情境 | 學生要看到的現象 |
|---|---|---|
| S1 | MSI 基本：兩核讀同一變數、其中一核寫入 | I→S、S→M、另一核被 invalidate |
| S2 | False sharing vs. padding | 兩核各寫自己的變數，但同一條 line 來回 ping-pong；加 padding 後消失 |
| S3（選做，D072） | Spinlock：test-and-set vs. test-and-test-and-set | TAS 每次自旋都產生 BusRdX；TTAS 在 S 狀態本地自旋。需要 A 擴充 |
| S4 | MSI vs. MESI | 私有資料「先讀後寫」：MESI 的 E 狀態省下一次 BusUpgr |
| S5 | MESI vs. MOESI | 生產者寫、消費者讀：MOESI 的 O 狀態免寫回記憶體 |
| S6 | L1 容量 | 同一程式在不同 `l1d.size` 下，capacity miss 與 coherence miss 的變化 |

### 1.4 模擬器驗證（原「研究問題」，D072）
驗證不是要產生新的架構知識，而是回答一個問題：**這個模擬器算出來的結果能不能信？** 分成兩部分。

**A. 正確性驗證（VAL，D076）**

光說「checker 零違規」不夠：還要證明 checker 真的抓得到錯，而且測試真的跑到了各種情況。所以正確性驗證分四層，每一層回答一個問題：

| 層次 | 要回答的問題 | 驗證項目 |
|---|---|---|
| 1. 判斷依據可信 | 有快取與無快取的結果是否一致？checker 能否抓到植入的錯誤？ | VAL-1、VAL-6 |
| 2. 實作符合規格 | 程式和規格文件一致嗎？ | VAL-3、VAL-4、VAL-5 |
| 3. 測得夠深 | 少見的競爭情況有跑到嗎？ | VAL-7 |
| 4. 報告用的執行沒有出錯 | demo 與 RQ 實際跑的程式有沒有違規？ | VAL-2 |

| 編號 | 驗證什麼 | 怎麼驗證 | 已有的基礎 |
|---|---|---|---|
| VAL-1 | 有 cache 與無 cache 的結果一致 | 適用 golden model 的程式（§7 第 5 點）在兩種模式下最終 DMEM 相同 | `use_cache=False`（D062）、整合測試 |
| VAL-2 | 報告用的程式從不違反 coherence invariant | 每支 C 程式（情境、workload）× 每種 protocol × 多組 cache 參數（`l1d.size`、line size、assoc），checker 零違規 | `checker.py`（§7 第 4 點） |
| VAL-3 | protocol 實作與規格一致 | 轉移表逐列對照 `docs/protocols/<p>.md` | `test_msi.py`、`test_mesi.py`（D054） |
| VAL-4 | miss 分類正確 | 手工構造的存取序列與手算一致 | `test_miss_classifier.py` |
| VAL-5 | 統計數字自洽 | `Stats.check_consistency()` 的交叉檢查全部成立 | metrics.md §3 |
| VAL-6 | checker 抓得到錯 | 在測試中故意植入錯誤，每一個都必須被 checker 抓到：(a) 竄改 load 讀到的資料；(b) 植入 protocol bug（測試用的 protocol 類別，例如 `S` 收到 `BusUpgr` 不 invalidate、`M` 收到 `BusRd` 不降級、evict dirty line 不寫回） | (a) `test_system_monitoring.py`；(b) #40 |
| VAL-7 | 高競爭下也不違規，且轉移表的可達列都有覆蓋 | 4 核隨機、混合寬度（byte / half / word）的 load / store 集中存取少數共享 line，搭配很小的 L1、開啟匯流排抖動、跑多個 seed，checker 零違規；記錄 `docs/protocols/<p>.md` 每一列的執行次數，要求每個可達且非「報錯」的列至少執行一次 | #40 |

- **VAL-6 與 VAL-7 是 VAL-2 的前提。** VAL-6 排除「零違規是因為 checker 沒在檢查」，VAL-7 的涵蓋率排除「零違規是因為根本沒跑到」。缺了任何一項，VAL-2 的零違規都沒有說服力。
- **VAL-7 用手寫的指令序列，不經 C 編譯器**：C 程式很難精準製造競爭。這些程式的最終結果取決於執行交錯，不適用 golden model，只靠 checker 判斷。
- **涵蓋率在測試裡記錄，不改 `rvcoh/`。** 涵蓋率表保留零次列。README 須依規格與測試範圍說明排除列的理由；可達列若仍為零次，就列為覆蓋缺口。
- **litmus 測試（MP、SB 等）只當補充。** 本模擬器在設計上就是 sequential consistency（D002），litmus 的結果是由設計保證的，不是發現。若要採用，必須讓各核錯開起跑，並確認所有允許的結果都出現過，否則只測到一種交錯。
- **選做（M8）：** 對轉移表的每一列自動產生一個 bug 版本，統計 checker 抓到幾成（mutation score），取代 VAL-6 中手挑的 bug。

VAL-1～VAL-7 平常就在 pytest 裡跑（VAL-7 在 pytest 中可以少跑幾個 seed）。`experiments/val_correctness/run.py` 另外輸出兩張表（CSV）放進報告：VAL-2 的**通過表**（程式 × protocol × `l1d.size` × line size × assoc）與 VAL-7 的**涵蓋率表**（每個 protocol 的每一列各被執行幾次）。

**B. 趨勢驗證（RQ1、RQ2、RQ5）**

沿用原本的編號，因為其他文件已經引用這些編號。每個 RQ 先在 README 寫下**預測與出處**（教科書或 protocol 的設計意圖），跑完只判斷方向是否一致；不一致時先查模擬器 bug。

| 編號 | 問題 | 主要變因 | 觀察指標 | 預測（方向） | 對應情境 |
|---|---|---|---|---|---|
| RQ1 | 模擬器有沒有重現 false sharing？ | line size（16/32/64）× 資料擺放（有無 padding） | coherence miss、invalidation 次數、總 cycle 數 | 沒有 padding 時 coherence miss 隨迭代次數增加；加了 padding 後 coherence miss 接近 0、總 cycle 下降 | S2、matmul |
| RQ2 | MSI → MESI → MOESI 的差異是否符合 protocol 的設計意圖？ | protocol × S4、S5 的程式 | 匯流排交易數（依類型）、write-back 數、cache-to-cache 傳輸數 | MESI 在「私有資料先讀後寫」時 `BusUpgr` 比 MSI 少；MOESI 在「生產者寫、消費者讀」時 `writebacks_snoop` 比 MESI 少；其他指標差異不大 | S4、S5 |
| RQ5 | L1 容量與關聯度改變時，miss 組成是否符合 3C 模型？ | `l1d.size`（256B–8KiB）× assoc（1/2/4） | cold / capacity / conflict / coherence miss 的比例、總 cycle 數 | cold miss 不隨容量改變；容量大於工作集後 capacity miss 降到 0；conflict miss 隨關聯度提高而減少；coherence miss 不會因容量變大而減少 | S6 |

**選做（D072）：** 原 RQ3（lock 寫法的 coherence 成本，需要 A 擴充）與 RQ4（核心數擴展）移到 M8，主線完成後才做。

**驗證方法：**
- 每個驗證一個資料夾 `experiments/val_correctness/`、`experiments/rqN_*/`：`run.py` 跑參數掃描（headless）、寫 CSV，`plot.py` 從 CSV 畫圖，`README.md` 記錄預測、設定、結果與結論。
- 模擬器唯一的亂數來源是匯流排延遲抖動（`bus.latency_jitter`，預設 0 = 關閉），由 `system.seed` 控制（D043）；同一組參數（含 seed）必定得到相同結果。實驗預設不開抖動，若開啟須固定 seed 並記入 metadata。workload 若需要亂數資料，在 C 程式內用固定種子的簡單 LCG 產生（種子寫在程式裡，不是模擬器參數）。
- `run.py` 跑完把 git commit 編號與完整 config 一起記錄成 metadata（格式見 `metrics.md`）。
- 所有 RQ 使用同一套指標定義（`metrics.md`），不同人做的 RQ 結果才能互相比較。
- **RQ1 / S2 的 padding 一律補到 64 bytes**（掃描的最大 line size）：同一支 ELF 適用所有 line size，不必為每種 line size 重編（D014）。

**驗證的限制（報告中要寫明）：**
- 趨勢驗證的預測來自教科書與 protocol 的設計意圖，不是真實硬體的量測。方向一致只代表「模擬器沒有違反已知的行為」，不代表接近真實硬體，也不是新的研究發現。
- 時序模型是簡化的（固定延遲、atomic bus、in-order、無 store buffer），**絕對 cycle 數不代表真實硬體**；結論以**相對比較**與**趨勢**為主（例如「MESI 比 MSI 少 X% 匯流排交易」）。
- Workload 是小型 C 程式，不代表大型應用；RQ 結果應理解為「在這些存取模式下」的行為。
- 替換策略採**真正的 LRU**；真實硬體在高關聯度時多用 PLRU。RQ5 的 4-way 結果可能因此不同，1 / 2-way 不受影響。capacity / conflict miss 的分類（§2.6）也以 LRU 為準：主 cache 與影子 cache 都用 LRU，比較的才只有「關聯度」一個變數（D040）。

### 1.5 範圍
**做：**
- RV32IM（完整 RV32I 使用者層指令 + M 乘除法），不支援壓縮指令（C extension）；A 原子指令為選做（D072）
- C 程式用 GCC 編成 ELF，自寫的精簡 ELF loader 載入
- 哈佛式記憶體：IMEM、DMEM 實體分開，放在同一位址空間的不重疊範圍（§2.3）
- 每核 private L1 D-cache：容量、line size、associativity 皆可設定；真正的 LRU（非 PLRU，D040）；write-back + write-allocate
- Snooping bus + **MSI / MESI / MOESI**
- Coherence invariant checker、統計計數
- pygame 視覺化：逐 cycle 前進 / 後退、連續執行、重設
- 無畫面批次執行 + 參數掃描 + CSV + matplotlib 圖表（模擬器驗證用）
- Miss 分類：cold / capacity / conflict / coherence（§2.6）

**不做：** I-cache、L2、虛擬記憶體、特權模式、中斷、CSR、OoO、store buffer、弱記憶體模型、精確時序、directory protocol、標準 C 函式庫（printf/malloc/pthread）

**選做（主線完成後）：** 雙畫面對照模式（同一程式左 MSI 右 MESI 同步執行）、coherence miss 再細分 true / false sharing；A 擴充（LR/SC、AMO）與 `rvcoh.h` 的 lock / barrier、S3、RQ3、RQ4（D072）

---

## 2. 系統架構

```
                 ┌──────────────────────────────────────┐
                 │ IMEM  0x0000_0000（唯讀，imem.size）    │  ← ELF 的 .text
                 └──────┬─────────────┬─────────────┬───┘
                  fetch │       fetch │       fetch │      （不經 cache、不上 bus）
                 ┌──────┴───┐  ┌──────┴───┐   ┌─────┴────┐
                 │  Hart 0  │  │  Hart 1  │ … │  Hart N  │   in-order，每指令各自設定 cycles
                 └────┬─────┘  └────┬─────┘   └────┬─────┘
           load/store │             │              │
                 ┌────┴─────┐  ┌────┴─────┐   ┌────┴─────┐
                 │ L1 D$ 0  │  │ L1 D$ 1  │ … │ L1 D$ N  │   l1d.size / line_size / assoc 可設定
                 └────┬─────┘  └────┬─────┘   └────┬─────┘
        ══════════════╧═════════════╧══════════════╧════════  Snooping Bus（一次一筆交易，round-robin）
                                    │
                 ┌──────────────────┴───────────────────┐
                 │ DMEM  0x8000_0000（main memory，dmem.size）│  ← .data / .rodata / .bss / stacks
                 └──────────────────────────────────────┘

   System.step()：推進一個 cycle → 產生本 cycle 的事件清單 → pygame 畫出來
```

### 2.1 一個 cycle 發生什麼（`System.step()`）
> 以下時序已實作（M4.1，D058）；第 5 步的 `Event` 清單屬 M4.8，尚未實作。實作介面見 [architecture.md](architecture.md)。

指令基本執行時間依 ISA-5 各自設定，目前每條 1 cycle（D028、D074）；以下以 1-cycle 指令描述。

1. 匯流排若有進行中的交易，倒數延遲；完成時核心解除 stall（狀態與資料在第 3 步被選中時就已生效，cache_and_bus.md §3.2）。
2. 每顆沒被 stall 的核心：fetch → decode → execute。load/store 先問自己的 L1：
   - hit：當場完成（必要時改狀態，例如 MESI 的 E→M 不上 bus）。
   - miss 或需要升級權限：向匯流排排隊，核心 stall。
3. 匯流排空閒時，round-robin 挑下一個請求：廣播給其他 cache snoop → 各自依 protocol 改狀態 / 提供資料 / 寫回。
4. Invariant checker 檢查一次狀態（可在 config 關閉）；讀到的值則在每次 load 當下比對（cache_and_bus.md §3.10）。
5. 本 cycle 所有事件（`Event` 物件清單）交給 UI 顯示、計入統計。

**後退一步**的實作：重設後重跑到 `cycle - 1`（模擬是確定性的；開啟延遲抖動時，同一個 seed 也重現相同的抖動，D043）。程式很短，比存快照好懂。

交易在哪個 cycle 生效、各種交易的延遲、同 cycle 內各核的順序、排隊中請求過期等細節，見 [cache_and_bus.md](cache_and_bus.md)。

### 2.2 Protocol 的寫法
每個 protocol 一個獨立檔案、一個 class，一個常數 + 四個方法（D013）：
```python
INVALID = "I"                         # state of an empty or invalidated line

def on_cpu(self, state, op):          # op: "read" | "write"
    """Return (new_state, None) on a hit, or (None, bus_tx) if the bus is needed."""
def on_fill(self, bus_tx, shared):    # my own bus_tx finished; shared: another cache had a copy
    """Return the new state of my line."""
def on_snoop(self, state, bus_tx):    # someone else's bus_tx
    """Return (new_state, supply_data: bool, write_back: bool)."""
def on_evict(self, state):            # my line is chosen as the LRU victim
    """Return True if the line must be written back to memory."""
```
- 會被 snoop 的交易：`BusRd`、`BusRdX`、`BusUpgr`。另有 `WriteBack`（evict 時寫回 DMEM），佔用匯流排但不被 snoop。
- `on_fill` 的 `shared` 由匯流排算出：snoop 前有任何其他 cache 的該 line 狀態不是 `INVALID`。MESI 用它決定讀 miss 後變 E 還是 S；MSI 忽略它。
- `cache.py` 只透過 `INVALID` 與這四個方法得知狀態的意義，不寫死任何狀態名稱。
- 四個方法都是沒有副作用的純函式，只依參數回傳結果（checker 依此推導 invariant，cache_and_bus.md §3.10）。

內容是**對著課本狀態圖逐條寫的 `if/elif`**，並和 `docs/protocols/<p>.md` 的表格一一對應（表格分 CPU 事件、fill、snoop、evict 四段）。MESI 不繼承 MSI、MOESI 不繼承 MESI：寧可重複，讓每個檔案單獨讀得懂。

### 2.3 記憶體與位址
| 區域 | 起始位址 | 大小 | 內容 | 存取者 |
|---|---|---|---|---|
| IMEM | `0x0000_0000` | `imem.size` | `.text` | 只有 fetch；load/store 碰到 → 錯誤 |
| DMEM | `0x8000_0000` | `dmem.size` | `.rodata` `.data` `.bss`、各核 stack | 只有 load/store/AMO，一律經 L1 |

- 這是合法的 RISC-V 系統：同一位址空間、實體分開的記憶體（類似嵌入式核心的 ICCM/DCCM）。越界或打錯區域 → 停止並報錯，指出 hart、PC、位址。
- stack 配置、ecall、程式結束條件、lock / barrier、資料擺放等 C 程式看到的完整環境以 [platform.md](platform.md) 為準。

### 2.4 Config（YAML）
```yaml
system:
  num_cores: 2            # 1–256；UI 最多顯示 4 核，5–256 核只用於 headless 實驗
  protocol: MESI          # MSI | MESI | MOESI
  check_invariants: true
  seed: 0                 # only used when bus.latency_jitter > 0 (D043)
imem:
  size: "16KiB"
dmem:                     # = main memory
  size: "64KiB"
  latency: 20             # cycles for a memory read/write-back
  stack_size: "1KiB"      # per core
l1d:
  size: "1KiB"            # per core
  line_size: "2^4"        # 16 bytes
  assoc: 2                # 1 = direct-mapped
bus:
  c2c_latency: 5          # cache-to-cache transfer
  upgrade_latency: 1      # BusUpgr (address only, no data)
  latency_jitter: 0       # 0..N random extra cycles per transfer; 0 = off (D043)
```
載入時驗證：大小皆為 2 的冪、`l1d.size % (line_size × assoc) == 0`、ELF 各段放得進 IMEM/DMEM、stacks 不與資料重疊。預設值刻意很小（cache 只有幾十條 line），畫面才放得下、現象才明顯。完整欄位表、單位、預設值、合併規則見 [config.md](config.md)。

### 2.5 C 程式與執行環境（bare-metal）
摘要如下，完整規格（編譯參數、開機、ecall、stack、資料擺放、runtime 檔案、lock / barrier）以 [platform.md](platform.md) 為準。
- 工具鏈：**xPack GNU RISC-V Embedded GCC**（`riscv-none-elf-gcc`，Windows 解壓即用）；關掉 small-data 與 relax，反組譯出來的位址存取比較直白。
- 開機時模擬器直接設定每核 `pc`、`a0 = hartid`、`a1 = num_cores`、`sp`（取代 bootloader，學生不用讀 CSR）；所有核心跑同一個 ELF，`main(int hartid, int num_cores)` 依 hartid 分工，共享變數宣告為 `volatile`。
- **編好的 `.elf` 一起 commit**，學生沒裝工具鏈也能直接跑 demo；改了 C 就依該測資的 `GUIDE.md` 重編。
- 支援的指令清單與規格中「由實作決定」的部分（未對齊存取、LR/SC reservation、AMO、指令 cycle）見 [isa.md](isa.md)。

### 2.6 統計與 miss 分類
每核：指令數、load/store 數、hit/miss、invalidation 次數、write-back 次數、lock 取得延遲（由 `rvcoh.h` 的 lock 函式透過 ecall 標記開始/結束）。
匯流排：各種交易次數、cache-to-cache 傳輸次數、忙碌 cycle 數。

**Miss 分類**（`rvcoh/miss_classifier.py`，課本的 3C + coherence）：
| 類型 | 判斷方式 |
|---|---|
| coherence | 這條 line 之前在本 cache 裡，是被別核 invalidate 掉的 |
| cold | 本 cache 從沒拿過這條 line |
| capacity | 否則，若一個**同容量的全關聯 LRU 影子 cache** 也會 miss |
| conflict | 否則（影子 cache 會 hit，是 set 衝突造成的） |

影子 cache 只記 tag、不存資料，約 30 行，好讀。

每個計數器的精確定義、CSV 欄位格式見 [metrics.md](metrics.md)；miss 分類的判斷順序與邊界情況（寫到 S 算不算 miss 等）見 [cache_and_bus.md](cache_and_bus.md) §3.9。

### 2.7 無畫面執行與實驗
- `rvcoh.system.run_headless(config, image) -> System`：不碰 pygame，給 pytest 與實驗共用；建立有 L1 的 System 並呼叫 `System.run_to_end()`，統計從 `system.stats` 讀。上限統一讀 `config.system.max_cycles`（D061），不另設參數；達到上限時不拋錯，回傳 `finished = False` 的結果（MET-9、D078）。參數用 `ELFImage` 而不是路徑，實驗才能先設定 workload 參數（D078）。
- CLI：`python -m rvcoh run <elf> --config ... --headless` 執行到全部 exit，印出 metrics.md 的指標與交叉檢查結果。
- 參數掃描在 `experiments/<驗證>/run.py` 用普通的 `for` 迴圈組合參數（不引入掃描框架），共用的執行與 CSV 輸出在 `experiments/common.py`；結果寫到 `results/<驗證>/*.csv`；`plot.py` 用 matplotlib 讀 CSV 畫圖到 `results/rqN/*.png`。
- 報告要用的最終圖，從 `results/` 複製到 `docs/report/figures/` 並 commit（`results/` 本身 gitignore）。

---

## 3. 專案資料夾地圖

```
FP/
├── AGENTS.md                    # 協作規則：唯一規則檔，人與各種 AI 工具共用（D066）
├── CLAUDE.md                    # 只有一行 @AGENTS.md，讓 Claude Code 載入規則；不在此寫規則
├── README.md                    # 給學生：安裝、執行 demo、按鍵說明
├── pyproject.toml               # 依賴：pygame-ce, pyyaml；實驗：matplotlib；開發：pytest, ruff
├── .gitignore
├── .gitattributes               # 換行一律 LF、.elf 視為二進位（Windows 多人協作必要）
├── .github/
│   └── pull_request_template.md # PR 檢查清單（測試、lint、追蹤表已填）
├── .claude/settings.json        # AI 讀取限制（硬性 deny，共用）
│
├── docs/
│   ├── PROJECT_PLAN.md          # 本文件
│   ├── STATUS.md                # 目前進度 + 下一步（AI 每次必讀，≤ 60 行）
│   ├── DECISIONS.md             # 設計決策紀錄（只追加）
│   ├── architecture.md          # 類別之間怎麼互動、step() 流程、Event 欄位（只寫骨架，細節在下列文件）
│   ├── cache_and_bus.md         # cache/bus 時序、protocol 介面細節、競爭情況、miss 分類邊界
│   ├── platform.md              # C 程式看到的環境：記憶體配置、ecall、結束條件、lock/barrier
│   ├── isa.md                   # 支援指令清單 + 本專案的實作選擇（不重寫 RISC-V 規格）
│   ├── config.md                # config 欄位、單位、預設值、驗證與合併規則
│   ├── metrics.md               # 統計指標定義、CSV 格式（所有 RQ 共用）
│   ├── protocols/
│   │   ├── msi.md               # 狀態轉移表（CPU 事件 × snoop 事件）
│   │   ├── mesi.md
│   │   └── moesi.md
│   ├── report/                  # 研究報告草稿 + figures/（從 results/ 挑出的最終圖）
│   └── references/              # 論文 / RISC-V spec PDF（AI 預設不讀）
│
├── rvcoh/                       # 模擬器本體（扁平結構，一個檔案 ≈ 一個硬體元件）
│   ├── __main__.py              # `python -m rvcoh <scenario>`：啟動 UI；`--headless` 只跑不畫
│   ├── config.py                # YAML → dataclass + 驗證
│   ├── debug_line.py            # DWARF 行號表：pc → C 原始碼的檔案與行號（D065）
│   ├── elf_loader.py            # 精簡 ELF32 loader：載入 PT_LOAD 段、讀符號表
│   ├── memory.py                # InstructionMemory, DataMemory
│   ├── decoder.py               # 32-bit word → Instruction；disassemble() 給 UI 用
│   ├── hart.py                  # 一顆核心：暫存器、PC、execute（RV32IM 的大 if/elif；A 擴充為選做）
│   ├── cache.py                 # CacheLine, Cache：set/way/LRU；狀態欄位交給 protocol 決定
│   ├── snoop_bus.py             # SnoopBus：請求佇列、round-robin、廣播 snoop（D058）
│   ├── bus.py                   # 無 cache 模式（golden model）：立即轉送 DMEM、不計時間
│   ├── console.py               # ECALL write 的逐 Hart 緩衝與完成行
│   ├── alu.py                   # RV32 整數與 M 乘除法純運算
│   ├── protocols/
│   │   ├── msi.py
│   │   ├── mesi.py
│   │   └── moesi.py
│   ├── events.py                # Event dataclass（UI 與統計共用）
│   ├── stats.py                 # 計數器；to_dict() 給 CSV 用
│   ├── miss_classifier.py       # cold / capacity / conflict / coherence（影子 cache）
│   ├── checker.py               # SWMR / data-value invariant
│   └── system.py                # 組裝所有元件；step()、run()、run_to_end()、run_headless()
│
├── ui/                          # pygame 介面（只呼叫 System 的公開方法、讀狀態）
│   ├── __main__.py              # python -m ui（入口）或 python -m ui <elf> --config <yaml>
│   ├── launcher.py              # tkinter 入口：選情境／C 檔／ELF、編譯、開始模擬（M2.7，D071）
│   ├── config_form.py           # 入口的 config 表單與 YAML 讀寫
│   ├── toolchain.py             # 呼叫 xPack GCC 把一個 C 檔編成 ELF
│   ├── app.py                   # 主迴圈：處理按鍵 → step → 畫面
│   ├── race_watch.py            # 偵測 lost update（race），給 UI 標紅（D068）
│   ├── layout.py                # 各 panel 的位置（1–2 核並排、3–4 核一詳細 + 摘要，D064）
│   ├── theme.py                 # 顏色（每個 coherence 狀態一色）、字型、視窗大小
│   ├── core_panel.py            # 暫存器、PC、目前指令反組譯
│   ├── cache_panel.py           # L1 表格：set/way、tag、狀態色塊、資料、變數名
│   ├── bus_panel.py             # 本 cycle 匯流排交易 + 最近事件紀錄
│   └── memory_panel.py          # DMEM 內容（以 C 變數名標示）
│
├── programs/
│   ├── runtime/                 # crt0.S, link.ld, rvcoh.h, mini_lib.c
│   ├── isa_tests/               # 指令測試用的小 .S / .c（給 pytest）
│   ├── scenarios/
│   │   └── s2_false_sharing/    # 每個教學情境一個資料夾
│   │       ├── main.c
│   │       ├── config.yaml
│   │       ├── GUIDE.md         # 給學生：這個 demo 要看什麼、按幾下會發生什麼
│   │       └── main.elf         # 編好的檔案（commit 進 repo）
│   └── workloads/               # 研究用的較大程式（可共用 scenarios 的 C 檔，只是迭代次數較多）
│
├── experiments/                 # 每個驗證一個資料夾（val_correctness/、rq1_*、rq2_*、rq5_*；D072）
│   └── rq1_false_sharing/
│       ├── README.md            # 假設、參數、結果摘要、結論
│       ├── run.py               # 參數掃描 → results/rq1/*.csv
│       └── plot.py              # CSV → results/rq1/*.png
│
├── results/                     # 實驗產出（gitignore）：rqN/*.csv、rqN/*.png
│
└── tests/
    ├── unit/                    # test_decoder.py, test_cache.py, test_msi.py …
    └── integration/             # 多核跑 scenario、與無 cache 的 golden model 比對最終記憶體
```

---

## 4. pygame 畫面規劃

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Cycle 1234   Protocol: MESI   [Space]step [Enter]run/pause [B]back [R]reset │
├─────────────────────────────┬─────────────────────────────┬──────────────┤
│ HART 0          running     │ HART 1          stalled     │ BUS          │
│ pc 0x0000_0040  sw a5,0(a4) │ pc 0x0000_0044  lw a5,0(a4) │ ▶ BusRdX     │
│ a0 0  a4 0x8000_0010 …      │ a0 1  a4 0x8000_0014 …      │   from H1    │
│ L1 D$                       │ L1 D$                       │   line 0x…10 │
│ set way tag   st  data      │ set way tag   st  data      │ H0: M→I flush│
│  0   0  0x80… [M] 07 00 …   │  0   0  0x80… [I] -- -- …   │──────────────│
│  1   0  0x80… [S] 2a 00 …   │  1   0  0x80… [S] 2a 00 …   │ recent events│
├─────────────────────────────┴─────────────────────────────┤ …           │
│ DMEM  0x8000_0010 counter_a = 7   counter_b = 3  (same line!)│ STATS       │
└──────────────────────────────────────────────────────────────────────────┘
```
- 狀態色：M 紅、O 橙、E 紫、S 綠、I 灰（在 `theme.py` 集中定義）。
- 本 cycle 有變化的 cache line 外框高亮；事件文字用完整句子（例："Hart 0 snooped BusRdX → M→I, flushed line to bus"）。
- 目標解析度 1280×720，字要大到投影機後排看得清楚。
- **核心數與版面（D064）：** 上圖是 1～2 核：每核一個詳細 panel 並排。3～4 核時，選中的一核顯示詳細 panel，其他核各一列摘要（狀態、pc），按 `Tab` 或 `1`～`4` 切換。5 核以上只能 headless（D021），UI 啟動時報錯。
- **Hart 格與 L1 格（D070，M2.6）：** 每個詳細的 Hart 分成兩格：Hart 格（狀態、暫存器、C 原始碼）與 L1 格（L1 表格）。2 核時每核一欄，Hart 格在上、L1 格在下，兩核的 L1 同高並排方便比對；1 核或 3～4 核選中的那一核欄位很寬但高度不夠上下排，改成 Hart 格在左、L1 格在右。C 原始碼窗格依 Hart 格剩下的高度顯示可容納的行數，並保留目前行。
- **L1 表格（D067 取代 D064 第 (2) 點，M3.4）：** 依 set、way 順序列出**全部** line，用 `PgUp` / `PgDn` 捲動。`I` 的 line 沒有資料，位址與資料顯示 `--------`；本 cycle 剛變成 `I` 的 line 仍顯示原本的位址。有變化的列被捲到畫面外時，最後一行標出上下各有幾列剛變化（黃色）。按 `V` 可切換成只列有效 line（加上本 cycle 剛變成 `I` 的 line），表格標題顯示目前模式（D069）。每列：set、way、line 起始位址、狀態色塊、資料（32-bit word，欄寬不夠時只顯示前幾個並加「…」）、line 內的 C 全域變數（底線開頭的 linker 符號不列；欄寬不夠時省略）。本 cycle 狀態、tag 或資料有變的列加黃框；Hart 等待中、已被匯流排選中的那條 line 狀態色塊畫成空心，表示「fill 中」（cache_and_bus.md §3.2）。
- **Hart panel（M2.2）：** 由上到下：`HART n` 與狀態（running / WAIT_BUS / EXITED）、pc 與目前指令的反組譯、32 個暫存器（4 欄 × 8 列，本 cycle 改變的標黃）、C 原始碼窗格（D065：`檔案:行號` 加上依窗格高度可顯示的上下文，目前行加底色；ELF 沒有 `-g` 或找不到原始檔時顯示原因），相鄰的 L1 格顯示快取表格（M3.4）。原始碼路徑相對於編譯時的專案根目錄，所以 UI 要在專案根目錄啟動。
- **數值與高亮（M2.5，D068）：**
  - `H` 切換暫存器與 L1 資料的 16 / 10 進位。10 進位為有號數（同 C 的 `int`）；放不進 8 個字元的值（多半是位址）維持 16 進位、加 `0x` 並用灰色。pc 與 line 位址永遠是 16 進位。
  - **Cache miss：** Hart 等匯流排的整段時間，狀態寫成 `MISS`（line 不在 L1）或 `UPGRADE`（line 在，但沒有寫入權限）並顯示位址；L1 表格裡那一列整列紅底（line 被選中填入後才會出現在表格）。
  - **可能的 lost update：** 同一個 word 若依序發生 Hart A 的 LW、Hart B 的 SW、Hart A 的 SW，UI 會提示可能覆蓋更新。相關數字標紅直到下次寫入；標題列顯示最新提示與累計次數。偵測依存取順序，無法判定資料相依性。
- **按鍵（M2.1）：** `Space` 單步、`Enter` 連續執行／暫停、`B` 後退一個 cycle（重建 System 重跑到 cycle − 1，D006）、`R` 重設、`+` / `-` 連續執行的速度（每 frame 0.0001～100 cycles，每秒 30 frames；小於 1 時逐 frame 累積，例如 0.1 倍約每 0.33 秒一個 cycle、0.01 倍約 3.3 秒、0.0001 倍約 5.5 分鐘）、`Tab` / `1`～`4` 選核、`PgUp` / `PgDn` 捲動 L1 表格（M3.4）、`H` 切換 16 / 10 進位、`V` 切換 L1 表格列出全部 / 只列有效 line（M2.5）、`Esc` 離開。模擬器拋錯時顯示在標題列並暫停，不關閉視窗。開啟視窗時關閉這個視窗的輸入法（`pygame.key.stop_text_input()`），中文輸入法開著也不會吃掉按鍵；不影響其他視窗。
- **啟動：** `python -m ui` 開啟入口（M2.7，D071）；`python -m ui <program.elf> --config <config.yaml>` 直接開模擬畫面。`rvcoh/` 不 import `ui/`，所以 UI 有自己的進入點。
- **入口（M2.7，D071）：** tkinter 視窗。由上到下：情境下拉選單（帶入該情境的 `main.c` 與 `config.yaml`）、程式（`.c` 或現成 `.elf`）、GCC 路徑（空白 = 用 PATH）、config 表單（docs/config.md §1 每個欄位一格，可載入／另存 YAML、回到預設值）、訊息框（GCC 輸出，`error:` 紅、`warning:` 橙）、`Compile` 與 `Compile and run`。模擬時入口隱藏，關掉 pygame 視窗後回到入口，設定都保留。

---

## 5. 程式碼風格（給學生讀的程式）

1. 一個 class 對應一個硬體元件；欄位名稱就是硬體名詞（`regs`、`pc`、`tag`、`state`、`dirty`）。
2. 解碼與執行用直白的 `if/elif`（或 `match`），像 CHIP-8 一樣，一條指令一個分支。
3. 不用 metaclass、decorator 註冊、動態 `getattr` 分派、深層繼承（最多一層，只繼承抽象介面）。
4. 寧可重複，不要過度抽象：三個 protocol 檔案各自完整。
5. 函式 ≤ 40 行；檔案 ≤ 400 行。
6. 每個檔案開頭有 docstring：這個元件對應哪個硬體概念、跟其他元件怎麼互動。
7. 32-bit 整數處理集中在一處（`to_signed()`、`MASK32`），不要到處散落位元技巧。
8. 模擬器只依賴標準函式庫 + PyYAML；pygame 只在 `ui/` 使用。
9. 註解、識別字、docstring 用英文；文件（docs/、GUIDE.md、README）用繁體中文。

---

## 6. 里程碑

完成定義：**有測試、測試全過、PR 已 review 並合併、STATUS.md 已更新、§6.1 追蹤表已填寫**。

| 里程碑 | 內容 | 完成條件 | 狀態 | 預計完成 | 實際完成 |
|---|---|---|---|---|---|
| **M0 骨架與工具鏈** | pyproject、資料夾、pytest/ruff、安裝 xPack GCC、`runtime/`（crt0、link.ld）、測資編譯指令；`architecture` / `platform` / `isa` / `config` 文件定案 | 一支最小 C 程式成功編成 ELF，反組譯確認位址在 IMEM/DMEM 範圍 | 完成 | 2026-12-12 | 2026-12-12 |
| **M1 單核 ISS** | config、elf_loader、memory、decoder（含反組譯）、hart（RV32IM）、ecall 結束/putchar；`--headless` 執行 | `isa_tests/` 全過；C 程式跑出正確結果；越界存取正確報錯 | 完成 | 2026-12-12 | 2026-12-12 |
| **M2 UI 雛形** | pygame 主迴圈、core_panel、memory_panel、按鍵控制（含後退） | 單核程式可以逐 cycle 看暫存器與記憶體變化 | 進行中 | — | — |
| **M3 單核 + L1** | `cache_and_bus` / `metrics` 文件定案；cache.py（大小可設定）、stats、miss_classifier、cache_panel | 結果與無 cache 一致；多組 `l1d.size` 參數化測試通過；miss 分類與手算一致；畫面看得到 hit/miss | 完成 | — | 2026-12-08 |
| **M4 多核 + MSI** | system 多核、bus、MSI、checker、bus_panel、events | 適用 golden model 的多核程式（§7 第 5 點）最終記憶體一致；所有程式 checker 無違規；S1 可 demo | 進行中 | — | — |
| **M5 MESI/MOESI** | MESI、MOESI（A 擴充與 lock/barrier 移到 M8，D072） | 三種 protocol 通過同一套整合測試；每個 protocol 的轉移表逐列測試 | 進行中 | — | — |
| **M6 教學情境** | S1、S2、S4–S6 的 C 程式、config、GUIDE.md（S3 移到 M8，D072）；UI 打磨（高亮、圖例、事件句子） | 每個情境照 GUIDE 操作能看到預期現象 | 未開始 | — | — |
| **M7 模擬器驗證** | `run_headless`、workloads、`experiments/val_correctness` 與 `rq1`、`rq2`、`rq5` 的 run/plot/README、`docs/report/`（D072） | 正確性通過表、涵蓋率表與 RQ1、RQ2、RQ5 都有可重現的 CSV + 圖 + 寫好預測與結論的 README | 未開始 | — | — |
| **M8 選做** | 雙畫面對照模式、true/false sharing 細分、PLRU 選項；A 擴充、lock/barrier、S3、RQ3、RQ4（D072） | — | 未開始 | — | — |

M6 與 M7 互相獨立。M5 只剩 MOESI（D072），只有 S5 與 RQ2 的 MOESI 部分要等它；其餘情境與驗證不必等 M5，可以依期限調整先後。

**為什麼 UI 提前到 M2：** demo 是本專案的產品；UI 早出來，之後每加一個功能（cache、多核、protocol）都能馬上在畫面上驗證，也最容易發現 bug。

**可以平行的工作：** 同一里程碑內，介面先講好（寫進 `docs/architecture.md`）後，下表的項目大多可分給不同人。跨里程碑的依賴：M1 → M2/M3 → M4 → M5 → M6/M7；M2（UI）可與 M3（cache）平行。

### 6.1 進度追蹤表
**狀態**只用這五個值：`未開始`、`進行中`、`審查中`（PR 已送、等 review）、`完成`、`暫停`。日期格式 `YYYY-MM-DD`。
**協作者**：除負責人外，有參與寫程式、review、提供測試的人。**PR**：填編號（如 `#12`）。
開工與完成時怎麼填，見 AGENTS.md「進度追蹤表規則」。

| 編號 | 項目 | 狀態 | 負責人 | 協作者 | 預計完成 | 實際完成 | PR | 備註 |
|---|---|---|---|---|---|---|---|---|
| M0.1 | Repo 設定：`.gitignore`、`pyproject.toml`、空套件、pytest/ruff、GitHub remote 與 `main` 保護規則 | 完成 | 楊凱鈞 | | 2026-11-24 | 2026-11-24 | #2 | `.gitattributes`、PR 模板、GitHub repo、squash-only 已完成；`main` 不設分支保護（D015）；Python ≥ 3.10（D016）；`test_layering.py` 自動檢查 `rvcoh/` 不 import UI/繪圖套件 |
| M0.2 | `programs/runtime/`：crt0.S、link.ld、rvcoh.h、mini_lib.c | 完成 | 楊凱鈞 | | 2026-11-27 | 2026-11-27 | #4 | ecall 採 Linux 慣例（D017）；`.bss` 由 ELF loader 清零（D018）；已用 xPack GCC 15.2.0-1 手動編譯驗證位址 |
| M0.3 | 編譯指令 + 最小 C 程式、objdump 確認位址 | 完成 | 吳宗喬 | 楊凱鈞（重編、review、位址驗證） | | 2026-12-12 | #5、#32、#41 | #5 已合併（2026-11-30）；#32 以 xPack GCC 15.2.0-1 加 `-g -fdebug-prefix-map` 重編 two_harts / hello_harts / rv32im。2026-12-10 楊凱鈞以 objdump 確認 repo 內 7 支 ELF 的 `.text` 與 entry 都在 IMEM `0x0`、資料段從 DMEM `0x8000_0000` 開始，且不含本機路徑。統一編譯腳本不做，各測資依 GUIDE 重編（D075） |
| M0.4 | 工具鏈安裝說明（README：xPack GCC、Python 環境） | 完成 | 楊凱鈞 | 吳宗喬（合併） | | 2026-11-30 | #7 | 每位協作者裝好後在備註登記 |
| M0.5 | `docs/architecture.md` 初版（類別關係、`step()`、Event 欄位） | 完成 | 吳宗喬 | 楊凱鈞（review） | | 2026-12-12 | #5、#41 | #5 已合併（2026-11-30）：System / Hart / Bus / DMEM、ALU、Console。之後隨 #20、#23、#25 補上 SnoopBus、Cache、觀測元件與 Hart 狀態機（§3.1）。2026-12-10 楊凱鈞對照實作更新狀態；Event 欄位移到 M4.8（D075） |
| M0.6 | `docs/platform.md` 定案（PF-1～PF-7） | 完成 | 楊凱鈞 | |  | 2026-12-12 | #41 | PF-1、PF-2、PF-5、PF-7（D017、D018）、PF-6（D033）、PF-8（D056）、執行上限（D061）；PF-1b、PF-3、PF-4 照原建議定案（D073），M5.2 實作。PLAN §2.3、§2.5 已縮成摘要 |
| M0.7 | `docs/isa.md` 定案（ISA-1～ISA-7） | 完成 | 楊凱鈞 | |  | 2026-12-12 | #41 | ISA-1（D022）、ISA-6（D060）；ISA-2～ISA-4、ISA-7 照原建議定案、M5.1 實作；ISA-5 照現有實作：`INSTRUCTION_CYCLES` 每條 1 cycle、不提供 YAML 欄位（D074） |
| M0.8 | `docs/config.md` 定案（CFG-1～CFG-5） | 完成 | 楊凱鈞 | | 2026-12-07 | 2026-12-07 | #22 | 以 M1.1 的 `config.py` 為準定案（D059）：不提供 `system.max_cycles`（PF-2 deadlock 判定尚未實作）、CFG-4 不做警告、指令 cycle 格式移到 M0.7 |
| M0.9 | 規則主檔改為 `AGENTS.md`，`CLAUDE.md` 只引入它（讓不同 AI 工具都讀到同一份規則） | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-08 | 2026-12-08 | #29 | D066 |
| M0.10 | 範圍縮減：研究問題改為模擬器驗證；A 擴充、lock / barrier、S3、RQ3、RQ4 移到選做 | 審查中 | 楊凱鈞 | | 2026-12-12 | | #39、#41 | D072、D076；#39 的變更已納入 #41 |
| M1.1 | `config.py`：YAML → dataclass + 驗證 | 完成 | 吳宗喬 | 楊凱鈞（review、補單元測試） | 2026-11-26 | 2026-12-12 | #5、#41 | #5 已合併（2026-11-30），實作已 review。2026-12-10 楊凱鈞補齊 `tests/unit/test_config.py`：`parse_size`、預設值、各 section 的未知欄位、各驗證錯誤、合法 cache 形狀（4 組 parametrize）與 YAML 檔讀取 |
| M1.2 | `elf_loader.py` | 完成 | 吳宗喬 | 楊凱鈞（review） | | 2026-11-30 | #5 | ELF32 PT_LOAD、binary、BSS、symbols、stack 重疊檢查（D025）與真實 ELF 測試 |
| M1.3 | `memory.py`：IMEM / DMEM、越界報錯 | 完成 | 吳宗喬 | 楊凱鈞（review） | 2026-11-26 | 2026-11-30 | #5 | 共用讀寫、越界報錯、DMEM request 的 yield 等待／公開狀態／取消（D031） |
| M1.4 | `decoder.py`（含 `disassemble()`） | 完成 | 吳宗喬 | 楊凱鈞（review） | | 2026-11-30 | #5 | 48 條 RV32IM 非 atomic 指令解碼與反組譯（含 FENCE / EBREAK）；A 擴充解碼併入 M5.1 |
| M1.5 | `hart.py`：RV32IM 執行 + ecall exit/putchar | 完成 | 吳宗喬 | 楊凱鈞（review #5、#23）、謝旻晏（合併 #23） | | 2026-12-08 | #5、#23 | #5（2026-11-30）：47 條執行、ALU、ECALL exit / write、print_int ELF 測試。#23（2026-12-08）補完 EBREAK（ISA-6 / D060）：一律拋 RuntimeError，含 Hart / PC，不 retire、不當正常 exit；共 48 條非 atomic 指令，測試見 test_ebreak.py。A 擴充屬 M5.1 |
| M1.6 | CLI headless 執行、`programs/isa_tests/` | 完成 | 吳宗喬 | 楊凱鈞（review #5、#23，RV32I ISA 測試） | | 2026-12-12 | #5、#23、#41 | #5：CLI `run --steps` / `disasm`、`isa_tests/rv32im`；#23（2026-12-08）：`system.max_cycles` 與 timeout（D061）。使用 `python -m rvcoh run` 執行 headless，統計匯出屬 M7.0。楊凱鈞新增 `isa_tests/rv32i`，結束碼對應失敗的檢查編號 |
| M2.1 | `ui/app.py` 主迴圈、按鍵（step/run/back/reset） | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-12 | 2026-12-08 | #27 | 版面決定見 D064；含 `ui/__main__.py`、`ui/layout.py` 與基本 `ui/theme.py`（顏色、字型；M2.3 再擴充）。各 panel 先放佔位文字，由 M2.2 / M2.3 / M3.4 / M4.4 填入 |
| M2.2 | `ui/core_panel.py` | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-14 | 2026-12-08 | #30 | 狀態、pc 與目前指令反組譯、32 個暫存器（本 cycle 改變的標黃）、C 原始碼窗格（D065：目前行前後各 2 行並高亮；摘要列顯示「檔名:行號」）。依賴已合併的 #27 與 #28 |
| M2.3 | `ui/memory_panel.py`、`ui/theme.py` | 完成 | 張毓倫 | 楊凱鈞（review、合併） | 2026-12-09 | 2026-12-09 | #35 | 經團隊討論與 M4.4 的 BUS 面板合併送審（#35）；支援 Stored / Latest 並排、C 變數名標示與 `[` / `]` / `Home` 翻頁 |
| M2.5 | 數值切換與高亮：`H` 切換 16 / 10 進位、`V` 切換 L1 列出全部 / 有效 line、cache miss 標示、race（lost update）偵測與標紅 | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-15 | 2026-12-08 | #33 | D068、D069；`ui/race_watch.py`。依賴已合併的 #31 |
| M2.6 | 版面：Hart 格與 L1 格分開 | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-15 | 2026-12-08 | #34 | D070；2 核上下、1 核與 3～4 核左右。 |
| M2.4 | `rvcoh/debug_line.py`：DWARF 5 行號表（pc → C 檔與行號）+ ELF loader 接入 | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-12 | 2026-12-08 | #28 | D065；測試 fixture `tests/fixtures/debug_line/`（`-g` 編譯，逐位址對照 `addr2line`）。UI 原始碼窗格屬 M2.2；情境 ELF 加 `-g` 併入 M0.3 重編 |
| M2.7 | UI 入口（`ui/launcher.py`）：選情境／C 檔／ELF、config 表單與讀寫 YAML、用 xPack GCC 編譯並顯示錯誤、設定 GCC 路徑、關掉模擬後回到入口 | 審查中 | 楊凱鈞 | | 2026-12-12 | | #38 | D071；tkinter，`python -m ui` 不帶參數時開啟；編譯輸出 `build/`。2026-12-10 照 README §4 人工驗證通過 |
| M3.0 | `docs/cache_and_bus.md` 定案（CB-1～CB-10） | 完成 | 楊凱鈞 | | 2026-12-02 | 2026-11-30 | #6 | CB-1～CB-10 全部定案（D034～D042），規格在 §3；同時定案 config.md CFG-3 的 `bus` section（D036）、metrics.md MET-1（D041）；`config.py` 的 `bus` 欄位已由 M4.6（#19）完成 |
| M3.1 | `cache.py`（set/way/LRU、write-back，大小可設定） | 完成 | 楊凱鈞 | 張毓倫（review）、謝旻晏（修正 patch、合併） | 2026-12-04 | 2026-12-01 | #11 | 只做 Cache 元件與單元測試（`tests/unit/test_cache.py`，7 組大小 parametrize、以假 protocol 驗證不寫死狀態名稱）；接入 Hart / Bus 屬 M4.1。依 review 修正：`line_size` ≥ 4、存取參數先驗證再改狀態（D044） |
| M3.2 | `stats.py` | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-06 | 2026-12-04 | #17 | 計數元件與單元測試（`tests/unit/test_stats.py`）：`record_*` 依 cache_and_bus.md §3.1 的時點呼叫，`check_consistency()` 實作 metrics.md §3 交叉檢查 1～7、9；`to_dict()` / `hart_rows()` / `mark_rows()` 給 MET-6 的 CSV 用。接入 System 屬 M4.1 |
| M3.3 | `miss_classifier.py`（影子 cache） | 完成 | 楊凱鈞 | 張毓倫（review） | 2026-12-04 | 2026-12-02 | #13 | 元件與手工序列測試；接入 Hart / Bus 屬 M4.1 |
| M3.4 | `ui/cache_panel.py` | 完成 | 楊凱鈞 | 謝旻晏（合併） | 2026-12-15 | 2026-12-08 | #31 | D067：列出全部 line、PgUp / PgDn 捲動、畫面外有變化的列另外標示；變化的列加黃框、fill 中的 line 空心色塊（§3.2）、C 變數名稱。依賴已合併的 #30 |
| M3.5 | `docs/metrics.md` 初版（MET-1～MET-10） | 完成 | 楊凱鈞 | 謝旻晏（review、合併） | 2026-12-04 | 2026-12-03 | #14 | MET-2～MET-10 照提案建議定案（D045～D053，含新增 MET-8 量測範圍、MET-9 結束時間、MET-10 抖動重複執行），CFG-5 一併定案（D049）；MET-8 的 ROI 於 M7.0 前再議；M7 前定稿 |
| M4.1 | `bus.py` + `system.py` 多核 | 完成 | 吳宗喬、楊凱鈞 | 楊凱鈞（review #5、#23）、謝旻晏（合併 #23） | 2026-12-10 | 2026-12-08 | #5、#19、#20、#23 | #5（吳宗喬，2026-11-30）：暫時性 Bus 與多核 System。#20（楊凱鈞，隨 #19 進 main）：SnoopBus、Hart 走 L1、§3.1 順序、PF-8 debug read、無 cache golden model（D056～D058）。#23（吳宗喬，2026-12-08）：接上 Stats / MissClassifier / Checker，修正統計快照續跑重複累加，補整合測試。#23 review 的三點後續修正拆為 M4.9 |
| M4.2 | MSI：`docs/protocols/msi.md` + `msi.py` + 轉移表測試 | 完成 | 楊凱鈞 | 張毓倫（review） | 2026-12-04 | 2026-12-02 | #12 | `test_msi.py` 直接讀 `msi.md` 表格逐列比對（D054）；`S` 寫入送 `BusUpgr`（PLAN S4、D038） |
| M4.3 | `checker.py` + golden model 整合測試 | 完成 | 楊凱鈞 | 吳宗喬（System 整合、整合測試）、謝旻晏（合併 #23） | 2026-12-08 | 2026-12-08 | #21、#23 | #21 元件與單元測試。#23（2026-12-08）System 接入：load / store 檢查與每 cycle coherence 檢查，`check_invariants` 控制建立／呼叫；開關不改狀態、時序、統計；two_harts / rv32im 有／無 cache 最終記憶體與 registers 相同（不比較 race 最終值） |
| M4.4 | `ui/bus_panel.py`（原含 `events.py`） | 進行中 | 張毓倫 | 楊凱鈞（review、合併） | 2026-12-09 | | #35 | #35 已合併（2026-12-09）：唯讀 BUS 面板，與 M2.3 一起送審。完整 `events.py` 事件系統另拆為 M4.8；依原備註，M4.8 完成後本項才結案 |
| M4.5 | 匯流排延遲抖動 `bus.latency_jitter` + `system.seed`（race 可依 seed 改變） | 完成 | 楊凱鈞 | 張毓倫（review）、謝旻晏（review、合併） | 2026-12-03 | 2026-12-01 | #10 | D043；目前加在暫時性 Bus 的 DMEM 交易上，接 cache（M4.1）時改為每次選中抽一次 |
| M4.6 | `config.py` 的 `bus.c2c_latency`（由 `l1d` 移來）、`bus.upgrade_latency` | 完成 | 楊凱鈞 | | 2026-12-06 | 2026-12-06 | #19 | D036；只改 config 與 `test_config.py`，Bus 在 M4.1 接 cache 時才使用 |
| M4.7 | Hart 時序改為顯式狀態機、golden model 改為功能式（issue #24） | 完成 | 楊凱鈞 | 吳宗喬（D030 提出者，issue 中同意選項 C）、謝旻晏（合併；GitHub 上無 review 紀錄） | 2026-12-10 | 2026-12-08 | #25 | D062 取代 D030、D031、D058 第 (1) 點的保留理由；`hart.py` 不再用 generator，`bus.py` / `memory.py` 刪掉時序；`test_timing.py` 改為 cache 模式並對照 architecture.md §3.1 狀態表；cache 模式 cycle 數不變 |
| M4.8 | `rvcoh/events.py` 完整事件系統（由 M4.4 拆出） | 未開始 | | | | | | 原屬 M4.4；待 M4.4 BUS 面板（#35）合併後另開 PR 實作 |
| M4.9 | #23 review 的三點後續修正（D081） | 進行中 | 楊凱鈞 | | 2026-12-11 | | #51 | stats / classifier 必須成對；`WAIT_BUS` 時拒絕 `Hart.reset()` 並刪除 `BusRequest.cancelled`；達 `max_cycles` 後 `step()` 不再前進。原修正（2026-12-08）沒推上 GitHub，在 #25 之後的 main 上重做 |
| M5.1 | A 擴充：LR/SC、AMO、FENCE | 暫停 | | | | | | D072：移到選做（M8），主線完成後才做；FENCE 已在 M1.4 / M1.5 實作 |
| M5.2 | `rvcoh.h` lock / barrier | 暫停 | | | | | | D072：移到選做（M8），主線完成後才做；依賴 M5.1 |
| M5.3 | MESI：`mesi.md` + `mesi.py` + 測試 | 完成 | 楊凱鈞 | 謝旻晏（合併；GitHub 上無 review 紀錄） | 2026-12-10 | 2026-12-08 | #26 | `test_mesi.py` 直接讀 `mesi.md` 表格逐列比對（D054）；E 不供應資料（D038）、`E` 寫入當場變 `M` 不上匯流排；`System` 可選 `protocol: MESI`，S4 的省下 `BusUpgr` 與 two_harts / hello_harts 的 golden 比對有整合測試。預設 protocol 仍為 MSI（D057），改預設另開決策 |
| M5.4 | MOESI：`moesi.md` + `moesi.py` + 測試 | 完成 | 楊凱鈞 | | 2026-12-14 | 2026-12-14 | #43 | |
| M6.1 | S1 MSI 基本 | 未開始 | | | | | | |
| M6.2 | S2 False sharing vs. padding | 未開始 | | | | | | GUIDE 要寫明 padding 為 64 bytes（D014），line size > 64 時失效（config 不警告，D059） |
| M6.3 | S3 Spinlock TAS vs. TTAS | 暫停 | | | | | | D072：移到選做（M8），主線完成後才做；依賴 M5.1、M5.2 |
| M6.4 | S4 MSI vs. MESI | 未開始 | | | | | | |
| M6.5 | S5 MESI vs. MOESI | 未開始 | | | | | | |
| M6.6 | S6 L1 容量 | 未開始 | | | | | | |
| M6.7 | UI 打磨：高亮、圖例、事件句子 | 未開始 | | | | | | |
| M6.8 | 矩陣乘法教學情境（`programs/scenarios/matmul/`：false sharing + `race.elf` 對照） | 完成 | 張毓倫 | 楊凱鈞（review、合併） | 2026-12-09 | 2026-12-09 | #36 | 分支名沿用已開 PR 的 `pr/matmul-demo`；32B L1 報告專用設定（不改系統預設），兩支 ELF 以 xPack GCC 15.2.0-1 編譯並通過相對路徑 DWARF 測試 |
| M7.0 | `run_headless`、`programs/workloads/` | 完成 | 楊凱鈞 | | 2026-12-14 | 2026-12-14 | #42 | 驗證前置；只需支援 M7.1、M7.2、M7.5、M7.7 用到的參數（D072）。`run_headless`、CLI `--headless`、`experiments/common.py`（MET-6 輸出）、workload 參數慣例（D078）；MET-8 不加 ROI（D077）。各 workload 隨使用它的 RQ 一起加入 |
| M7.1 | RQ1 False sharing（趨勢驗證） | 完成 | 楊凱鈞 | | 2026-12-15 | 2026-12-15 | #44 | README 的限制段落寫明 padding 為 64 bytes、line size 只掃 16 / 32 / 64（D014、D059） |
| M7.2 | RQ2 Protocol 比較（趨勢驗證） | 完成 | 楊凱鈞 | | 2026-12-15 | 2026-12-15 | #46 | 只用 S4、S5 的程式（D072）；MOESI 由 M5.4（#43）提供 |
| M7.3 | RQ3 Lock 寫法 | 暫停 | | | | | | D072：移到選做（M8），主線完成後才做；依賴 M5.1、M5.2 |
| M7.4 | RQ4 核心數擴展 | 暫停 | | | | | | D072：移到選做（M8），主線完成後才做 |
| M7.5 | RQ5 L1 容量 → miss 組成（趨勢驗證） | 完成 | 楊凱鈞 | | 2026-12-15 | 2026-12-15 | #45 | README 的限制段落須註明採真正的 LRU 與對 4-way 的影響（D040），以及 coherence miss 採「coherence 優先」的定義（D041） |
| M7.6 | `docs/report/` 驗證報告 | 完成 | 楊凱鈞 | | 2026-12-16 | 2026-12-16 | #48 | D072：正確性驗證 + RQ1、RQ2、RQ5 趨勢驗證。`validation_report.md`；VAL-6、VAL-7 待 M7.8 完成後補進第 3 節 |
| M7.7 | 正確性驗證 `experiments/val_correctness/`（VAL-1～VAL-7 通過表與涵蓋率表） | 完成 | 楊凱鈞 | | 2026-12-15 | 2026-12-15 | #47 | D072、D076；彙整既有測試，另跑「程式 × protocol × `l1d.size` × line size × assoc」組合；M7.8 加入 VAL-6、VAL-7 與涵蓋率表（同一個 `run.py`） |
| M7.8 | VAL-6 故障注入、VAL-7 隨機壓力測試與轉移表涵蓋率 | 完成 | 楊凱鈞 | 張毓倫（#40 的故障注入與隨機壓力測試） | 2026-12-17 | 2026-12-17 | #49 | D076、D079；改寫並拆分 #40（張毓倫）：10 個 mutant（觸發後 425 次抓到 424 次）、4 核壓力測試 600 次零違規、壓力測試涵蓋三個 protocol 全部可能發生的列（MSI 16、MESI 22、MOESI 28）；不納入 litmus。checker 看不到未被讀到的舊資料，壓力測試另加「每條有效 line = 影子記憶體」的嚴格檢查（0 次違反），升級為 checker 正式檢查與否待決定 |
| M7.9 | checker 加入「每條有效 cache line 都等於影子記憶體」的每 cycle 檢查 | 完成 | 楊凱鈞 | | 2026-12-17 | 2026-12-17 | #50 | D080（取代 D079 第 6 點的待決定）：`check_states()` 每 cycle 加查 line 內容；M7.8 的壓力測試改由 checker 檢查，實驗端的嚴格檢查移除 |
| M8.1 | 雙畫面對照模式 | 未開始 | | | | | | 選做 |
| M8.2 | Coherence miss 細分 true / false sharing | 未開始 | | | | | | 選做 |
| M8.3 | `l1d.replacement` 替換策略選項（LRU / PLRU） | 未開始 | | | | | | 選做；主線採真正的 LRU（D040），PLRU 用於 RQ5 的 4-way 敏感度比較 |
| M8.4 | Cache 可插拔替換策略介面 | 完成 | 謝旻晏 | 楊凱鈞（review） | 2026-12-04 | 2026-12-04 | #15 | 2026-12-04 依 review 修正（D055）；保留預設 LRU，支援注入策略。YAML 選項與 PLRU 屬 M8.3 |

---

## 7. 驗證策略

1. **ISA 測試**：`programs/isa_tests/` 每類指令一支小程式，跑完檢查暫存器 / 記憶體期望值。
2. **Cache 單元測試**：set/tag 計算、LRU、write-back；用 `pytest.mark.parametrize` 跑多組 `l1d.size`、`line_size`、`assoc`、`dmem.size`。
3. **Protocol 轉移表測試**：逐列對照 `docs/protocols/<p>.md`。
4. **Invariant checker**：每 cycle 檢查同一條 line 最多一個 M/E（MOESI 另含最多一個 O）、有 M/E 時其他核必為 I；每次 load 檢查讀到的值等於最後寫入值；每 cycle 檢查每條有效 line 的內容都等於最後寫入值（D080）。checker 不寫死狀態名稱，以 protocol 介面推導「可寫」與「dirty」（cache_and_bus.md §3.10）。
5. **Golden model**：同一程式關掉 cache（直接讀寫 DMEM）執行，最終 DMEM 必須一致（有 cache 的一方用「cache 優先」的 debug read 讀出，dirty 資料可能還在 cache 裡）。**只適用於最終結果與執行交錯無關的程式**：各核只寫自己的區域，或共享資料只做可交換的更新（例如用 lock / AMO 保護的計數器累加）。結果取決於誰先搶到 lock 的程式（例如依取得順序寫入陣列）不做 golden 比對，只靠第 4 點的 checker。每支測試程式在註解標明是否適用。
6. **情境回歸**：每個 scenario 的關鍵統計（bus 交易數等）存成期望值，改程式後比對。
7. **Miss 分類測試**：手工構造存取序列（例：直接映射下兩個位址輪流存取 → conflict），檢查分類結果。
8. **實驗合理性檢查**：每個 RQ 先寫下預期趨勢（例：padding 後 coherence miss 應接近 0），結果違反預期時先懷疑模擬器 bug，查清楚才寫結論。
9. **Checker 故障注入**：故意植入錯誤的資料或 protocol bug，確認 checker 會抓到（§1.4 VAL-6）。
10. **隨機壓力測試與轉移表涵蓋率**：多核隨機存取少數共享 line，checker 零違規，並依 §1.4 VAL-7 記錄可達列的覆蓋與缺口。

---

## 8. 風險與對策

| 風險 | 對策 |
|---|---|
| GCC 產生意料外的指令或段（.sdata、memcpy 呼叫） | 固定編譯參數（§2.5）；runtime 提供 memset/memcpy；loader 遇到不認得的段明確報錯 |
| 程式碼為了功能逐漸變得難讀 | §5 風格規則寫進 AGENTS.md；每個里程碑結束檢查檔案行數 |
| 畫面塞不下（核心多、cache 大） | 預設 2 核、小 cache；cache_panel 只列有效 line 並支援捲動；3～4 核時一核詳細 + 其他核摘要（D064） |
| C 編譯器把共享變數最佳化掉，demo 看不到現象 | 共享變數一律 `volatile`；GUIDE 附上反組譯片段 |
| AI 協作時上下文爆掉 | 見 AGENTS.md 讀取規則與 `.claude/settings.json` |
| 多人同時做同一件事、或改同一個檔案 | 開工先在 §6.1 認領並開 draft PR；介面先寫進 `architecture.md` 再分工；PR 保持小 |
| 合併衝突（尤其 `.elf`、STATUS、追蹤表） | 送 PR 前 rebase 到最新 `main`；`.elf` 衝突一律重編；規則見 AGENTS.md |
| Windows 換行（CRLF）造成整檔 diff | `.gitattributes` 統一 LF |
| 有人做完但沒人知道 / 進度表過時 | PR 模板檢查清單含「已填追蹤表」；reviewer 沒看到就不核准 |
| 簡化時序讓研究結論被質疑 | 只做相對比較；§1.4 限制寫進報告；延遲參數做一次敏感度測試（改變 memory latency 看結論是否不變） |
| Python 跑 8 核參數掃描太慢 | headless 模式關掉事件文字與 checker；workload 迭代次數可調；掃描可多行程平行（`multiprocessing`，只在 experiments/ 使用） |

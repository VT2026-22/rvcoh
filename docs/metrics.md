# 統計指標定義

> **狀態：定稿**——MET-1～MET-10 定案（D041、D045～D053）；MET-8 不加 ROI（D077）。
> **讀者：** 寫 `stats.py`、`miss_classifier.py`、`experiments/*/` 的人。
> **上層文件：** PLAN §1.4、§2.6、§2.7；計數時點依 [cache_and_bus.md](cache_and_bus.md) §3（D034～D042）。
> **所有 RQ 共用本文件的定義**：不同人做的 RQ 結果才能互相比較。新增或修改指標要在同一個 PR 更新本文件；有取捨的另記 DECISIONS。

---

## 1. 指標表
「層級」：hart = 每核一份；bus = 整條匯流排一份；system = 整次執行一份；衍生 = 由其他欄位算出，不另外計數。「備註」中的 MET-n 指出定義的出處（§2）。

| 指標 | 層級 | 定義 | 備註 |
|---|---|---|---|
| `cycles` | system | 模擬停止時的全域 cycle 數（全部 exit，或達到上限） | 依 platform.md PF-2；MET-9 |
| `finished` | system | 所有核都以 exit code 0 結束 | MET-9 |
| `exit_cycle` | hart | 該核 ECALL exit 完成（write-back）的 cycle；未 exit 留空 | MET-9 |
| `exit_code` | hart | ECALL exit 的結束碼；未 exit 留空 | MET-9 |
| `instructions` | hart | 完成（write-back）的指令數 | miss 後只重新存取 L1、不重新執行（cache_and_bus.md §3.3），不會重複計數 |
| `loads` / `stores` | hart | 一般 load / store 指令數 | |
| `atomics` | hart | LR、SC、AMO 指令數 | 與 loads/stores 分開計 |
| `sc_failures` | hart | SC 失敗次數 | RQ3 |
| `hits` / `misses` | hart | 第一次存取 L1 時 hit / miss 的次數（重新存取不計） | 與 `upgrades` 三者互斥，總和 = L1 存取總數（cache_and_bus.md §3.9） |
| `upgrades` | hart | 第一次存取時 line 在（非 `INVALID`）但需要上匯流排的次數 | 不算 miss（MET-1）；排隊中被 invalidate、選中時變 `BusRdX` 的仍記 upgrade（§3.5） |
| `miss_cold` / `miss_capacity` / `miss_conflict` / `miss_coherence` | hart | `MissClassifier` 的分類，四項總和 = `misses` | 判斷順序與邊界情況見 cache_and_bus.md §3.9 |
| `invalidations_received` | hart | 本核的 line 因 **snoop** 由非 `INVALID` 變成 `INVALID` 的次數（evict 不算） | MET-2 |
| `writebacks_evict` | hart | evict dirty victim、送出 `WriteBack` 的次數 | MET-3 |
| `writebacks_snoop` | hart | 被 snoop 時 `on_snoop` 回傳 `write_back = true`、把 line 寫回 DMEM 的次數 | MET-3；只供應不寫回（例：`M` 收到 `BusRdX`、MOESI 的 `O`）不算 |
| `stall_queue_cycles` | hart | 請求排隊到被選中的 cycles 加總 | MET-4；反映競爭 |
| `stall_bus_cycles` | hart | 被選中到交易完成的 cycles 加總（= 自己那筆交易的匯流排忙碌 cycles） | MET-4；反映延遲 |
| `mark_cycles[id]` | hart | 每對 `mark_begin` / `mark_end` 的經過 cycle 數（含 stall） | RQ3 的 lock 取得延遲；ecall 編號見 platform.md PF-1b；輸出到 `marks.csv`（MET-6）；同一核同一編號未結束又 begin、或 end 沒有對應的 begin → 模擬器報錯；停止時未結束的標記不輸出 |
| `tx_BusRd` / `tx_BusRdX` / `tx_BusUpgr` / `tx_WriteBack` | bus | 被選中、實際送出的各種交易次數 | 依選中時的種類計（§3.5 兩層統計） |
| `c2c_transfers` | bus | 有 cache 回傳 `supply_data = true` 的交易次數 | RQ2；只可能是 `BusRd` / `BusRdX`（§3.6） |
| `invalidations_caused` | bus | 所有交易造成的 invalidation 總數 | MET-2 |
| `busy_cycles` | bus | 匯流排有交易進行中的 cycle 數 = 每次選中的忙碌 cycles 加總 | §3.4；含 `WriteBack` 段，開啟延遲抖動時含抖動（D043）；達到上限停止時見 MET-9 |
| `bus_utilization` | 衍生 | `busy_cycles / cycles` | RQ4；`cycles` 為 0 時留空 |
| `tx_per_instruction_all` | 衍生 | `tx_BusRd + tx_BusRdX + tx_BusUpgr + tx_WriteBack`，除以所有 hart 的 `instructions` 總和 | RQ4；MET-5 |
| `tx_per_instruction_coherence` | 衍生 | `tx_BusRd + tx_BusRdX + tx_BusUpgr`，除以所有 hart 的 `instructions` 總和 | RQ4；MET-5 |

**不計入任何統計的存取：** debug read（UI 檢視、ECALL write 讀 buffer，cache_and_bus.md §3.8）、miss 完成後的重新存取（§3.3）、IMEM fetch。
**stack 存取照常計入**，不另外區分（MET-7）。

## 2. 決定

### MET-1 「升級」算不算 miss
- **規格：** 不算。第一次存取時 line 在（非 `INVALID`）但需要上匯流排，記為 `upgrades`；hit / miss / upgrade 三者互斥（cache_and_bus.md §3.9）。
- **狀態：** 定案（D041）

### MET-2 Invalidation 的計數方向
- **問題：** 一次 `BusRdX` / `BusUpgr` 可能同時 invalidate 多個 cache，要記「誰被打掉」還是「誰打掉別人」。
- **規格：** 兩者都記。
  - `invalidations_received`（hart）：本核的 line 因 snoop 由非 `INVALID` 變成 `INVALID` 時加 1，與 `MissClassifier.record_invalidate()` 在同一個時點呼叫。evict 不算。
  - `invalidations_caused`（bus）：每次選中時，被這筆交易 invalidate 的 cache 數加總。
  - 兩者總和必須相等（§3 交叉檢查 3）。
- **狀態：** 定案（D045）

### MET-3 Write-back 分開計
- **問題：** 寫回 DMEM 有兩個來源：evict dirty victim（送出 `WriteBack` 交易，佔用匯流排 `dmem.latency`，§3.4），以及 snoop 時順便寫回（不是獨立交易，不額外計時）。
- **規格：** 分開記 `writebacks_evict` 與 `writebacks_snoop`（§1）。`writebacks_snoop` 只算 `write_back = true`；只供應資料不寫回的情況記在 `c2c_transfers`。`tx_WriteBack` 必等於各核 `writebacks_evict` 總和（§3 交叉檢查 4）。
- **用途：** RQ2 的 S5（MESI → MOESI）看的是 `writebacks_snoop` 降低：MESI 的 `M` 收到 `BusRd` 要寫回，MOESI 改由 `O` 供應而不寫回。
- **狀態：** 定案（D046）

### MET-4 Stall cycles 拆成兩項
- **問題：** 依 §3.4，請求方 stall 的時間 = 排隊等待 + 匯流排忙碌 cycles。
- **規格：** 每核記 `stall_queue_cycles` 與 `stall_bus_cycles`，不另外輸出總數（相加即得）。一次 miss / upgrade：
  - `stall_queue_cycles` += 被選中的 cycle − 排隊的 cycle；
  - `stall_bus_cycles` += 交易完成的 cycle − 被選中的 cycle（含 `WriteBack` 段與抖動）。
  - 例：§3.2 範例 c10 排隊並被選中、c30 完成 → queue 0、bus 20；若 c15 才被選中 → queue 5、bus 20。
- 只需在排隊、選中、完成三個時點各記一次 cycle。由此得到 §3 交叉檢查 8、9，可用來測 `stats.py` 與 System 的時序。
- **狀態：** 定案（D047）

### MET-5 RQ4 的「每條指令的匯流排交易數」
- **規格：** 兩個衍生欄位都輸出：`tx_per_instruction_all`（含 `WriteBack`，反映匯流排實際負載）與 `tx_per_instruction_coherence`（只算 `BusRd` / `BusRdX` / `BusUpgr`，排除主要由容量決定的寫回）。報告中說明兩者差異。
- **注意：** 分母是所有核的 `instructions`。spin loop（等 lock、等 barrier）會灌大分母，讓比值看起來變小；RQ4 的 workload 應避免長時間 spin。
- 若所有 hart 的 `instructions` 總和為 0，`runs.csv` 的 `tx_per_instruction_all` 與 `tx_per_instruction_coherence` 欄位留空。分母大於 0 時照常計算。
- **狀態：** 定案（D048）

### MET-6 CSV 與 metadata 格式
- **規格：** 一次 `experiments/rqN_*/run.py` 執行，輸出到 `results/rqN/`，三個長表（tidy）CSV 以 `run_id` 連結，另加一份 metadata：
  - `runs.csv`：一次執行（一組參數）一列。欄位 = `run_id` + `workload`（ELF 路徑）+ 實驗自訂的標籤欄 + `param.*`（workload 參數，D078）+ 攤平的**完整** config（`system.protocol`、`l1d.size`、`system.seed`…，合併預設值後的所有欄位，大小與延遲用解析後的整數）+ system / bus 指標 + 衍生指標 + hart 指標的總和（`total.hits`…）+ `exit_codes`（各核結束碼，空白分隔）+ `cross_check_errors`（§3 未通過的項目，空白 = 全部通過）。
  - `harts.csv`：一核一列 = `run_id`、`hart` + 各 hart 指標。
  - `marks.csv`：一個標記一列 = `run_id`、`hart`、`id`、`begin_cycle`、`end_cycle`。標記的 ecall（PF-1b）屬 M5.2 選做，主線只輸出表頭。
  - `meta.json`：git commit、工作目錄有沒有未 commit 的修改、執行開始時間、Python 版本、`run.py` 的掃描參數。
- `run_id` 是整數，依 `run.py` 掃描參數的順序從 0 編號，與平行執行的完成順序無關。
- 自訂標籤與 `param.*` 欄位取所有執行記錄的聯集，依首次出現的順序加入表頭；某次執行缺少的值留空。
- 大部分 RQ 只需要 `runs.csv`；要看各核差異（RQ3 誰搶到 lock、S2 兩核互打）時再讀 `harts.csv`。
- 每一列的完整 config 都在 `runs.csv` 中，因此不另存 config 檔（config.md CFG-5）。開啟延遲抖動時 `system.seed` 一定在欄位中（D043）。
- **狀態：** 定案（D049）

### MET-7 Stack 存取不另外統計
- **規格：** stack 存取照常經過 L1、照常計入所有指標，不另記 `stack_accesses`。RQ5 README 註明 stack 會造成 cold / capacity miss（platform.md PF-5）。各核 stack 依 `line_size` 對齊、彼此不共用 line，不會產生 coherence 流量。
- 若 RQ5 結果顯示 stack 影響顯著，再另開決定加入（只需比較位址與該核 stack 範圍）。
- **狀態：** 定案（D050）

### MET-8 量測範圍
- **規格：** 主線只量整次執行（reset 到模擬停止），包括 `crt0`、初始化與印出結果。workload 應讓主迴圈夠長，使初始化的影響可以忽略。
- **不加量測區段（ROI）**（D077）：驗證只做相對比較，同一個 workload 在各組參數下的初始化成本相同。若之後真的需要，只新增 `roi.*` 欄位，不改既有欄位。
- **狀態：** 定案（D051、D077）

### MET-9 `cycles` 與各核結束時間
- **規格：**
  - `cycles` = 模擬停止時的全域 cycle（與 `System.cycle` 相同）。
  - 每核另記 `exit_cycle`、`exit_code`，未 exit 留空。`exit_cycle` 用 `System.cycle` 的編號：reset 後為 0，第一個執行的 cycle 是 1，所以一路沒有空檔的核，`exit_cycle` 恰好等於它所有指令花掉的 cycles（§3 交叉檢查 8）。
  - `finished` = 所有核都以 exit code 0 結束。實驗分析時預設只取 `finished = true` 的列，避免把卡住或出錯的執行算進平均。
  - 達到 cycle 上限時可能還有交易在途：`busy_cycles` 只算到停止的 cycle 為止（在途交易算已經過的部分），維持 `busy_cycles` ≤ `cycles`。
  - 請求方的 `stall_queue_cycles` / `stall_bus_cycles` 只在該段**結束時**（被選中、交易完成）才累加；停止時仍在排隊或在途的請求不計入。因此交叉檢查 9 只在 `finished` 時成立。
- **狀態：** 定案（D052）

### MET-10 開啟延遲抖動時的重複執行
- **規格：**
  - 實驗預設不開抖動（D043）。
  - 若某個 RQ 開啟抖動，每組參數至少跑 5 個 seed；CSV 保留每次執行的原始列（含 `system.seed`），彙總只在 `plot.py` 做，圖上畫平均值並標出最小～最大範圍。
  - 該 RQ 的 README 寫明 seed 範圍與抖動大小。
- **狀態：** 定案（D053）

## 3. 交叉檢查（`stats.py` 的測試）
以下關係由已定案的規格推得，`stats.py` 與整合測試應逐條驗證。

1. `hits + misses + upgrades` = 第一次存取 L1 的總數 = `loads + stores`（A 擴充後依 ISA-4 加上 atomics 的存取次數）。只對已 exit 的核檢查：存取在第一次存取時就計數，指令要到 write-back 才計數，停止時 stall 中的那條指令會讓兩邊差 1。
2. `miss_cold + miss_capacity + miss_conflict + miss_coherence` = `misses`。
3. 所有核的 `invalidations_received` 總和 = `invalidations_caused`（MET-2）。
4. `tx_WriteBack` = 所有核的 `writebacks_evict` 總和（§3.4：`WriteBack` 單獨計為一筆交易）。
5. `tx_BusRd + tx_BusRdX + tx_BusUpgr + pending_requests` = 所有核的 `misses + upgrades` 總和。`pending_requests` 為停止時仍在佇列中、尚未被選中的請求數，僅用於交叉檢查。已選中但尚未完成的請求已計入交易數。佇列為空時，`pending_requests = 0`。
6. `c2c_transfers` ≤ `tx_BusRd + tx_BusRdX`；`writebacks_snoop` 總和 ≤ `c2c_transfers`（§3.6：`BusUpgr` 不供應；寫回必伴隨供應）。
7. `busy_cycles` ≤ `cycles`（達到上限停止時也成立，MET-9）。
8. 每核 `exit_cycle` = 該核各指令基本 cycles 總和 + `stall_queue_cycles` + `stall_bus_cycles`（MET-4、MET-9）。
9. `finished` 時，所有核的 `stall_bus_cycles` 總和 = `busy_cycles`：每次選中的忙碌 cycles（含 `WriteBack` 段與抖動）只屬於被選中的那個請求方，匯流排沒有不屬於任何核的忙碌時間。
10. `system.check_invariants` 開或關，所有指標完全相同（cache_and_bus.md §3.10）。

## 4. System 整合與讀取統計

- 有 cache 時，`System.stats` 已接收 Hart / SnoopBus 的事件；每個 `step()`（含拋錯）結尾更新 `cycles` 與在途 bus busy 快照。`run(steps)` 可暫停後續跑，快照不會重複累加 busy cycles；queue / bus stall 仍依 MET-9 在該段完成時才計入。
- `system.stats.to_dict()` 讀系統／匯流排／總計，`hart_rows()` 讀各核，`check_consistency()` 回傳交叉檢查錯誤清單（空 list 表示通過）。`run_headless()` 與 CLI `--headless` 執行到結束並讀取這些結果；CSV 由 `experiments/common.py` 依 MET-6 輸出（M7.0）。
- `instructions` 在成功 write-back 時計數，含 ECALL exit；失敗的指令不 retire。ECALL write 的 debug read 不計為 load、不影響 miss 分類；eviction 的 `WriteBack` 與 snoop write-back 分開統計。
- 關閉 Checker 仍保留 Stats / MissClassifier。無 cache 的 `use_cache=False` 僅作獨立功能 golden model，`stats=None`，不把直接 DMEM 存取偽記成 L1 hit / miss。
- 初始測資應放入 ELFImage 再建立 System，確保 Checker 的影子記憶體包含初值；執行中直接改 `system.dmem` 不會同步 Checker。重新量測請建立新 System；單核 reset 不是整個 run 的 reset。Hart 等匯流排時不能 reset（D081），所以 Stats 不會留下沒有後續的排隊紀錄。`Hart` 的 `stats` 與 `classifier` 必須一起給：miss 一定要帶分類（§3 交叉檢查 1、2）。
- 整合測試覆蓋 §3 的交叉檢查、不同 cache 大小／line size／assoc、延遲抖動、Checker 開關、分段續跑與多 cycle 指令；golden 比對僅使用不依賴跨核交錯順序的案例。

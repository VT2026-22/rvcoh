# 統計指標定義

> **狀態：骨架**——「待決定」項目討論中。M3.2（`stats.py`）前出初版，M7 開始前定稿。定案後把該項改寫成規格；有取捨的另記 DECISIONS。
> **讀者：** 寫 `stats.py`、`miss_classifier.py`、`experiments/*/` 的人。
> **上層文件：** PLAN §1.4、§2.6、§2.7。
> **所有 RQ 共用本文件的定義**：不同人做的 RQ 結果才能互相比較。新增或修改指標要在同一個 PR 更新本文件。

---

## 1. 指標表（草案）
「層級」：hart = 每核一份；bus = 整條匯流排一份；system = 整次執行一份。

| 指標 | 層級 | 定義 | 備註 |
|---|---|---|---|
| `cycles` | system | reset 到最後一核 exit 的 cycle 數 | 依 platform.md PF-2 |
| `instructions` | hart | 執行完成的指令數；stall 後重新執行只算一次 | |
| `loads` / `stores` | hart | 一般 load / store 指令數 | |
| `atomics` | hart | LR、SC、AMO 指令數 | 與 loads/stores 分開計 |
| `sc_failures` | hart | SC 失敗次數 | RQ3 |
| `hits` / `misses` | hart | 第一次存取 L1 時 hit / miss 的次數（重新存取不計） | 與 `upgrades` 三者互斥，總和 = L1 存取總數（cache_and_bus.md §3.9） |
| `upgrades` | hart | 第一次存取時 line 在（非 `INVALID`）但需要上匯流排的次數 | 不算 miss（MET-1） |
| `miss_cold` / `miss_capacity` / `miss_conflict` / `miss_coherence` | hart | 依 PLAN §2.6 分類，四項總和 = `misses` | 判斷順序與邊界情況見 cache_and_bus.md §3.9 |
| `invalidations_received` | hart | 本核的 line 因 snoop 變成 `INVALID` 的次數 | MET-2 |
| `writebacks_evict` | hart | evict 時寫回 DMEM 的次數 | MET-3 |
| `writebacks_snoop` | hart | snoop 時寫回 / flush 的次數 | MET-3 |
| `stall_cycles` | hart | 等匯流排的 cycle 數 | MET-4 |
| `mark_cycles[id]` | hart | 每對 `mark_begin` / `mark_end` 的經過 cycle 數（含 stall） | RQ3 的 lock 取得延遲；platform.md PF-1 |
| `tx_BusRd` / `tx_BusRdX` / `tx_BusUpgr` / `tx_WriteBack` | bus | 各種交易次數 | |
| `c2c_transfers` | bus | 資料由其他 cache 供應的次數 | RQ2 |
| `invalidations_caused` | bus | 所有交易造成的 invalidation 總數 | 等於各 hart `invalidations_received` 總和，用來交叉檢查 |
| `busy_cycles` | bus | 匯流排有交易進行中的 cycle 數 | |
| `bus_utilization` | 衍生 | `busy_cycles / cycles` | RQ4 |
| `tx_per_instruction` | 衍生 | 匯流排交易總數 / 所有 hart 的 `instructions` 總和 | RQ4；分子見 MET-5 |

## 2. 待決定

### MET-1 「升級」算不算 miss
- **規格：** 不算。第一次存取時 line 在（非 `INVALID`）但需要上匯流排，記為 `upgrades`；hit / miss / upgrade 三者互斥（cache_and_bus.md §3.9）。
- **狀態：** 定案（D041）

### MET-2 Invalidation 的計數方向
- **建議：** 兩個方向都記，名稱寫明：`invalidations_received`（hart 層級，誰被打掉）與 `invalidations_caused`（bus 層級，總數），兩者總和必須相等，可當作自我檢查。
- **狀態：** 待決定

### MET-3 Write-back 是否分開計
- **建議：** 分開：`writebacks_evict`（容量造成）與 `writebacks_snoop`（coherence 造成）。RQ2 比較 MOESI 時，後者才是重點。
- **狀態：** 待決定

### MET-4 是否記錄 stall cycles
- **建議：** 記。成本很低，且是解釋「總 cycle 數為什麼變多」最直接的指標。
- **狀態：** 待決定

### MET-5 RQ4 的「每條指令的匯流排交易數」分子
- **選項：** A. 所有交易（含 `WriteBack`）。B. 只算 coherence 交易（`BusRd` / `BusRdX` / `BusUpgr`）。
- **建議：** 兩者都輸出（`tx_per_instruction_all`、`tx_per_instruction_coherence`），報告中說明差異。
- **狀態：** 待決定

### MET-6 CSV 與 metadata 格式
- **建議：**
  - 一次執行 = CSV 一列。欄位 = 攤平的 config（`l1d.size`、`system.protocol`…）+ 所有指標。
  - hart 層級指標同時輸出加總 `total.hits` 與各核 `hart0.hits`、`hart1.hits`…；核心數少於最大值時，多出的欄位留空。
  - metadata 另存同名 `*.meta.json`（git commit、工作目錄是否有未 commit 的修改、執行時間、Python 版本、合併後的完整 config）。CSV 保持純表格，pandas / Excel 直接讀。
- **狀態：** 待決定

### MET-7 Stack 存取是否另外統計
- **選項：** A. 不區分（簡單，與真實硬體一致）。B. 另記 `stack_accesses`，讓 RQ 可以扣除。
- **建議：** A，在 RQ5 README 註明 stack 會造成 cold / capacity miss（platform.md PF-5）。若 RQ5 結果顯示 stack 影響顯著再改 B。
- **狀態：** 待決定

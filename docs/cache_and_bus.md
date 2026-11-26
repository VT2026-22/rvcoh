# Cache 與匯流排設計

> **狀態：骨架**——「待決定」項目討論中。定案後把該項改寫成規格（刪掉選項，只留結論與理由）；有取捨的另記 DECISIONS。
> **讀者：** 寫 `cache.py`、`bus.py`、`protocols/`、`checker.py`、`miss_classifier.py` 的人。
> **上層文件：** PLAN §1.5、§2.1、§2.2、§2.6；D002（atomic bus）、D013（protocol 介面）。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 已定案（摘要）
- 每核一個 private L1 D-cache：set-associative、LRU、write-back + write-allocate；`size`、`line_size`、`assoc` 來自 config。
- Snooping bus：一次只處理一筆交易（atomic bus，沒有 transient state），請求以 round-robin 仲裁。
- Protocol 介面（D013）：`INVALID`、`on_cpu`、`on_fill`、`on_snoop`、`on_evict`。
- 匯流排交易：`BusRd`、`BusRdX`、`BusUpgr`（會被 snoop）；`WriteBack`（evict 寫回 DMEM，不被 snoop）。
- `shared` 訊號：snoop 前，任何**其他** cache 的該 line 狀態不是 `INVALID` 即為 true。

### 1.1 目前實作：暫時性 Bus（D032）
- 目前資料路徑為 `Hart → Bus → DMEM`；IMEM fetch 不經 Bus。
- Bus 立即轉送 request，可同時等待多筆、不設 outstanding 上限，不仲裁、不增加延遲；同 cycle 到期依送出順序完成。
- 等待使用 `yield`，與 DMEM 共用 request 狀態；每個 Hart 仍一次只等待一筆 memory request。
- **「一次一筆＋round-robin」保留為後續目標，尚未實作。** 目前只是 cache 接入前的暫時性方法，不取代上方設計，也不替 CB 待決規則定案。

## 2. 位址切分（規格）
32-bit 位址直接切成三段，tag 用完整位址的高位（不先減掉 DMEM 起始位址，學生對照反組譯比較直觀）：

```
num_sets    = l1d.size / (line_size × assoc)
offset_bits = log2(line_size)
index_bits  = log2(num_sets)

| tag (32 − index_bits − offset_bits) | index (index_bits) | offset (offset_bits) |
```

範例（預設 1 KiB、16 B line、2-way → 32 sets，offset 4 bits、index 5 bits）：
位址 `0x8000_0014` → offset `0x4`、index `1`、tag `0x40_0000`。

## 3. 待決定

### CB-1 匯流排交易在哪個 cycle 生效
- **問題：** 交易被仲裁選中後要等延遲（例如 20 cycles）。snoop、其他 cache 的狀態改變、資料搬移，是在「被選中那個 cycle」發生，還是「延遲結束」才發生？
- **選項：** A. 被選中時一次完成所有狀態改變與資料搬移，請求方再 stall 延遲 cycles（延遲只代表「請求方在等」）。B. 延遲結束才一起生效。
- **建議：** A。畫面上交易一出現就看得到其他核被 invalidate，因果關係最清楚；交易順序 = 被選中的順序，CB-5 的競爭情況也比較好推理。
- **狀態：** 待決定

### CB-2 同一個 cycle 內的執行順序
- **問題：** PLAN §2.1 的五個步驟中，第 2 步多顆 hart 的先後順序？hart 0 的 hit 寫入（如 MESI E→M 不上 bus）hart 1 同一 cycle 看得到嗎？
- **選項：** A. 固定 hart 0 → N 依序執行，前面的寫入後面立刻看得到。B. 每 cycle 輪替起始 hart。
- **建議：** A。確定性、好講解；公平性由匯流排 round-robin 負責（需要上 bus 的存取不受 hart 編號影響）。
- **狀態：** 待決定

### CB-3 Stall 結束後怎麼完成那條指令
- **選項：** A. 交易完成的**同一個 cycle**（第 1 步完成 → 第 2 步）重新執行該指令，此時必定 hit。B. 匯流排完成時直接把 load 結果寫進暫存器、PC 前進。
- **建議：** A。hart 不需要「等待中的 load」這種特殊路徑；同 cycle 重新執行，中間不會有其他交易插進來，所以保證 hit，不會 livelock。
- **狀態：** 待決定

### CB-4 各種交易的延遲
| 情況 | 建議延遲 | 說明 |
|---|---|---|
| L1 hit | 0（含在該指令的基本執行 cycles 內） | ISA-5：每指令獨立設定，stub config 暫皆為 1 cycle |
| `BusRd` / `BusRdX`，資料來自 DMEM | `dmem.latency` | |
| `BusRd` / `BusRdX`，資料來自其他 cache | `c2c_latency` | 同時更新 DMEM 不額外計時 |
| `BusUpgr`（不帶資料） | **新欄位** `bus.upgrade_latency`，建議 1 | 待決定是否新增欄位（見 config.md CFG-3） |
| `WriteBack`（evict） | `dmem.latency` | 與後續的 fill **依序**進行，總共 2 次延遲；不做 write-back buffer |
| snoop 時 flush（例：MSI 的 M 收到 BusRd） | 不額外計時 | 算在供應資料的 `c2c_latency` 裡 |
- **狀態：** 待決定

### CB-5 排隊中的請求過期、兩核同時 miss 同一條 line
- **問題：** hart 1 對 S 狀態的 line 寫入，排隊等 `BusUpgr`；還沒輪到它，hart 0 的 `BusRdX` 先被選中，把 hart 1 的 line invalidate 了。此時 `BusUpgr` 已經不對（hart 1 沒有資料了）。
- **選項：** A. 佇列只記 `(hart, address, op)`，**被選中時**才用該 line 當下的狀態重新呼叫 `on_cpu` 決定交易種類（`BusUpgr` 自然變成 `BusRdX`；若已有權限則取消）。B. 請求被 invalidate 時從佇列移除，hart 下一 cycle 重新執行。
- **建議：** A。從結構上消除「過期請求」，兩核同時 miss 同一條 line 也自然處理（後者被選中時重新判斷）。victim 的選擇與 `WriteBack` 也在被選中時才做。
- **狀態：** 待決定

### CB-6 誰供應資料
- **問題：** 多個 cache 都有該 line 時（例：MOESI 的 O + 數個 S），誰回答？
- **建議：** 由各 protocol 的 `on_snoop` 回傳 `supply_data` 決定：只有 M / O / E 會回 true，S 不供應（資料來自 DMEM）。依 invariant 最多一個 cache 回 true；若出現兩個 → checker 報錯。各 protocol 的具體規則寫在 `protocols/<p>.md`。
- **狀態：** 待決定

### CB-7 Miss 處理完整流程（write-allocate）
建議規格（被選中時執行）：
1. 該 line 已在 cache 且狀態非 `INVALID`（只是權限不足）→ 直接送 `on_cpu` 給的交易（通常 `BusUpgr`）。
2. 否則挑 victim：先挑狀態為 `INVALID` 的 way，沒有就挑 LRU。
3. `on_evict(victim.state)` 為 true → 先做 `WriteBack`。
4. 送 `BusRd`（讀）或 `BusRdX`（寫）→ snoop → `on_fill(bus_tx, shared)` 決定新狀態。
5. 交易完成的同 cycle，hart 重新執行該指令（CB-3），此時 hit。
- **狀態：** 待決定

### CB-8 LRU 更新規則
- **建議：** 本核的 hit 與 fill 更新 LRU；snoop **不**更新 LRU；被 invalidate 的 line 優先當 victim（見 CB-7 第 2 步）。
- **狀態：** 待決定

### CB-9 Miss 分類的邊界情況
- **問題：** (a) 寫到 S（只需升級權限）算 miss 嗎？(b) 影子 cache（全關聯 LRU）要不要跟著被 invalidate？(c) 一條 line 被 invalidate 後又因容量被擠掉，再存取算 coherence 還是 capacity？
- **建議：** (a) 不算 miss，另計 `upgrades`（見 metrics.md）。(b) 不跟著 invalidate：影子 cache 只反映「容量夠不夠」，每次本核存取（hit 或 miss）都更新。(c) 依 PLAN §2.6 的判斷順序，coherence 優先：本 cache 記一份「被 invalidate 過、還沒重新取回」的 line 集合，命中即為 coherence miss。
- **狀態：** 待決定

### CB-10 Checker 的「最後寫入值」
- **問題：** data-value invariant「讀到的值等於最後寫入值」中的「最後」依什麼順序？
- **建議：** 模擬器本身是循序執行的，「最後」= 模擬器實際執行寫入的順序。checker 維護一份影子記憶體 `last_written[address]`，每次寫入（hit 完成時）更新、每次 load 比對。
- **狀態：** 待決定

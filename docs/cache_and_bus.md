# Cache 與匯流排設計

> **狀態：定案**——CB-1～CB-10 已改寫成規格（§3，D034～D042）。之後要修改，照 AGENTS.md 在同一個 PR 更新本文件並追加 DECISIONS。
> **讀者：** 寫 `cache.py`、`bus.py`、`protocols/`、`checker.py`、`miss_classifier.py` 的人。
> **上層文件：** PLAN §1.5、§2.1、§2.2、§2.6；D002（atomic bus）、D013（protocol 介面）。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 已定案（摘要）
- 每核一個 private L1 D-cache：set-associative、預設真正的 LRU（見 §3.8）、write-back + write-allocate；`size`、`line_size`、`assoc` 來自 config。
- Snooping bus：一次只處理一筆交易（atomic bus，沒有 transient state），請求以 round-robin 仲裁（細節見 §3.5）。
- Protocol 介面（D013）：`INVALID`、`on_cpu`、`on_fill`、`on_snoop`、`on_evict`。
- 匯流排交易：`BusRd`、`BusRdX`、`BusUpgr`（會被 snoop）；`WriteBack`（evict 寫回 DMEM，不被 snoop）。
- `shared` 訊號：snoop 前，任何**其他** cache 的該 line 狀態不是 `INVALID` 即為 true。

### 1.1 目前實作（M4.1，D058）
- **有 cache（預設）：** `Hart → L1（cache.py）→ SnoopBus（snoop_bus.py）→ DMEM`，依本文件 §3 實作：每 cycle 順序 §3.1、選中時一次生效 §3.2、重新存取 §3.3、延遲與抖動 §3.4、每核一格佇列與 round-robin §3.5、§3.6 的 snoop 回應檢查、§3.7 的 miss 流程。IMEM fetch 不經 cache。
- **無 cache（`System(..., use_cache=False)`，golden model）：** `Hart.step()` → 直接 Bus → DMEM，每核每輪一整條指令、不計時間（D062）。
- M4.1 第三部分已接上 `Stats`、每核 `MissClassifier` 與可關閉的 `Checker`：第一次 L1 access 計數及分類，fill / snoop invalidation 更新分類；真正讀寫資料時檢查 load / 記錄 store，每 cycle 第 4 步檢查 coherence。miss 重試不重複計數。
- `system.check_invariants=false` 不建立 Checker、不複製影子記憶體，但照常統計與分類；無 cache 的 golden model 保持獨立，不建立這三種 cache 觀測元件。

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

## 3. 時序（規格）

### 3.1 一個 cycle 內的順序（CB-2，D034）
`System.step()` 每個 cycle 依下列順序執行，與 PLAN §2.1 一致：

1. **匯流排完成交易：** 進行中的交易延遲到期 → 請求方 hart 解除 stall。
2. **Hart 0 → N−1 依序執行：** 固定依編號，不輪替。load / store 先問自己的 L1：
   - hit：當場完成，包含不上匯流排的狀態改變（例如 MESI 的 E→M）。
   - miss 或需要升級權限：向匯流排排隊，hart stall。
3. **匯流排選中請求：** 匯流排空閒時（包含第 1 步剛完成），以 round-robin 選下一筆請求並立即生效（§3.2）。第 2 步剛排隊的請求同一個 cycle 就可能被選中；第 1 步完成與第 3 步選中可以在同一個 cycle，匯流排不會空一拍。
4. **Invariant checker** 檢查一次。
5. **Events** 交給 UI 顯示、計入統計。

說明：
- 第 3 步 snoop 造成的狀態改變，其他 hart **下一個 cycle** 才看到（它們本 cycle 的第 2 步已經執行過）。
- 同一個 cycle 內，hart 1 在第 2 步 hit 讀到舊值，hart 0 的 `BusRdX` 在第 3 步才被選中：等於 hart 1 的讀排在 hart 0 的寫之前，是合法的循序順序（每核都是 blocking、in-order）。
- 「hart 0 的 hit 寫入，hart 1 同一個 cycle 看不看得到」不需要特別處理：hart 0 能 hit 寫入代表它是 M / E，依 invariant hart 1 必為 `INVALID`，只能排隊，最早在第 3 步被選中，此時 snoop 到的就是 hart 0 剛寫入的值。
- 公平性由匯流排 round-robin 負責。hit 之間不競爭任何資源，固定編號順序不會造成不公平。

### 3.2 交易在被選中時生效（CB-1，D034）
- 交易被選中的那個 cycle **一次完成**：snoop、其他 cache 的狀態改變與 flush、需要時的 `WriteBack`、請求方 line 的資料與新狀態（`on_fill`）；內部順序見 §3.7。
- 之後請求方 stall 該交易的延遲（§3.4）。延遲期間匯流排**保持忙碌**，不選中新交易（atomic bus，D002）；延遲不再改變任何 cache 狀態，只代表「請求方在等、匯流排被佔用」。
- 第 t cycle 被選中、延遲 L 的交易，在第 t + L cycle 的第 1 步完成。
- DMEM 延遲只由匯流排算進忙碌 cycles（§3.4），SnoopBus 在選中時直接讀寫 DMEM：atomic bus 下只有匯流排會寫 DMEM，延遲期間 DMEM 不會改變，讀取時點不影響任何結果。
- 關閉 cache 的路徑（golden model，PLAN §7）不計時間，見 [architecture.md](architecture.md) §3（D062）。
- **UI：** 請求方的 line 在 stall 期間已經是新狀態，畫面標示「fill 中」。真實硬體這段期間有 transient state（例如 IS_D），本專案依 D002 省略。
- **為什麼不是延遲結束才生效：** 真實 snooping bus 在請求廣播時就 snoop / invalidate，資料才晚到。延到結束才生效，會讓其他核多 hit L 個 cycle，coherence miss 與 cycle 數偏離真實行為，畫面上的因果也延後出現。

範例（指令基本 cycles C = 1、DMEM 延遲 L = 20，hart 1 原本持有該 line 的 S）：
```
c10 ② hart 0 執行 lw → miss，排隊、stall
    ③ 匯流排空閒 → 選中 BusRd：snoop（hart 1 S→I）、fill hart 0 的 line、改狀態；匯流排忙到 c30
c30 ① 交易完成，hart 0 解除 stall
    ② hart 0 重新存取 L1 → hit，寫回暫存器（§3.3）
    ③ 匯流排已空閒，可在同一個 cycle 選中下一筆
c31 hart 0 開始下一條指令
```
一次 miss 共 C + L = 21 cycles。

### 3.3 Stall 結束後完成那條指令（CB-3，D035）
- 指令開始時 fetch / decode / execute 只做一次，位址與 store 的值存在 `pending_result`；基本執行 cycles 結束的那個 cycle 才存取 L1。
- miss 時 hart 排隊、stall。交易完成的**同一個 cycle**（第 1 步完成 → 第 2 步），hart 用 `pending_result` 的位址與值**只重新存取一次 L1**，此時必定 hit，接著寫回、PC 前進；下一個 cycle 才開始下一條指令。
- **不重新 fetch / decode / execute，基本 cycles 不重算**：一次 miss 共 C + L cycles（§3.2 範例）。需要先 `WriteBack` 的 miss 依 §3.4 計時，完成方式相同。
- **為什麼必定 hit：** line 在被選中時就已填好（§3.2）；到交易完成為止，匯流排被這筆交易佔住，沒有其他交易能 snoop 這條 line，請求方自己在 stall 也不會 evict 它。因此不需要重試機制，也不會 livelock。
- **為什麼重新存取 L1，而不是由匯流排直接寫暫存器：** hit 路徑完成 load 取值與 sign extension、store 寫入 line，以及 checker 的最後寫入值（§3.10）。Bus 不必碰 hart 的暫存器。M5 的 AMO 同樣在 hit 路徑上一次完成讀－改－寫。

**統計規則：**
- 一條指令的 hit / miss 只在**第一次**存取 L1 時判定與計數；miss classifier 的影子 cache 也只在這時更新。
- 重新存取那一次**不計入任何統計**（不算 hit）。若有安裝新 line，替換策略在 fill 時更新；若只有升級原有 line，則在重試成功時更新（§3.8）。
- `metrics.md` 的 hits / misses 定義須與此一致（M3.5）。

### 3.4 各種交易的延遲（CB-4，D036）
| 情況 | 延遲 | 說明 |
|---|---|---|
| L1 hit | 0 | 含在該指令的基本執行 cycles 內（ISA-5） |
| `BusRd` / `BusRdX`，沒有 cache 供應資料 | `dmem.latency` | |
| `BusRd` / `BusRdX`，有 cache 供應資料 | `bus.c2c_latency` | 誰供應由 `on_snoop` 的 `supply_data` 決定（§3.6，只有 M、O 會供應）。供應時若同時寫回 DMEM（例：MSI / MESI 的 M 收到 `BusRd`），不額外計時 |
| `BusUpgr`（只廣播位址，不帶資料） | `bus.upgrade_latency` | 預設 1 |
| `WriteBack`（evict） | `dmem.latency` | 與同一次 miss 的 fill **在同一次選中內**依序進行（見下） |
| snoop 時 flush | 0 | 算在供應資料的 `bus.c2c_latency` 裡 |

- **每筆交易至少佔 1 cycle**：依 §3.1，第 t cycle 被選中的交易在第 t + L cycle 才完成，L = 0 不成立；匯流排忙碌比例（RQ4）也靠這點才量得出來。三個延遲欄位都驗證 ≥ 1（config.md）。
- **WriteBack + fill 是一次選中**：需要 evict dirty victim 的 miss，被選中時一次完成 victim 寫回 DMEM 與 fill（§3.2），匯流排連續佔用兩段延遲，中間不會被其他請求插入。統計上 `WriteBack` 仍算一筆獨立的交易（RQ2 要數寫回次數）。
- **匯流排忙碌 cycles = （需要 `WriteBack` ? `dmem.latency` : 0）+ 該交易的延遲**（上表）。請求方 stall 的時間 = 排隊等待 + 匯流排忙碌 cycles。
- 不做 write-back buffer：寫回與 fill 依序計時，比真實硬體多一次 DMEM 延遲；與 D002 不做 store buffer 的取捨一致。
- **延遲抖動（D043）：** `bus.latency_jitter` > 0 時，每次**被選中**依選中順序抽一次 `0..latency_jitter`，加在上式的匯流排忙碌 cycles 上（`WriteBack` + fill 也只抽一次）；亂數來源為以 `system.seed` 建立的私有產生器。預設 0，此時與上表完全相同。

### 3.5 請求佇列與仲裁（CB-5，D037）
**佇列：** 每個 hart 一次最多一筆請求（blocking cache），所以佇列就是每個 hart 一格，只記 `(hart, address, op)`，op 為 `read` / `write`。排隊時**不**決定交易種類，也不挑 victim。

**仲裁：** 第 1 步完成交易後、或匯流排原本就空閒時，第 3 步從「上次被選中的 hart + 1」開始依編號往後找（繞一圈），選第一個有請求的 hart；模擬開始時從 hart 0 找起。

**被選中時才決定一切：**
1. 用該 line **當下**的狀態呼叫 `on_cpu(state, op)` 決定交易種類。
2. line 不在時才挑 victim（§3.7），因此等待期間被 invalidate 的 way 會優先被選中。
3. 依 §3.2 一次生效。

**排隊中被 snoop 降級：** 排隊的 hart 在 stall，它的 line 只會被別人的 snoop 降級（三個 protocol 都沒有 snoop 會讓狀態升級），所以被選中時仍需要匯流排，只是交易可能變強：

| 排隊時 | 等待中被 snoop | 被選中時 |
|---|---|---|
| 寫 S → `BusUpgr` | 別人 `BusRdX` / `BusUpgr`：S→I | `BusRdX` |
| 寫 O（MOESI）→ `BusUpgr` | 別人 `BusRdX` / `BusUpgr`：O→I | `BusRdX` |
| 讀或寫 I | 不變 | 不變 |

- 被選中時若 `on_cpu` 回傳 hit（不需要匯流排）→ **模擬器報錯**：這代表 protocol 的 snoop 轉移讓狀態升級了，是 protocol 的 bug。沒有「取消請求」這條路徑。

**兩核同時 miss 同一條 line：** 不需要特別處理。依 §3.1，交易完成的 cycle 中第 2 步（請求方重新存取 L1）一定在第 3 步（選中下一筆）之前，所以先被選中的一方一定能完成自己的存取，下一筆才會 snoop 到這條 line，不會 livelock。
```
c10 ③ 選中 hart 0 的 BusRdX → hart 0 變 M；匯流排忙到 c30
c30 ① hart 0 的交易完成
    ② hart 0 重新存取 L1 → hit，寫入
    ③ 選中 hart 1：重新判斷仍是 BusRdX → snoop 到 hart 0 的 M（含剛寫入的值），flush，hart 0 變 I
```

**統計分兩層：**
- **cache 層**（hits / misses / upgrades）：依第一次存取 L1 時判定（§3.3）。上表「寫 S 排隊、被選中時變成 `BusRdX`」記為一次 upgrade。
- **匯流排層**（各類交易數）：依被選中時實際送出的交易。上例記為一次 `BusRdX`。
- 兩層在這種競爭下數字對不上是正常的；`metrics.md` 的定義須與此一致（M3.5）。

**UI：** 佇列顯示請求的 op 與位址（例：`write 0x8000_0010`），交易種類在被選中時才出現（M4.4）。

### 3.6 誰供應資料（CB-6，D038）
**通則：只有 dirty 的 M、O 供應資料；E、S 不供應。** 沒有 cache 供應時，資料來自 DMEM。各 protocol 每個狀態對每種交易的 `on_snoop` 回傳值寫在 `protocols/<p>.md`，但都必須遵守這條通則。

- **為什麼 E 不供應：** 讓 RQ2 每多一個狀態只帶來一個效果——MSI → MESI 是「E 不上匯流排就能變 M，省下 `BusUpgr`」（S4）；MESI → MOESI 是「O 供應資料、免寫回 DMEM」（S5）。若 E 也供應，MESI 比 MSI 快的原因會混入「供應政策」這個實作選擇。c2c 因此只發生在「DMEM 是舊的、非得由 cache 供應」的情況。讓 E（或 S）供應的 Illinois 式變體屬額外優化，不在主線。
- **資料內容：** 有人供應時，fill 的資料取自**供應者 line 當下的內容**（DMEM 此時可能是舊的），延遲用 `bus.c2c_latency`（§3.4），計一次 `c2c_transfers`。
- **`write_back`：** 供應者回傳 `write_back = true` 時（例：MSI / MESI 的 M 收到 `BusRd`），在被選中的同一個 cycle 把該 line 寫回 DMEM，不額外計時（§3.4）。

**匯流排當場檢查 snoop 回應：** 第 3 步收齊所有 `on_snoop` 回應後，下列情況**立即報錯**（protocol 的 bug），錯誤訊息指出交易種類、位址、請求方與各 cache 的回應：
1. 超過一個 cache 回傳 `supply_data = true`。
2. 對 `BusUpgr` 回傳 `supply_data = true`（`BusUpgr` 不帶資料，請求方本來就有資料）。
3. `write_back = true` 但 `supply_data = false`（只有 dirty line 需要寫回，而 dirty line 被 snoop 時一定要供應）。

### 3.7 Miss 處理流程（CB-7，D039）
**兩個獨立的判斷**（`cache.py` 不假設 protocol 會回傳哪一種交易）：
- **line 在不在：** tag 相同且狀態不是 `INVALID` 才算「在」。在 → 沿用同一個 way，不挑 victim；不在 → 挑 victim。
- **交易帶不帶資料：** `BusRd`、`BusRdX` 把資料填進 line；`BusUpgr` 不帶資料。
- 因此 line 在、protocol 卻回傳 `BusRdX`（例：沒有 `BusUpgr` 的 MSI 寫法）時，資料填回同一個 way，結果不變（S 的資料本來就是乾淨的）。

**Victim：**
- 有 `INVALID` 的 way → 挑**編號最小**的；沒有 → 由替換策略選擇（預設 LRU，§3.8）。
- `on_evict(state)` 為 true → `WriteBack`，與 fill 在同一次選中內完成（§3.4）。
- `on_evict(state)` 為 false（乾淨的 line）→ **直接丟掉**：不上匯流排、不 snoop，其他 cache 不受影響；仍產生一個 evict Event 給 UI（M4.4），讓學生看得到 line 被擠掉。
- victim 的 way 在 fill 之前先設為 `INVALID`。

**一次選中內的順序**（§3.2 的「一次完成」依此順序執行）：
1. 用該 line 當下的狀態呼叫 `on_cpu(state, op)`，決定交易種類（§3.5）。
2. line 不在 → 挑 victim，`WriteBack` 或直接丟掉。
3. 算出 `shared`：snoop **之前**，有沒有其他 cache 的該 line 不是 `INVALID`。
4. 依 hart 編號，對每個其他 cache 呼叫 `on_snoop(state, bus_tx)`，更新它們的狀態。
5. 檢查 snoop 回應（§3.6）；供應者 `write_back` → 寫回 DMEM。
6. 帶資料的交易：把資料填進請求方的 line，資料來自供應者，沒有供應者就來自 DMEM。
7. 請求方 line 的新狀態 = `on_fill(bus_tx, shared)`。`BusUpgr` 也走這一步（例：S→M）。
8. 匯流排開始忙碌（§3.4）；交易完成時請求方重新存取 L1（§3.3），此時 hit。

victim 與請求的 line 位址不同，第 2 步與第 4 步的先後不影響結果；`WriteBack` 放在前面，是為了與 §3.4 的計時順序一致。

### 3.8 替換策略（CB-8，D040、D055）
**預設採真正的 LRU。** 每個 set 的 way 編號由 LRU 排到 MRU。`on_insert` 和
`on_access` 將該 way 移到清單尾端。set 滿了才從清單開頭選 victim。

實作 [`ReplacementPolicy`](../rvcoh/replacement.py) 的四個方法，再用
`Cache(config, protocol, replacement_policy=MyPolicy())` 注入。每個 cache 建立自己的策略物件。
例如 FIFO 可讓每個 set 維護一個 queue。插入時把 way 加到尾端，移除時從 queue 刪除，
選 victim 時回傳 queue 的第一個 way，`on_access` 可留空。

`Cache.lru` 只在使用 `LRU` 時提供 LRU 到 MRU 的順序。UI 讀取前應先檢查
`isinstance(cache.replacement_policy, LRU)`；其他策略的順序由策略自行定義。

| 事件 | 呼叫 |
|---|---|
| CPU 發現 miss 或 upgrade，等待匯流排 | 無 |
| 匯流排服務 miss，且 set 已滿 | `choose_victim(index, cycle)` |
| cache 將 victim 或被 snoop invalidate 的 line 標為無效 | `on_remove(index, way, cycle)` |
| `fill()` 安裝新的有效 line | `on_insert(index, way, cycle)` |
| 新 line 插入後第一次 hit | 消耗該 way 的插入標記 |
| 其他 hit，含只升級原有 line 後的重試 | `on_access(index, way, cycle)` |
| upgrade 更新原有 line 的 coherence state、snoop 降級、debug read | 無 |

匯流排在 grant 當下執行 `allocate()`、`snoop()` 和 `fill()`，因此可在同一 cycle
依呼叫順序執行多個 hook。Hart 等延遲結束後以 `access()` 重試。Cache 依 grant
時的實際狀態判斷是否插入新 line，並在插入時設定該 way 的標記。第一次成功存取
消耗標記，這次存取已由 `on_insert` 記錄。若 grant 時原有 line 仍在，fill 只更新
原有 line，重試會呼叫 `on_access`。移除 line 時也清除標記。

`fill()` 只接受無效的 way 或已持有同一條 line 的 way。若 way 裡還有另一條有效
line，必須先用 `allocate()` 選擇並逐出 victim，讓 Bus 有機會寫回 dirty 資料。

`cycle` 由呼叫端以關鍵字傳給 cache API，省略時 hook 收到 `None`。策略不會推進模擬時鐘，
hook 也不增加模擬週期。
- **初始順序不影響結果**：set 滿了才用 LRU 選 victim，此時每個 way 都至少插入過一條新 line。LRU 在插入及後續 hit 時將 way 移至 MRU，初始值可取 `[0, 1, …, assoc−1]`。
- assoc = 1（direct-mapped）時 LRU 自然沒有作用。
- **為什麼不用 PLRU：** 真正的 LRU 在硬體上成本隨 associativity 快速增加（8-way 每個 set 至少 16 bits），真實 CPU 因此多用 tree PLRU；但在模擬器中它只是一個 list，比 PLRU 的 bit tree 好讀。RQ5 掃 1 / 2 / 4-way，1-way 無替換、2-way 時 PLRU 與 LRU 完全相同，只有 4-way 在部分存取序列下會選到不同 victim。報告的限制段落要寫明此簡化。PLRU 選項列為 M8.3 選做。

**debug read 沒有副作用：** UI 檢視 cache / 記憶體、ECALL write 讀 buffer 等 debug read，**不改** LRU、coherence 狀態、統計，也不上匯流排；否則「打開畫面看一眼」會改變模擬結果，也會破壞「後退一步」靠確定性重跑的做法。debug read 的資料從哪裡讀（例如 dirty line 在別核時）仍依 platform.md PF-8 決定。

### 3.9 Hit / miss / upgrade 與 miss 分類（CB-9，D041）
**每次第一次存取 L1 恰好落在一種**（§3.3：重新存取不計）：
| 結果 | 判斷 |
|---|---|
| hit | line 在（tag 相同且非 `INVALID`），`on_cpu` 不需要匯流排 |
| upgrade | line 在，但 `on_cpu` 要求上匯流排（例：寫到 S、MOESI 寫到 O；不論 protocol 回傳 `BusUpgr` 或 `BusRdX`） |
| miss | line 不在 |

- `hits + misses + upgrades` = L1 存取總數，`stats.py` 可用來自我檢查。
- upgrade 不是 miss，不做 miss 分類；四種 miss 分類的總和 = `misses`。
- §3.5 的競爭（寫 S 排隊、被選中時變成 `BusRdX`）在 cache 層仍記一次 upgrade。

**Miss 分類**（`miss_classifier.py`，每核一份）依序判斷，取第一個成立的：
1. **coherence：** line 在本核的「被 invalidate 集合」中。
2. **cold：** line 不在本核的「曾經 fill 過集合」中。
3. **capacity：** 影子 cache 也 miss。
4. **conflict：** 其餘（影子 cache 會 hit，是 set 衝突造成的）。

**被 invalidate 集合：**
- **加入：** 本 cache 的 line 因 **snoop** 變成 `INVALID`（evict 不算）。
- **移除：** 只在該 line **重新 fill 回本 cache** 時移除；invalidate 後該 way 被別的 line 佔走，也不移除。
- 因此「被 invalidate 後又會被容量擠掉」的 line，再存取時記為 coherence（coherence 優先）。

**曾經 fill 過集合：** 本 cache 每次 fill 時加入，不移除。

**影子 cache：**
- 全關聯、真正的 LRU（§3.8），容量 = `l1d.size / line_size` 條 line；只記 tag、不存資料。
- 本核每次**第一次**存取 L1（hit、miss、upgrade 都算）時更新。snoop、重新存取、debug read 都不更新。
- **不跟著 invalidate**：3C 分類原本是為單核定義的，影子 cache 只回答「容量夠不夠」，跟著 invalidate 會讓 capacity 混入 coherence 的效果。

**限制（RQ5 的 README 要寫明）：** 另一種定義是「被 invalidate 過、而且影子 cache 會 hit，才算 coherence；影子 cache 也 miss 就算 capacity」，只計入「少了 invalidate 就真的會 hit」的 miss。主線採 coherence 優先，好懂且與 PLAN §2.6 的表一致；代價是小容量時 coherence miss 會比另一種定義多。

### 3.10 Invariant checker（CB-10，D042）
**checker 不是硬體。** 真實 cache 沒有影子記憶體；這對應晶片驗證時的參考模型（reference model）與 scoreboard，只存在於驗證環境，不會做進晶片。§3.9 miss classifier 的影子 cache 同理。因此：
- **不影響模擬：** checker 與 miss classifier 不改任何 cache 狀態、不影響時序、不上匯流排。`system.check_invariants` 開或關，模擬結果（cycle 數、狀態、統計、最終記憶體）必須完全相同——要有測試驗證。
- **程式碼標明身分：** `checker.py`、`miss_classifier.py` 是「一個 class 對應一個硬體元件」的例外，檔頭 docstring 寫明「這不是硬體，是驗證 / 量測用的工具」，並以硬體驗證的參考模型為例。
- **UI 分開顯示：** 影子記憶體、影子 cache 不畫在 cache 面板裡；要顯示就放在獨立的「驗證 / 統計」區塊，避免學生誤以為 cache 有這些東西。

**值的檢查（data-value invariant）：**
- **影子記憶體：** 以 byte 為單位、與 DMEM 同大小的 `bytearray`；初始值 = ELF 載入後的 DMEM 內容（`.data` 已載入、`.bss` 已清零、stack 為 0），在 `System` 建立時複製。
- **在 hit 路徑上做**（包含 §3.3 的重新存取，資料真正被讀寫的那一刻）：
  - store：寫進 line 的同時，把相同 bytes 寫進影子記憶體。
  - load：從 line 讀出值的同時，與影子記憶體的 bytes 比對；不一致**當場報錯**，列出 hart、PC、位址、期望值、實際值。
- **「最後寫入」= 模擬器實際執行寫入的順序。** 本模擬器是 blocking、in-order 加 atomic bus，每個 load 都應剛好讀到影子記憶體的值，這等於檢查 sequential consistency。
- debug read 不比對、不更新（§3.8）。M5：AMO 先比對讀到的值、再更新；SC 失敗不更新。
- load 的比對只看得到「被讀到的 bytes」；留在 cache 裡、沒人讀的舊資料由下面的第 3 條 invariant 檢查（D080）。

**狀態的檢查（第 4 步，每個 cycle）：** 掃一次所有 cache 的所有 line。不寫死任何狀態名稱，用 D013 介面推導：
- **可寫的狀態** = `on_cpu(state, "write")` 直接 hit、不需要匯流排（例：M，以及 MESI / MOESI 的 E）。
- **dirty 的狀態** = `on_evict(state)` 回傳 true（例：M，以及 MOESI 的 O）。

檢查三條 invariant：
1. **Single-Writer：** 任何 cache 的某條 line 是可寫的 → 其他 cache 的該 line 都必須是 `INVALID`。
2. **只有一個 owner：** 同一條 line 最多一個 cache 是 dirty 的。
3. **line 內容（D080）：** 任何 cache 中每條不是 `INVALID` 的 line，內容都必須等於影子記憶體中同一段位址的 bytes。也就是每一份副本都是最新的資料，不論之後有沒有 load 讀它。這條不需要 protocol 介面：fill 一定拿到最新資料，store 在 hit 路徑上同時寫 line 與影子記憶體，所以正確的模擬器中這條永遠成立。

套用到三個 protocol，與 PLAN §7 第 4 點「最多一個 M / E（MOESI 另含最多一個 O）；有 M / E 時其他核必為 I」等價。**前提：** protocol 的四個方法都是沒有副作用的純函式，只依參數回傳結果（protocol 單元測試要檢查）。

- 值的檢查與狀態的檢查都由 `system.check_invariants` 控制；核心數多的 headless 實驗可以關掉。
- **介面（`checker.py`）：** `record_store()`、`check_load()` 給 hit 路徑，`check_states(cycle)` 給第 4 步；違規拋 `CoherenceViolation`，訊息列出違反的規則、cycle、line 位址與各核狀態（值的檢查則列 hart、PC、位址、實際值與最後寫入值；line 內容的檢查列 cycle、hart、line 位址、狀態、第一個不同的 byte 與兩邊的值）。
- **Golden model 的提醒（PLAN §7 第 5 點）：** 執行結束時 dirty 資料可能還在 cache 裡，比對最終記憶體要用「cache 優先」的 debug read 讀出，不能直接讀 DMEM。

# MESI protocol

> **狀態：定案（M5.3）。** 本文件的四張表與 `rvcoh/protocols/mesi.py` 一一對應；`tests/unit/test_mesi.py` 會讀取本文件的表格逐列比對程式，改一邊就要改另一邊。
> **讀者：** 寫或讀 `mesi.py` 的人、做 S4（MSI vs. MESI）情境的人。
> **上層文件：** PLAN §2.2（protocol 介面，D013）、[cache_and_bus.md](../cache_and_bus.md) §3.5～§3.7、§3.10；對照 [msi.md](msi.md)。

## 1. 狀態

| 狀態 | 名稱 | 意義 | 可寫 | dirty（DMEM 是舊的） |
|---|---|---|---|---|
| `M` | Modified | 只有本 cache 有，內容已被改過 | 是 | 是 |
| `E` | Exclusive | 只有本 cache 有，內容與 DMEM 相同 | 是 | 否 |
| `S` | Shared | 可能有多個 cache 有，內容與 DMEM 相同 | 否 | 否 |
| `I` | Invalid | 沒有這條 line（`INVALID`） | 否 | 否 |

- 「可寫」= CPU 寫入可以直接 hit；「dirty」= 被 evict 時要寫回 DMEM。checker 依這兩欄推導 invariant（cache_and_bus.md §3.10）：同一條 line 有 `M` 或 `E` 時，其他 cache 都必須是 `I`。
- **MESI 比 MSI 多的只有 E**：讀 miss 時若沒有其他 cache 有這條 line，就拿到 `E`；之後寫入直接 hit，`E` → `M` 不上匯流排，省下 MSI 的那一筆 `BusUpgr`（PLAN S4）。其餘規則與 MSI 相同。
- `E` 是乾淨的：被 evict 不寫回，別人來讀時也不供應資料，資料一律由 DMEM 供應（cache_and_bus.md §3.6，D038）。這樣 MSI → MESI 的差別只有「省下 `BusUpgr`」一個效果，RQ2 才能清楚歸因。

## 2. CPU 事件（`on_cpu(state, op)`）

hit 時回傳 `(新狀態, None)`；需要匯流排時回傳 `(None, 交易)`。

| 目前狀態 | op | 結果 | 新狀態 | 匯流排交易 |
|---|---|---|---|---|
| `I` | read | miss | — | `BusRd` |
| `I` | write | miss | — | `BusRdX` |
| `S` | read | hit | `S` | — |
| `S` | write | upgrade | — | `BusUpgr` |
| `E` | read | hit | `E` | — |
| `E` | write | hit | `M` | — |
| `M` | read | hit | `M` | — |
| `M` | write | hit | `M` | — |

- `E` 寫入是 hit：只有本 cache 有這條 line，不必通知任何人，當場改成 `M`（cache_and_bus.md §3.2 的「不上匯流排的狀態改變」）。
- `S` 寫入送 `BusUpgr`，與 MSI 相同。
- 排隊中被 invalidate 的情況（`S` → `I`）不必特別處理：被選中時用當下的 `I` 重新呼叫 `on_cpu`，自然得到 `BusRdX`（cache_and_bus.md §3.5）。snoop 只會讓狀態變低，不會把 `I` 或 `S` 變成 `E`，所以排隊中的請求不會變成 hit。

## 3. Fill（`on_fill(bus_tx, shared)`）

自己的交易被選中時，請求方 line 的新狀態。`shared` 由匯流排在 snoop 前算出：任何**其他** cache 的該 line 不是 `I` 就是 true（cache_and_bus.md §3.6）。

| 交易 | shared | 新狀態 |
|---|---|---|
| `BusRd` | 否 | `E` |
| `BusRd` | 是 | `S` |
| `BusRdX` | — | `M` |
| `BusUpgr` | — | `M` |

- 「—」表示不看 `shared`。
- `WriteBack` 不是 fill，傳進來會報錯。

## 4. Snoop（`on_snoop(state, bus_tx)`）

別的 cache 的交易被選中時，本 cache 的反應。回傳 `(新狀態, supply_data, write_back)`。

| 目前狀態 | 交易 | 新狀態 | supply_data | write_back | 說明 |
|---|---|---|---|---|---|
| `I` | `BusRd` | `I` | 否 | 否 | 沒有這條 line，不受影響 |
| `I` | `BusRdX` | `I` | 否 | 否 | |
| `I` | `BusUpgr` | `I` | 否 | 否 | |
| `S` | `BusRd` | `S` | 否 | 否 | 多一個讀者，不影響；資料由 DMEM 供應 |
| `S` | `BusRdX` | `I` | 否 | 否 | 對方要寫，invalidate |
| `S` | `BusUpgr` | `I` | 否 | 否 | 對方要寫，invalidate |
| `E` | `BusRd` | `S` | 否 | 否 | 不再獨有，降為 `S`；E 是乾淨的，不供應，資料由 DMEM 供應 |
| `E` | `BusRdX` | `I` | 否 | 否 | 對方要寫，invalidate；E 是乾淨的，不必寫回 |
| `E` | `BusUpgr` | 報錯 | | | 不可能：對方有 `S` 才會送 `BusUpgr`，而本 cache 有 `E` 時其他 cache 必為 `I` |
| `M` | `BusRd` | `S` | 是 | 是 | 供應最新資料，同時寫回 DMEM，雙方都變 `S` |
| `M` | `BusRdX` | `I` | 是 | 否 | 供應最新資料並 invalidate；所有權轉給對方，DMEM 不必更新 |
| `M` | `BusUpgr` | 報錯 | | | 不可能：理由同 `E` |

- 只有 dirty 的 `M` 供應資料；`E`、`S` 不供應（cache_and_bus.md §3.6，D038）。
- `M` 收到 `BusRd` 要寫回：之後兩邊都是乾淨的 `S`，DMEM 必須是最新的。
- `M` 收到 `BusRdX` 不寫回：對方拿到資料後立刻變 `M`，dirty 的責任轉移給對方。
- 「不可能」的組合直接報錯，讓 protocol 或匯流排的 bug 當場現形。

## 5. Evict（`on_evict(state)`）

| 狀態 | write_back |
|---|---|
| `M` | 是 |
| `E` | 否 |
| `S` | 否 |
| `I` | 否 |

- `E` 與 DMEM 相同，直接丟掉。
- `I` 這一列是給 checker 用的：checker 每 cycle 對所有 line（含 `I`）呼叫 `on_evict` 判斷誰是 dirty（§3.10），所以不能報錯。

## 6. 範例：S4（私有資料先讀後寫，之後另一核來讀寫）

| 步驟 | 交易 | hart 0 | hart 1 |
|---|---|---|---|
| 初始 | | `I` | `I` |
| hart 0 讀 | `BusRd`（沒有其他 cache 有，DMEM 供應） | `E` | `I` |
| hart 0 寫 | —（hit，不上匯流排；MSI 這裡要送 `BusUpgr`） | `M` | `I` |
| hart 1 讀 | `BusRd`（hart 0 供應並寫回） | `S` | `S` |
| hart 1 寫 | `BusUpgr` | `I`（被 invalidate） | `M` |

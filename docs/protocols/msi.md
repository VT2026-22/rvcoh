# MSI protocol

> **狀態：定案（M4.2）。** 本文件的四張表與 `rvcoh/protocols/msi.py` 一一對應；`tests/unit/test_msi.py` 會讀取本文件的表格逐列比對程式，改一邊就要改另一邊。
> **讀者：** 寫或讀 `msi.py` 的人、做 S1 情境的人。
> **上層文件：** PLAN §2.2（protocol 介面，D013）、[cache_and_bus.md](../cache_and_bus.md) §3.5～§3.7、§3.10。

## 1. 狀態

| 狀態 | 名稱 | 意義 | 可寫 | dirty（DMEM 是舊的） |
|---|---|---|---|---|
| `M` | Modified | 只有本 cache 有，內容已被改過 | 是 | 是 |
| `S` | Shared | 可能有多個 cache 有，內容與 DMEM 相同 | 否 | 否 |
| `I` | Invalid | 沒有這條 line（`INVALID`） | 否 | 否 |

- 「可寫」= CPU 寫入可以直接 hit；「dirty」= 被 evict 時要寫回 DMEM。checker 依這兩欄推導 invariant（cache_and_bus.md §3.10）：同一條 line 有 `M` 時，其他 cache 都必須是 `I`。
- MSI 沒有 E：讀 miss 之後一律是 `S`，就算沒有其他 cache 有這條 line，之後寫入仍要上匯流排送 `BusUpgr`。MESI 的 E 省下的就是這一筆（PLAN S4、D038）。

## 2. CPU 事件（`on_cpu(state, op)`）

hit 時回傳 `(新狀態, None)`；需要匯流排時回傳 `(None, 交易)`。

| 目前狀態 | op | 結果 | 新狀態 | 匯流排交易 |
|---|---|---|---|---|
| `I` | read | miss | — | `BusRd` |
| `I` | write | miss | — | `BusRdX` |
| `S` | read | hit | `S` | — |
| `S` | write | upgrade | — | `BusUpgr` |
| `M` | read | hit | `M` | — |
| `M` | write | hit | `M` | — |

- `S` 寫入送 `BusUpgr`（只廣播位址、不帶資料），不送 `BusRdX`：`S` 的資料本來就是最新的，不必重新讀一次。
- 排隊中被 invalidate 的情況（`S` → `I`）不必特別處理：被選中時用當下的 `I` 重新呼叫 `on_cpu`，自然得到 `BusRdX`（cache_and_bus.md §3.5）。

## 3. Fill（`on_fill(bus_tx, shared)`）

自己的交易被選中時，請求方 line 的新狀態。MSI 不看 `shared`。

| 交易 | 新狀態 |
|---|---|
| `BusRd` | `S` |
| `BusRdX` | `M` |
| `BusUpgr` | `M` |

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
| `M` | `BusRd` | `S` | 是 | 是 | 供應最新資料，同時寫回 DMEM，雙方都變 `S` |
| `M` | `BusRdX` | `I` | 是 | 否 | 供應最新資料並 invalidate；所有權轉給對方，DMEM 不必更新 |
| `M` | `BusUpgr` | 報錯 | | | 不可能：對方有 `S` 才會送 `BusUpgr`，而本 cache 有 `M` 時其他 cache 必為 `I` |

- 只有 dirty 的 `M` 供應資料；`S` 不供應，資料來自 DMEM（cache_and_bus.md §3.6，D038）。
- `M` 收到 `BusRd` 要寫回：之後兩邊都是乾淨的 `S`，DMEM 必須是最新的。
- `M` 收到 `BusRdX` 不寫回：對方拿到資料後立刻變 `M`，dirty 的責任轉移給對方。
- 「不可能」的組合直接報錯，讓 protocol 或匯流排的 bug 當場現形。

## 5. Evict（`on_evict(state)`）

| 狀態 | write_back |
|---|---|
| `M` | 是 |
| `S` | 否 |
| `I` | 否 |

- cache 不會 evict `I` 的 line（空的 way 直接拿來用，cache_and_bus.md §3.7）；`I` 這一列是給 checker 用的：checker 每 cycle 對所有 line（含 `I`）呼叫 `on_evict` 判斷誰是 dirty（§3.10），所以不能報錯。

## 6. 範例：S1（兩核讀同一變數，其中一核寫入）

| 步驟 | 交易 | hart 0 | hart 1 |
|---|---|---|---|
| 初始 | | `I` | `I` |
| hart 0 讀 | `BusRd`（DMEM 供應） | `S` | `I` |
| hart 1 讀 | `BusRd`（DMEM 供應） | `S` | `S` |
| hart 0 寫 | `BusUpgr` | `M` | `I`（被 invalidate） |
| hart 1 讀 | `BusRd`（hart 0 供應並寫回） | `S` | `S` |

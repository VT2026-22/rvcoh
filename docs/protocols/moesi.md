# MOESI protocol

> **狀態：定案（M5.4）。** 本文件的四張表與 `rvcoh/protocols/moesi.py` 一一對應；`tests/unit/test_moesi.py` 會讀取本文件的表格逐列比對程式，改一邊就要改另一邊。
> **讀者：** 寫或讀 `moesi.py` 的人、做 S5（MESI vs. MOESI）情境與 RQ2 的人。
> **上層文件：** PLAN §2.2（protocol 介面，D013）、[cache_and_bus.md](../cache_and_bus.md) §3.5～§3.7、§3.10；對照 [mesi.md](mesi.md)。

## 1. 狀態

| 狀態 | 名稱 | 意義 | 可寫 | dirty（DMEM 是舊的） |
|---|---|---|---|---|
| `M` | Modified | 只有本 cache 有，內容已被改過 | 是 | 是 |
| `O` | Owned | 本 cache 負責這條 dirty line，其他 cache 可能有 `S` 副本 | 否 | 是 |
| `E` | Exclusive | 只有本 cache 有，內容與 DMEM 相同 | 是 | 否 |
| `S` | Shared | 可能有多個 cache 有，內容與 DMEM 或 `O` 相同 | 否 | 否 |
| `I` | Invalid | 沒有這條 line（`INVALID`） | 否 | 否 |

- 「可寫」= CPU 寫入可以直接 hit；「dirty」= 被 evict 時要寫回 DMEM。checker 依這兩欄推導 invariant（cache_and_bus.md §3.10）：同一條 line 有 `M` 或 `E` 時，其他 cache 都必須是 `I`；同一條 line 最多一個 dirty（`M` 或 `O`）。
- **MOESI 比 MESI 多的只有 O**：`M` 被別人讀（`BusRd`）時，MESI 要寫回 DMEM 並降為 `S`；MOESI 改為降成 `O`、**只供應資料、不寫回**，DMEM 繼續是舊的，由 `O` 負責之後的寫回（PLAN S5）。其餘規則與 MESI 相同。
- `S` 的內容一定是最新的：`S` 副本只會從 DMEM（line 乾淨時）或從 `M` / `O` 供應而來，而任何人要寫都必須先 invalidate 所有 `S`。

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
| `O` | read | hit | `O` | — |
| `O` | write | upgrade | — | `BusUpgr` |
| `M` | read | hit | `M` | — |
| `M` | write | hit | `M` | — |

- `O` 寫入要送 `BusUpgr`：其他 cache 可能有 `S`，要先 invalidate 它們。資料已經是最新的，只要所有權。
- 排隊中被 invalidate（`S` 或 `O` → `I`）不必特別處理：被選中時用當下的 `I` 重新呼叫 `on_cpu`，自然得到 `BusRdX`（cache_and_bus.md §3.5）。

## 3. Fill（`on_fill(bus_tx, shared)`）

自己的交易被選中時，請求方 line 的新狀態。`shared` 由匯流排在 snoop 前算出：任何**其他** cache 的該 line 不是 `I` 就是 true（cache_and_bus.md §3.6）。

| 交易 | shared | 新狀態 |
|---|---|---|
| `BusRd` | 否 | `E` |
| `BusRd` | 是 | `S` |
| `BusRdX` | — | `M` |
| `BusUpgr` | — | `M` |

- 「—」表示不看 `shared`。與 MESI 相同：請求方從不直接拿到 `O`，`O` 只由 snoop 產生。
- `WriteBack` 不是 fill，傳進來會報錯。

## 4. Snoop（`on_snoop(state, bus_tx)`）

別的 cache 的交易被選中時，本 cache 的反應。回傳 `(新狀態, supply_data, write_back)`。

| 目前狀態 | 交易 | 新狀態 | supply_data | write_back | 說明 |
|---|---|---|---|---|---|
| `I` | `BusRd` | `I` | 否 | 否 | 沒有這條 line，不受影響 |
| `I` | `BusRdX` | `I` | 否 | 否 | |
| `I` | `BusUpgr` | `I` | 否 | 否 | |
| `S` | `BusRd` | `S` | 否 | 否 | 多一個讀者，不影響；資料由 DMEM 或 `O` 供應 |
| `S` | `BusRdX` | `I` | 否 | 否 | 對方要寫，invalidate |
| `S` | `BusUpgr` | `I` | 否 | 否 | 對方要寫，invalidate |
| `E` | `BusRd` | `S` | 否 | 否 | 不再獨有，降為 `S`；E 是乾淨的，不供應，資料由 DMEM 供應 |
| `E` | `BusRdX` | `I` | 否 | 否 | 對方要寫，invalidate；E 是乾淨的，不必寫回 |
| `E` | `BusUpgr` | 報錯 | | | 不可能：對方有 `S` 或 `O` 才會送 `BusUpgr`，而本 cache 有 `E` 時其他 cache 必為 `I` |
| `O` | `BusRd` | `O` | 是 | 否 | 再多一個讀者：繼續由 `O` 供應，DMEM 仍不更新 |
| `O` | `BusRdX` | `I` | 是 | 否 | 供應最新資料並 invalidate；dirty 的責任轉給變成 `M` 的對方 |
| `O` | `BusUpgr` | `I` | 否 | 否 | 對方有 `S`（內容與本 cache 相同），只要所有權：invalidate，dirty 的責任轉給對方 |
| `M` | `BusRd` | `O` | 是 | 否 | **與 MESI 不同**：供應最新資料但不寫回，降為 `O`，對方變 `S` |
| `M` | `BusRdX` | `I` | 是 | 否 | 供應最新資料並 invalidate；所有權轉給對方，DMEM 不必更新 |
| `M` | `BusUpgr` | 報錯 | | | 不可能：理由同 `E` |

- 只有 dirty 的 `M`、`O` 供應資料；`E`、`S` 不供應（cache_and_bus.md §3.6，D038）。
- **MOESI 的任何 snoop 都不寫回 DMEM**：dirty 的責任只會在 `M` / `O` 之間轉移，直到被 evict 時才寫回（§5）。所以 MOESI 的 `writebacks_snoop` 一定是 0（metrics.md MET-3）。
- `O` 收到 `BusUpgr` 不供應：送 `BusUpgr` 的一方有 `S`，`S` 的內容已經是最新的。
- 「不可能」的組合直接報錯，讓 protocol 或匯流排的 bug 當場現形。

## 5. Evict（`on_evict(state)`）

| 狀態 | write_back |
|---|---|
| `M` | 是 |
| `O` | 是 |
| `E` | 否 |
| `S` | 否 |
| `I` | 否 |

- `O` 是 dirty 的：被 evict 時要寫回，即使其他 cache 還有 `S`。之後那些 `S` 與 DMEM 相同。
- `I` 回傳否，讓匯流排的 debug read 可用同一個介面判斷該 cache 是否有 dirty 副本。

## 6. 範例：S5（生產者寫、消費者讀）

| 步驟 | 交易 | hart 0 | hart 1 |
|---|---|---|---|
| 初始 | | `I` | `I` |
| hart 0 寫 | `BusRdX`（DMEM 供應） | `M` | `I` |
| hart 1 讀 | `BusRd`（hart 0 供應，不寫回；MESI 這裡要寫回 DMEM） | `O` | `S` |
| hart 0 寫 | `BusUpgr`（hart 1 被 invalidate） | `M` | `I` |
| hart 1 讀 | `BusRd`（hart 0 供應，不寫回） | `O` | `S` |

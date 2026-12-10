# RQ2：MSI → MESI → MOESI 的差異是否符合 protocol 的設計意圖？

趨勢驗證（PLAN §1.4 B，D072）。只判斷方向是否與預測一致；不一致時先查模擬器 bug。

## 預測（跑掃描之前寫下）

**出處：** 各 protocol 的設計意圖：Papamarcos & Patel, "A Low-Overhead Coherence Solution for Multiprocessors with Private Cache Memories", ISCA 1984（MESI 的 E：私有資料寫入不必上匯流排）；Sweazey & Smith, "A Class of Compatible Cache Consistency Protocols and their Support by the IEEE Futurebus", ISCA 1986（MOESI 的 O：dirty 資料可以分享而不寫回記憶體）；Hennessy & Patterson,《Computer Architecture: A Quantitative Approach》第 5 章。本模擬器的規則見 `docs/protocols/*.md` 與 cache_and_bus.md §3.6（D038：E、S 不供應，讓每多一個狀態只帶來一個效果）。

PLAN §1.4 B（#39）事先寫下的預測：「MESI 在『私有資料先讀後寫』時 `BusUpgr` 比 MSI 少；MOESI 在『生產者寫、消費者讀』時 `writebacks_snoop` 比 MESI 少；其他指標差異不大。」以下是針對兩個 workload 的具體版本。寫預測前只確認過 workload 的結束碼與 golden model 一致，沒有看任何指標。

**private_rw**（S4，`programs/workloads/private_rw`）：2 核各自讀後寫自己的陣列，完全沒有共享。

| 編號 | 預測 | 理由 |
|---|---|---|
| P1 | MESI、MOESI 的 `tx_BusUpgr` 為 0；MSI 每次讀 miss 帶進來的 line 都要一次 `BusUpgr` | MSI 讀 miss 得到 `S`；MESI / MOESI 沒有其他人有這條 line，得到 `E`，寫入直接 hit |
| P2 | 總 cycle 數 MESI < MSI；MOESI = MESI | 少了 `BusUpgr` 的匯流排時間；沒有共享，`O` 不會出現 |
| P3 | 三者的 miss 數與 `tx_BusRd` 相同，`c2c_transfers` 都是 0 | cache 內容與替換完全一樣，只差寫入要不要上匯流排；沒有人供應資料 |

**producer_consumer**（S5，`programs/workloads/producer_consumer`）：hart 0 每輪寫 buffer、hart 1 讀，以旗標同步。

| 編號 | 預測 | 理由 |
|---|---|---|
| P4 | MOESI 的 `writebacks_snoop` 為 0；MSI、MESI 每輪約等於 buffer 的 line 數 | 消費者讀生產者剛寫的 `M` line：MSI / MESI 供應並寫回；MOESI 變 `O`，只供應不寫回 |
| P5 | 三者的各類交易數（`tx_BusRd`、`tx_BusRdX`、`tx_BusUpgr`）與 `c2c_transfers` 相同或非常接近 | 每輪的存取模式相同：生產者寫 `S` / `O` 都送 `BusUpgr`；消費者讀 dirty line 都由 cache 供應 |
| P6 | 總 cycle 數 MOESI 與 MESI 幾乎相同（差 < 1%） | 本模型中 snoop 寫回在選中的同一個 cycle 完成、不另外計時（cache_and_bus.md §3.4），所以省下寫回不會省時間 |

## 設定

（跑完後填寫）

## 結果

（跑完後填寫）

## 結論

（跑完後填寫）

## 限制

- 本模型的 snoop 寫回不佔匯流排時間（cache_and_bus.md §3.4），MOESI 的好處只會出現在 `writebacks_snoop`（DMEM 寫入次數），不會出現在 cycle 數。真實硬體中寫回會佔用記憶體頻寬。
- E、S 不供應資料（D038）。若改成 Illinois 式（乾淨的副本也供應），MESI 的優勢會混入「供應政策」，不在本驗證範圍。
- 同步用一般 load / store 的旗標，依賴本模擬器是 sequential consistency（D002）；spin 迴圈會增加指令數，所以本 RQ 不看每條指令的交易數。
- 時序是簡化的，只看相對趨勢（PLAN §1.4 限制）。

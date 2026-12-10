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

- 繪圖需要 `matplotlib`，可用 `python -m pip install -e ".[exp]"` 安裝。
- `python -m experiments.rq2_protocols.run`，再 `python -m experiments.rq2_protocols.plot`；輸出在 `results/rq2/`。
- 掃描遇到未完成或交叉檢查失敗的執行時，會保留 CSV 並回傳結束碼 1。繪圖要求每個組合恰有一筆通過檢查的樣本，且用於正規化的 MSI 指標值須非零。
- 掃描：protocol（MSI / MESI / MOESI）× 兩個 workload 各兩種大小，共 12 次執行。
  - private_rw：每核 128 個 int（512 B，放得下）或 512 個 int（2 KiB，每趟都要重新載入），讀後寫 4 趟。
  - producer_consumer：每輪 16 或 64 個 word（4 或 16 條 line），共 8 輪。
- 固定：2 核、`l1d.size` 1 KiB、2-way、16-byte line，其他為預設，不開抖動（D043），checker 開啟。
- 12 次全部 `finished`，交叉檢查全過，checker 零違規。

## 結果

![RQ2](../../docs/report/figures/rq2_protocols.png)

| workload | 大小 | protocol | 總 cycle | `tx_BusUpgr` | `writebacks_snoop` | `c2c_transfers` | misses |
|---|---|---|---|---|---|---|---|
| private_rw | 128 | MSI | 4516 | 64 | 0 | 0 | 66 |
| private_rw | 128 | MESI / MOESI | 3926 | 0 | 0 | 0 | 66 |
| private_rw | 512 | MSI | 55894 | 1024 | 0 | 0 | 1282 |
| private_rw | 512 | MESI / MOESI | 46149 | 0 | 0 | 0 | 1282 |
| producer_consumer | 16 | MSI / MESI | 2113 | 42 | 48 | 48 | 58 |
| producer_consumer | 16 | MOESI | 2113 | 42 | **0** | 48 | 58 |
| producer_consumer | 64 | MSI / MESI | 7525 | 126 | 144 | 144 | 166 |
| producer_consumer | 64 | MOESI | 7525 | 126 | **0** | 144 | 166 |

| 預測 | 結果 | 一致？ |
|---|---|---|
| P1 MESI、MOESI 的 `BusUpgr` 為 0；MSI 每條讀進來的 line 一次 | MSI 64 次（2 核 × 32 條）與 1024 次（2 核 × 128 條 × 4 趟）；MESI、MOESI 都是 0 | 是 |
| P2 總 cycle 數 MESI < MSI，MOESI = MESI | MESI 少 13%（放得下）與 17%（放不下）；MOESI 與 MESI 完全相同 | 是 |
| P3 miss 數、`tx_BusRd` 相同，c2c 為 0 | 三者完全相同；c2c 都是 0 | 是 |
| P4 MOESI 的 `writebacks_snoop` 為 0，MSI / MESI 約為每輪的 line 數 | MOESI 0；MSI / MESI 48 與 144，= 8 輪 ×（buffer 4 或 16 條 + `flag`、`ack` 各 1 條） | 是（數量上要把旗標的兩條 line 算進去） |
| P5 各類交易數與 c2c 相同 | 三者完全相同 | 是 |
| P6 MOESI 與 MESI 的總 cycle 差 < 1% | 完全相同（差 0%） | 是 |

**額外觀察：**
- 在 producer_consumer 中，MSI 與 MESI 的**所有**指標都相同：buffer、`flag`、`ack` 從第二輪起一直有兩個核在用，讀 miss 一定拿到 `S`，`E` 沒有機會出現。E 只在「沒有其他人有這條 line」時有用，這正是 private_rw 的情況。
- P4 的數量：消費者讀 `flag` 時，`flag` 在生產者那裡是 `M`；生產者讀 `ack` 時，`ack` 在消費者那裡是 `M`。這兩條旗標 line 每輪也各被供應一次，所以 MSI / MESI 的寫回次數是「buffer line 數 + 2」乘以輪數。
- MOESI 省下的寫回不影響 cycle 數，原因如預測 P6：本模型的 snoop 寫回不另外計時（cache_and_bus.md §3.4）。結束時 buffer 仍在生產者的 `O` 裡，DMEM 是舊的；`debug_read()` 讀到的是正確值，與 golden model 相同（`tests/integration/test_workloads.py`）。

## 結論

六條預測全部一致，每多一個狀態只帶來它設計要帶來的那一個效果：
- **MSI → MESI**：`E` 讓「沒有人共享的資料」先讀後寫時不必送 `BusUpgr`，總 cycle 數減少 13～17%；有共享的 producer_consumer 則完全沒有差別。
- **MESI → MOESI**：`O` 讓 dirty 資料被讀時不必寫回 DMEM，`writebacks_snoop` 降為 0；其他交易與 cycle 數不變。在本時序模型中，這個好處只表現為「DMEM 寫入次數」，不表現為時間。

## 限制

- 本模型的 snoop 寫回不佔匯流排時間（cache_and_bus.md §3.4），MOESI 的好處只會出現在 `writebacks_snoop`（DMEM 寫入次數），不會出現在 cycle 數。真實硬體中寫回會佔用記憶體頻寬。
- E、S 不供應資料（D038）。若改成 Illinois 式（乾淨的副本也供應），MESI 的優勢會混入「供應政策」，不在本驗證範圍。
- 同步用一般 load / store 的旗標，依賴本模擬器是 sequential consistency（D002）；spin 迴圈會增加指令數，所以本 RQ 不看每條指令的交易數。
- 時序是簡化的，只看相對趨勢（PLAN §1.4 限制）。

# RQ1：模擬器有沒有重現 false sharing？

趨勢驗證（PLAN §1.4 B，D072）。只判斷方向是否與預測一致；不一致時先查模擬器 bug。

## 預測（跑實驗之前寫下）

**出處：** Hennessy & Patterson,《Computer Architecture: A Quantitative Approach》第 5 章（多處理器 cache coherence 與 false sharing）；Patterson & Hennessy,《Computer Organization and Design RISC-V Edition》第 5 章（cache coherence）。教科書的說法：兩核寫同一條 line 上**不同**的字，每次寫都會 invalidate 對方的副本，對方下次存取就是 coherence miss；把資料分到不同 line（padding）後，這些 miss 消失。

workload 為 `programs/workloads/false_sharing`：2 核，每核把自己的計數器加 N 次（每次一個 load、一個 store）。

| 編號 | 預測 | 理由 |
|---|---|---|
| P1 | packed 時，每核的 coherence miss 約與迭代次數 N 成正比（每次迭代約 1 次） | 兩核交錯執行，每次 load 前對方剛寫過，line 已被 invalidate |
| P2 | padded 時，coherence miss 為 0，不隨 N 增加 | 兩個計數器在不同 line，沒有人 invalidate 對方 |
| P3 | packed 的總 cycle 數明顯大於 padded，差距隨 N 增加 | 每次 coherence miss 都要等匯流排（排隊 + c2c / DMEM 延遲） |
| P4 | 在 16 / 32 / 64 bytes 的 line size 下，P1～P3 都成立 | packed 的計數器在同一個 16-byte 區塊內；padding 補到 64 bytes（D014） |
| P5 | 三個 protocol（MSI、MESI、MOESI）的方向相同 | false sharing 是「寫入要 invalidate 其他副本」的結果，三者都是 write-invalidate |

另外預期：packed 時 `invalidations_received` 也約與 N 成正比；padded 時接近 0。

## 設定

- 繪圖需要 `matplotlib`。在執行實驗用的 Python 環境中安裝專案的實驗相依套件：`python -m pip install -e ".[exp]"`。
- `python -m experiments.rq1_false_sharing.run`，再 `python -m experiments.rq1_false_sharing.plot`；輸出在 `results/rq1/`。
- 有任何未完成或交叉檢查失敗的執行時，runner 會先保留 CSV，再以結束碼 1 結束。繪圖使用已完成且交叉檢查通過的資料，每個預定迭代數須有一筆樣本。
- 掃描：protocol（MSI / MESI / MOESI）× line size（16 / 32 / 64）× 擺放（packed / padded）× 每核迭代次數 N（50 / 100 / 200 / 400），共 72 次執行。
- 固定：2 核、`l1d.size` 1 KiB、2-way、其他為預設（`dmem.latency` 20、`c2c_latency` 5、`upgrade_latency` 1），不開抖動（D043），checker 開啟。
- 72 次全部 `finished`，交叉檢查全過，checker 零違規。

## 結果

![RQ1](../../docs/report/figures/rq1_false_sharing.png)

MESI、64-byte line 的數字（兩核合計）：

| 擺放 | N | coherence miss | invalidation | 總 cycle |
|---|---|---|---|---|
| packed | 50 | 100 | 100 | 692 |
| packed | 400 | 800 | 800 | 4892 |
| padded | 50 | 0 | 0 | 342 |
| padded | 400 | 0 | 0 | 2092 |

| 預測 | 結果 | 一致？ |
|---|---|---|
| P1 packed 的 coherence miss 與 N 成正比 | 每核每次迭代**恰好** 1 次（兩核合計 2N） | 是 |
| P2 padded 的 coherence miss 為 0 | 所有組合都是 0；miss 只有 4 次 cold miss | 是 |
| P3 packed 的總 cycle 數較大，差距隨 N 增加 | N = 400 時 packed 是 padded 的 2.3 倍；每次迭代 packed 約 12 cycles、padded 5 cycles | 是 |
| P4 16 / 32 / 64 bytes 都成立 | 三種 line size 的數字**完全相同** | 是 |
| P5 三個 protocol 方向相同 | coherence miss、invalidation、總 cycle 數三者完全相同 | 是 |

**額外觀察：**
- 三種 line size 完全相同是合理的：packed 的兩個計數器在同一個 16-byte 區塊，padded 的相距 64 bytes，在三種 line size 下「同一條 / 不同條 line」的關係都不變。程式只用到兩條 line，容量也不是因素。
- 三個 protocol 的 cycle 數相同，但 `writebacks_snoop` 不同：MSI、MESI 在 packed 時每次 c2c 有一半會寫回（N = 400 時 400 次），MOESI 是 0。這個模型裡 snoop 寫回不另外花時間（cache_and_bus.md §3.4），所以 MOESI 省下的寫回不會反映在 cycle 數上（RQ2 再看）。
- padded 時 MSI 有 2 次 `upgrades`、MESI / MOESI 是 0：MSI 讀 miss 拿到 `S`，寫入要 `BusUpgr`；MESI 拿到 `E`，寫入直接 hit。這正是 RQ2 的 S4 效果。

## 結論

五條預測全部一致：模擬器重現了 false sharing。兩核寫同一條 line 上的不同字時，每次迭代都產生一次 coherence miss 與一次 invalidation；把計數器 padding 到不同 line 後，coherence miss 降為 0，總 cycle 數降到不到一半。這個結果不受 line size 與 protocol 影響。

## 限制

- padding 一律補到 64 bytes（`RVCOH_PAD`，D014）。line size 大於 64 時 padding 失效，config 不警告（D059），所以只掃 16 / 32 / 64。
- 時序是簡化的（固定延遲、atomic bus、in-order），只看相對趨勢，不代表真實硬體的 cycle 數（PLAN §1.4 限制）。
- workload 是一個很短的緊迴圈，是 false sharing 最極端的情況；真實程式的影響通常較小。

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

（跑完後填寫）

## 結果

（跑完後填寫）

## 結論

（跑完後填寫）

## 限制

- padding 一律補到 64 bytes（`RVCOH_PAD`，D014）。line size 大於 64 時 padding 失效，config 不警告（D059），所以只掃 16 / 32 / 64。
- 時序是簡化的（固定延遲、atomic bus、in-order），只看相對趨勢，不代表真實硬體的 cycle 數（PLAN §1.4 限制）。
- workload 是一個很短的緊迴圈，是 false sharing 最極端的情況；真實程式的影響通常較小。

# RQ5：L1 容量與關聯度改變時，miss 組成是否符合 3C 模型？

趨勢驗證（PLAN §1.4 B，D072）。只判斷方向是否與預測一致；不一致時先查模擬器 bug。

## 預測

**出處：** Hill 的 3C 模型（Hill & Smith, "Evaluating Associativity in CPU Caches", IEEE Trans. Computers, 1989）；Hennessy & Patterson,《Computer Architecture: A Quantitative Approach》附錄 B（cold / capacity / conflict）與第 5 章（第四個 C：coherence miss）。

P1～P4 是 PLAN §1.4 B 表在 #39 中事先寫下的預測，原文照錄；P5 是針對本 workload 的補充。**揭露：** 寫 P5 之前，為了確認 workload 能正常結束，用預設參數（512 B 工作集）在 256 B、1 KiB、4 KiB × 1 / 2 / 4-way 試跑過一次。

| 編號 | 預測 | 理由 |
|---|---|---|
| P1 | cold miss 不隨容量改變 | cold miss 由「第一次碰到的 line 數」決定，只和程式與 line size 有關 |
| P2 | 容量大於工作集後，capacity miss 降到 0 | 全關聯的影子 cache 放得下整個工作集，就不會因容量不足而 miss |
| P3 | conflict miss 隨關聯度提高而減少 | 映射到同一個 set 的 line 有更多 way 可放 |
| P4 | coherence miss 不會因容量變大而減少 | coherence miss 來自別的核的寫入，加大容量擋不住 invalidation |
| P5 | 本 workload 的 conflict miss：direct-mapped 時很多，2-way 以上為 0 | `a[i]` 與 `b[i]` 相隔 8 KiB，在所有 ≤ 8 KiB 的 L1 中落在同一個 set；2 個 way 就放得下這一對 |

## 設定

（跑完後填寫）

## 結果

（跑完後填寫）

## 結論

（跑完後填寫）

## 限制

- 替換策略是**真正的 LRU**（D040）。真實硬體在高關聯度時多用 PLRU，4-way 的結果可能不同；1 / 2-way 不受影響。capacity / conflict 的分類也以 LRU 為準：主 cache 與全關聯影子 cache 都用 LRU，比較的只有「關聯度」一個變數。
- coherence miss 採「coherence 優先」的定義（D041）：line 在 cache 裡時被 invalidate，之後的 miss 一律算 coherence；如果 line 在被 invalidate 之前已經被替換出去，之後的 miss 算 capacity 或 conflict。
- stack 存取照常計入（MET-7）；本 workload 的迴圈變數都在暫存器，stack 只在 `crt0` 與函式進出時用到。
- 時序是簡化的，只看相對趨勢（PLAN §1.4 限制）。

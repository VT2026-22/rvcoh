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

- 繪圖需要 `matplotlib`，可用 `python -m pip install -e ".[exp]"` 安裝。
- `python -m experiments.rq5_l1_capacity.run`，再 `python -m experiments.rq5_l1_capacity.plot`；輸出在 `results/rq5/`。
- 未完成或交叉檢查失敗時，掃描會保留 CSV 並回傳結束碼 1。繪圖要求每個預定組合有一筆通過檢查的樣本。
- 掃描：`l1d.size`（256 B、512 B、1 / 2 / 4 / 8 KiB）× assoc（1 / 2 / 4）× 每核工作集（512 B、2 KiB，即 `param_elems` 64、256），共 36 次執行。
- 固定：2 核、MESI、16-byte line、每核掃描 8 趟（`param_passes`），其他為預設，不開抖動（D043），checker 開啟。
- 36 次全部 `finished`，交叉檢查全過，checker 零違規。

## 結果

![RQ5](../../docs/report/figures/rq5_l1_capacity.png)

工作集 2 KiB 的數字（兩核合計；虛線位置 = 工作集）：

| assoc | L1 | cold | capacity | conflict | coherence | 總 cycle |
|---|---|---|---|---|---|---|
| 1 | 256 B | 260 | 1799 | 6144 | 8 | 164249 |
| 1 | 2 KiB | 260 | 1792 | 6144 | 15 | 164018 |
| 1 | 8 KiB | 260 | 0 | 7936 | 15 | 164018 |
| 2 | 256 B | 260 | 1799 | 0 | 7 | 42764 |
| 2 | 2 KiB | 260 | 28 | 0 | 7 | 18719 |
| 2 | 4 KiB | 260 | 0 | 0 | 15 | 18284 |
| 4 | 4 KiB | 260 | 0 | 0 | 15 | 18284 |

| 預測 | 結果 | 一致？ |
|---|---|---|
| P1 cold miss 不隨容量改變 | 每個工作集各自固定（512 B：68；2 KiB：260），與容量、關聯度都無關 | 是 |
| P2 容量大於工作集後 capacity miss 降到 0 | 兩個工作集都在「L1 > 工作集」的第一個點（1 KiB、4 KiB）降到 0；L1 剛好等於工作集時仍有少量（還要放 stack 與 `progress` line） | 是 |
| P3 conflict miss 隨關聯度提高而減少 | 1-way 有數千次；2-way、4-way 在所有容量都是 0 | 是 |
| P4 coherence miss 不會因容量變大而減少 | 不但沒減少，反而從 7～8 次**增加**到 15 次（見下方說明） | 是 |
| P5 本 workload 的 conflict 在 2-way 以上為 0 | 是 | 是 |

**說明：**
- **P4 為什麼反而增加：** coherence miss 採「coherence 優先」的定義（D041）：line 在 cache 裡時被 invalidate，之後的 miss 才算 coherence。L1 很小時，`progress` line 在下一次被對方寫之前就先被工作集擠出去了，所以之後的 miss 算成 capacity；L1 夠大時它一直留在 cache 裡，每一趟都會被對方 invalidate，所以每核 8 趟中有 7～8 次算 coherence（第一次是 cold）。數量的上限由「趟數」決定，不由容量決定，符合 coherence miss 的本質。
- **1-way 的 conflict miss 隨容量「變多」：** 總 miss 數幾乎不變（工作集 2 KiB 時都約 8200 次），只是分類改變了：全關聯影子 cache 變大後放得下工作集，原本算 capacity 的 miss 就改算 conflict。這個 workload 刻意讓 `a[i]` 與 `b[i]` 互相衝突，所以 direct-mapped 加大容量完全沒有幫助：總 cycle 從 164249 只降到 164018；2-way 則在容量超過工作集時從 42764 降到 18284（2.3 倍）。
- **L1 = 工作集時，各關聯度的 capacity miss 不同**（工作集 2 KiB、L1 2 KiB 時，1-way 1792 次、2-way 28 次、4-way 31 次）：capacity miss 的定義是「實際 cache miss，且同容量的全關聯 LRU 也 miss」。循環掃描剛好比容量大一點時，全關聯 LRU 每次都把馬上要用的 line 換掉，反而比 set-associative 差；所以有些全關聯會 miss 的存取，在 2-way 中是 hit，不計入。這是 LRU 的已知特性，不是 bug。

## 結論

五條預測全部一致：模擬器的 miss 分類符合 3C（加上 coherence）模型。cold miss 只由程式決定；capacity miss 在容量超過工作集後消失；conflict miss 由關聯度決定；coherence miss 由其他核的寫入決定，加大容量不會讓它減少。direct-mapped 在位址互相衝突時，加大容量幾乎沒有效果，2-way 才能消除這類 miss。

## 限制

- 替換策略是**真正的 LRU**（D040）。真實硬體在高關聯度時多用 PLRU，4-way 的結果可能不同；1 / 2-way 不受影響。capacity / conflict 的分類也以 LRU 為準：主 cache 與全關聯影子 cache 都用 LRU，比較的只有「關聯度」一個變數。
- coherence miss 採「coherence 優先」的定義（D041）：line 在 cache 裡時被 invalidate，之後的 miss 一律算 coherence；如果 line 在被 invalidate 之前已經被替換出去，之後的 miss 算 capacity 或 conflict。
- stack 存取照常計入（MET-7）；本 workload 的迴圈變數都在暫存器，stack 只在 `crt0` 與函式進出時用到。
- 時序是簡化的，只看相對趨勢（PLAN §1.4 限制）。

# rvcoh 模擬器驗證：精簡版

> 完整報告：[validation_report.md](validation_report.md)

**問題：** rvcoh 是一個多核心 RISC-V cache coherence 教學模擬器（RV32IM、每核 private L1、snooping bus、MSI / MESI / MOESI）。它算出來的結果能不能信？

**答案：** 在我們測過的範圍內可以，但還差一層證據（M7.8）。

## 正確性驗證

10 支程式 × 3 個 protocol × 27 種 L1 配置，共 810 次執行，checker 全程開啟：

| 檢查 | 結果 |
|---|---|
| coherence invariant（每個 cycle 檢查 Single-Writer，每次 load 檢查讀到最後寫入的值） | 0 次違規 |
| 與無 cache 參考模型的最終記憶體比對（729 次） | 全部相同 |
| 統計數字交叉檢查 | 0 次失敗 |
| protocol 轉移表逐列對照規格文件（測試直接讀文件中的表格） | 194 項全過 |

**尚未完成（M7.8）：** 在 checker 中植入 bug，證明它真的抓得到錯；以隨機壓力測試證明轉移表的每一列都被測到。#40 的初步結果中，植入的 3 種 bug 都被抓到。

## 趨勢驗證：16 條預測全部一致

每個問題都**先 commit 教科書預測的方向，再跑實驗**。

| 問題 | 關鍵結果 |
|---|---|
| **RQ1** 有沒有重現 false sharing？ | 兩核的計數器在同一條 line 時，每核每次迭代恰好 1 次 coherence miss，cycle 數是分開放時的 2.3 倍；分開放後 coherence miss 為 0。不受 line size 與 protocol 影響 |
| **RQ5** miss 組成符合 3C 模型嗎？ | cold miss 固定；L1 大於工作集後 capacity miss 歸 0；conflict miss 只出現在 direct-mapped；coherence miss 不隨容量減少 |
| **RQ2** protocol 差異符合設計意圖嗎？ | MESI 的 `E` 讓私有資料的 `BusUpgr` 歸 0，cycle 數少 13～17%；MOESI 的 `O` 讓 snoop 寫回歸 0，其他指標完全不變 |

![RQ2](figures/rq2_protocols.png)

## 要注意的地方

- **MOESI 省下寫回，但不省時間：** 本模型中 snoop 寫回不計時，所以效益只出現在 DMEM 寫入次數。
- **RQ5 的 coherence miss 反而隨容量增加：** L1 很小時，共用的 line 在被 invalidate 之前就先被擠出 cache，之後的 miss 算成 capacity。這是分類定義的結果，不是錯誤。
- **趨勢一致不代表接近真實硬體：** 時序是簡化的（固定延遲、atomic bus、in-order），只能做相對比較；workload 是刻意放大效果的小程式。

## 重現

```powershell
pip install -e ".[dev,exp]"
python -m experiments.val_correctness.run
python -m experiments.rq1_false_sharing.run    # rq2_protocols、rq5_l1_capacity 同理
```

模擬完全確定；在乾淨的 commit `47e8b90` 上重跑全部 930 次執行，數字逐一相同。

# rvcoh 模擬器驗證報告

> 專案：rvcoh，RISC-V 多核心 L1 cache coherence 教學模擬器
> 範圍：PLAN §1.4（D072、D076）的正確性驗證（VAL）與趨勢驗證（RQ1、RQ2、RQ5）

## 摘要

rvcoh 是一個給大學生看的教學模擬器：多顆 RV32IM 核心跑 C 程式，每核有一個 private L1 data cache，透過 snooping bus 以 MSI、MESI 或 MOESI 維持 coherence，畫面逐 cycle 顯示每條 cache line 的狀態。學生在畫面上看到的現象要可信，模擬器本身必須先被驗證。

本報告回答一個問題：**這個模擬器算出來的結果能不能信？** 我們分兩部分回答：

1. **正確性驗證：** 10 支 C 程式 × 3 個 protocol × 27 種 L1 配置共 810 次執行，加上 600 次 4 核隨機壓力測試。checker 全程開啟，結果是零次 coherence 違規、零次統計交叉檢查失敗，可比對的 729 次執行最終記憶體都與無 cache 的參考模型完全相同。protocol 實作與規格文件的轉移表逐列一致；壓力測試執行到了三個 protocol 規格表中每一條可能發生的列。故意植入的 10 種 protocol bug，只要被觸發，425 次全部被 checker 抓到。
2. **趨勢驗證：** 針對 false sharing（RQ1）、protocol 差異（RQ2）、L1 容量與 miss 組成（RQ5）三個問題，**先寫下教科書預測的方向，再執行實驗**。16 條預測全部與結果一致。

驗證過程中曾發現 checker 的一個盲點：它原本只檢查被讀到的值，看不到留在 cache 裡、從未被讀到的舊資料。我們因此在 checker 加入第三條檢查：每個 cycle，每條有效 cache line 都必須等於最新的資料（3.1 節、D080）。加入後全部實驗重跑，RQ 的數字完全不變，所有執行仍然零違規。整個驗證過程沒有在模擬器的模擬邏輯中發現 bug；找到的 bug 都在這次新寫的實驗工具與一個測試裡，已在產生最終數字前修正（3.3 節）。第 5 節逐項說明每一種驗證能證明什麼、看不到什麼錯，以及哪些結論可以相信、哪些還不能。

## 1. 模擬器概要

本節只說明讀懂驗證結果所需的部分；完整設計見 `docs/PROJECT_PLAN.md`、`docs/architecture.md`、`docs/cache_and_bus.md`。

| 元件 | 本模擬器的做法 |
|---|---|
| 核心 | RV32IM，in-order、blocking；每條指令基本 1 cycle；沒有 store buffer |
| 記憶體 | IMEM 與 DMEM 實體分開；指令 fetch 不經 cache、不上匯流排 |
| L1 data cache | 每核一個，write-back、write-allocate；大小、line size、關聯度由 config 決定；替換採真正的 LRU |
| 匯流排 | 一次一筆交易（atomic bus），round-robin 仲裁；交易種類 `BusRd`、`BusRdX`、`BusUpgr`、`WriteBack` |
| 延遲（預設） | DMEM 20 cycles；cache-to-cache 傳輸 5 cycles；`BusUpgr` 1 cycle；snoop 時順便寫回 DMEM **不另外計時** |
| protocol | MSI、MESI、MOESI 各一個獨立的檔案，與 `docs/protocols/*.md` 的表格一一對應。只有 dirty 的 `M`、`O` 會供應資料，`E`、`S` 不供應（D038） |

**記憶體模型：** 核心 in-order、沒有 store buffer、匯流排一次只做一筆交易，所以模擬器在設計上就是 sequential consistency（D002）。

**兩個驗證工具：**

- **Checker：** 一個不屬於硬體的參考模型，扮演硬體驗證中的 scoreboard 角色，有三種檢查。
  - **值的檢查：** 每次 store 時把寫入的值記進影子記憶體；每次 load 時比對讀到的值與影子記憶體，不一致當場報錯，等於檢查「每個 load 都讀到最後寫入的值」。
  - **狀態的檢查：** 每個 cycle 掃描所有 cache，檢查 Single-Writer（某核可以直接寫一條 line 時，其他核都必須是 `I`）與「最多一個 dirty owner」。Single-Writer 對應 SWMR invariant。
  - **line 內容的檢查（D080）：** 同一次掃描中，檢查每條有效 line 的內容都等於影子記憶體，也就是每一份副本都是最新的資料，不論之後有沒有 load 讀它。值的檢查與這一項合起來即 data-value invariant。

  checker 不寫死任何狀態名稱：「可寫」與「dirty」由 protocol 的介面推導，所以同一個 checker 適用三個 protocol。
- **Golden model：** 同一支程式關掉 cache，每一輪讓每核直接讀寫 DMEM 執行一整條指令。它只用於最終結果與執行交錯無關的程式（各核只寫自己的資料，或以旗標同步），比較最終的整塊 DMEM。比較時，有 cache 的一方用「dirty L1 優先」的方式讀出。

**Miss 分類：** 每次 miss 分成 cold、capacity、conflict、coherence 四類。capacity 與 conflict 的區分靠一個同容量、全關聯、LRU 的影子 cache：影子也 miss 算 capacity，影子 hit 算 conflict。line 在 cache 裡時被別的核 invalidate，之後的 miss 一律算 coherence（「coherence 優先」，D041）。

## 2. 驗證方法

### 2.1 正確性驗證分四層（D076）

光說「checker 零違規」不夠：還要證明 checker 真的抓得到錯，而且測試真的跑到了各種情況。所以正確性驗證分四層：

| 層次 | 要回答的問題 | 驗證項目 | 狀態 |
|---|---|---|---|
| 1. 判斷依據可信 | 有 cache 與無 cache 的結果是否一致？checker 能否抓到植入的錯誤？ | VAL-1 golden model 一致；VAL-6 checker 故障注入 | 完成 |
| 2. 實作符合規格 | 程式和規格文件一致嗎？ | VAL-3 轉移表逐列；VAL-4 miss 分類；VAL-5 統計自洽 | 完成 |
| 3. 測得夠深 | 少見的競爭情況有跑到嗎？ | VAL-7 隨機壓力測試與轉移表涵蓋率 | 完成 |
| 4. 報告用的執行沒有出錯 | demo 與實驗實際跑的程式有沒有違規？ | VAL-2 checker 零違規 | 完成 |

### 2.2 趨勢驗證：先預測、再實驗

趨勢驗證不是要產生新的架構知識，而是檢查模擬器有沒有違反已知的行為。每個 RQ 的流程如下：

1. 在 `experiments/<RQ>/README.md` 寫下預測的方向與出處（教科書或 protocol 的設計意圖），**先 commit**。
2. 寫 `run.py` 掃描參數，checker 全程開啟。
3. 逐條比對預測與結果；不一致時先查模擬器的 bug，查清楚才寫結論。

每個 PR 的說明都列出「預測」那個 commit 的編號，可以用 git 歷史確認預測早於結果。只有一個例外：RQ5 的 P5 是在試跑一次之後才寫的，這點已在該 README 揭露。P1～P4 照錄 #39 事先寫在 PLAN 中的預測。

### 2.3 實驗設定的共同點

- 所有指標的定義見 `docs/metrics.md`；每次執行輸出一列 `runs.csv`，含完整 config、所有指標、各核結束碼與交叉檢查結果（MET-6）。
- 量整次執行（reset 到全部核結束），不另設量測區段（D077）。
- 不開匯流排延遲抖動，模擬完全確定：同一組參數必定得到同樣的數字。
- workload 的大小用程式中的具名全域變數（`param_*`）設定，同一支 ELF 可以跑多組參數（D078）。
- 每個 workload 都會自己檢查結果，結果錯誤時以非 0 的結束碼結束；所有被採用的執行都以 0 結束。

## 3. 正確性驗證結果

`python -m experiments.val_correctness.run` 的結果（明細見 `experiments/val_correctness/README.md`）。C 程式的掃描範圍：10 支程式 × MSI / MESI / MOESI × `l1d.size` 256 B / 1 KiB / 4 KiB × line size 16 / 32 / 64 bytes × 1 / 2 / 4-way。壓力測試：4 核、隨機的 byte / half / word 讀寫集中在 6 個共用的 16-byte 區塊、5 組很小的 L1（含 32 與 64-byte line）、開啟延遲抖動，3 個 protocol × 5 組 L1 × 40 個 seed。

| 項目 | 範圍 | 結果 |
|---|---|---|
| 正常結束 | 810 次 C 程式 + 600 次壓力測試 | 全部正常結束 |
| VAL-1 golden model 一致 | 9 支程式 × 81 種設定 = 729 次 | 全部相同 |
| VAL-2 checker 零違規（含 line 內容檢查） | 810 次 C 程式 + 600 次壓力測試（壓力測試約 155 萬個 cycle） | 0 次違規 |
| VAL-5 統計自洽 | 同上 1410 次 | 0 次交叉檢查失敗 |
| VAL-6 故障注入 | 10 個 mutant × 50 次 | 觸發 bug 的 425 次全部抓到（3.1 節） |
| VAL-7 涵蓋率 | 規格表中可能發生的列 | 壓力測試 100%（MSI 16 / 16、MESI 22 / 22、MOESI 28 / 28）（3.2 節） |
| VAL-1 單元與整合測試 | `test_system_golden.py`、`test_workloads.py` | 58 passed |
| VAL-2 單元與整合測試 | `test_checker.py`、`test_mesi_system.py`、`test_moesi_system.py` | 78 passed（含 D080 的 line 內容測試） |
| VAL-3 轉移表逐列符合規格 | `test_msi.py`、`test_mesi.py`、`test_moesi.py` | 194 passed |
| VAL-4 miss 分類與手算一致 | `test_miss_classifier.py` | 31 passed |
| VAL-5 單元與整合測試 | `test_stats.py`、`test_stats_resume.py`、`test_system_monitoring.py` | 69 passed |
| VAL-6 單元與整合測試 | `test_system_monitoring.py`、`test_val_fault_injection.py` | 32 passed |
| VAL-7 單元與整合測試 | `test_val_stress_coverage.py` | 9 passed |

- **程式：** 三個教學情境（two_harts、hello_harts、matmul）、matmul 故意有 race 的對照程式、兩個 ISA 測試（RV32I 37 條指令、RV32IM）與四個驗證用 workload。有 race 的程式最終值取決於交錯，不做 golden 比對，只靠 checker。
- **VAL-3 的做法：** 測試程式直接讀取 `docs/protocols/*.md` 的 Markdown 表格，逐列呼叫 protocol 比對（D054）。只改程式不改文件，或只改文件不改程式，測試都會失敗。
- **壓力測試與故障注入**改寫自 #40（張毓倫）。#40 原有的 litmus 測試（MP、CoRR、SB）沒有納入，原因見 3.3 節。

### 3.1 VAL-6：checker 抓得到錯嗎？

每個 mutant 只把某個 protocol 規格表的**一列**改成典型的 coherence bug，並取代所有地方的 protocol，包括 checker 內部，就和真的寫錯 protocol 檔一樣。每個 mutant 在壓力測試上跑 50 次。

mutant 在被改的那一列第一次被用到之前，行為和正確的 protocol 完全相同。所以只要看正確 protocol 在同一組設定與 seed 下有沒有用到那一列，就能區分「bug 沒被觸發」與「bug 觸發了卻沒被抓到」。

| mutant（被改的那一列） | 觸發 bug / 執行 | 抓到 | 第一個抓到的檢查 |
|---|---|---|---|
| MSI：snoop `S` + `BusUpgr` → 仍是 `S`（#40） | 50 / 50 | 50 | 狀態檢查：Single-Writer |
| MSI：snoop `M` + `BusRd` → 仍是 `M`（#40） | 50 / 50 | 50 | 狀態檢查：Single-Writer |
| MESI：evict `M` → 不寫回（#40） | 20 / 50 | 20 | line 內容檢查 |
| MSI：snoop `M` + `BusRd` → `S` 但不寫回 | 50 / 50 | 50 | line 內容檢查 |
| MSI：snoop `M` + `BusRdX` → `I` 但不供應 | 50 / 50 | 50 | line 內容檢查 |
| MESI：snoop `E` + `BusRd` → 仍是 `E` | 35 / 50 | 35 | 狀態檢查：Single-Writer |
| MESI：fill `BusRd`（有共享）→ `E` | 50 / 50 | 50 | 狀態檢查：Single-Writer |
| MOESI：snoop `O` + `BusRd` → 不供應 | 50 / 50 | 50 | line 內容檢查 |
| MOESI：snoop `O` + `BusUpgr` → 仍是 `O` | 50 / 50 | 50 | 狀態檢查：Single-Writer |
| MOESI：evict `O` → 不寫回 | 20 / 50 | 20 | line 內容檢查 |

- **沒觸發的 75 次**發生在 L1 較大的設定：dirty line 沒被擠出，或沒發生 `E` 被讀。bug 沒有出現，不算 checker 漏看。
- **這張表經過一次修正。** 第一次執行時（M7.8），checker 還只有值與狀態兩種檢查，結果是 425 次中抓到 424 次。漏掉的那一次（MOESI `O` 不供應，32 B 1-way，seed 1）：bug 觸發了 7 次，讀的一方從 DMEM 拿到部分過時的 line，cache 裡累計有 1234 個（cycle × line）持有舊的 byte；但程式讀的字剛好都不是舊的，那些 line 之後又被 invalidate，舊資料始終沒被任何 load 讀到，程式結果也是對的。值的檢查只看被讀到的值，所以沒有報錯。對教學模擬器來說這仍是問題，因為 UI 會直接顯示 cache 內容。因此 M7.9 在 checker 加入 line 內容檢查（D080），這次執行在舊資料出現的那個 cycle 就被抓到。
- 「第一個抓到的檢查」是指最先報錯的那一項。line 內容檢查在舊資料一出現就報錯，所以原本要等到 load 才由值的檢查抓到的 5 種 bug，現在都由它先抓到。它不依賴 protocol 介面，因此兩個「evict 不寫回」的 mutant 雖然同時改變了 checker 判斷「dirty」的依據（使「最多一個 owner」的檢查失效），也不影響它。這是第 5 節「同源」問題的實例，也說明了為什麼不依賴 protocol 的檢查特別重要。

### 3.2 VAL-7：測得夠深嗎？

在 cache、匯流排與 protocol 之間放一個記錄器，數規格表每一列被用了幾次。checker 自己的詢問與 debug read 不算。目標是「可能發生的列」：標為「報錯」的不可能組合不算；snoop 與 evict 表中狀態為 `I` 的列也不算，因為 cache 沒有這條 line 時根本不會詢問 protocol。

| protocol | 目標列數 | 壓力測試涵蓋 | 真實 C 程式涵蓋 | C 程式沒跑到的列 |
|---|---|---|---|---|
| MSI | 16 | 16 | 16 | — |
| MESI | 22 | 22 | 20 | snoop `S` + `BusRd`、`S` + `BusRdX` |
| MOESI | 28 | 28 | 23 | snoop `S` + `BusRd`、`S` + `BusRdX`、`O` + `BusRd`、`O` + `BusRdX`；evict `O` |

C 程式最多 2 核，沒跑到的列都需要第三個 cache 在旁邊持有 `S` 或 `O`，或 `O` 被擠出 cache。這說明壓力測試是必要的：只靠 C 程式，MOESI 有 5 列從未被驗證。MOESI 的 200 次壓力測試都出現了「一個 `O` 加至少兩個 `S`」這個只有 3 核以上才會發生的情況。

### 3.3 驗證過程中發現的問題

| 問題 | 在哪裡 | 是 bug 嗎？ | 對報告數字的影響 | 處理 |
|---|---|---|---|---|
| checker 原本只比對被讀到的值，看不到留在 cache 裡、沒人讀的舊資料 | `rvcoh/checker.py` | **不是 bug**：checker 照當時的規格（cache_and_bus.md §3.10）運作，這是規格的範圍不足。只有 protocol 寫錯時才會出現這種舊資料 | 無（加入新檢查後重跑，RQ 數字完全不變） | 規格與 checker 加入 line 內容檢查（M7.9，D080） |
| #40 的 SB litmus 在 20 個 seed × 3 組 cache 參數下，16 組結果全是 `(1, 1)`，只測到一種交錯 | #40 的測試 | 測試設計的弱點：兩核同時起跑，延遲抖動不足以讓其中一核跑到前面 | 無（不納入本報告） | 改用轉移表涵蓋率衡量「測得夠深」（D076）。另外，本模擬器在設計上就是 sequential consistency，litmus 的結果由設計保證 |
| 寫 CSV 時，欄位只取第一列；不同 workload 的 `param.*` 欄位會被丟掉 | `experiments/common.py` | 是 | 只影響 RQ2 的 CSV；發現時就修正了，所有數字都是修正後重跑的 | 改為取所有列欄位的聯集，並補測試 |
| 涵蓋率解析器讀錯 MSI 只有兩欄的 fill 表 | `experiments/val_correctness/coverage.py` | 是 | 無：在產生任何結果前就直接報錯 | 兩欄的表視為不看 `shared` |
| MOESI 整合測試中，兩個 Hart 的程式在 IMEM 重疊，測試失敗 | `tests/integration/test_moesi_system.py` | 是（測試本身寫錯） | 無 | 加大每個 Hart 的程式空間 |

**整個驗證過程沒有在模擬器的模擬邏輯（cache、匯流排、protocol、Hart）中發現 bug**；`rvcoh/` 唯一的修改是擴大 checker 的檢查範圍。這句話可能有兩種解讀：模擬器確實寫得正確，或是驗證不夠敏感、bug 沒被找到。目前前者較有根據：VAL-6 證明 checker 抓得到 10 種典型的 protocol bug（觸發後 425 次全部抓到），壓力測試涵蓋了規格表每一條可能發生的列，line 內容檢查也沒有在任何正確 protocol 的執行中發現舊資料。但這不能完全排除後者，第 5 節說明了各項檢查仍看不到的錯。

## 4. 趨勢驗證結果

三個 RQ 的完整數據與討論在各自的 `experiments/<RQ>/README.md`。

### 4.1 RQ1：模擬器有沒有重現 false sharing？

**Workload：** 2 核，每核把**自己的**計數器加 N 次。packed 表示兩個計數器在同一個 16-byte 區塊，在 16 / 32 / 64 bytes 的 line 中都共用一條 line；padded 表示兩個計數器相距 64 bytes。掃描 protocol × line size × 擺放 × N，共 72 次執行。

**出處：** 兩核寫同一條 line 上的不同字，每次寫入都會 invalidate 對方的副本（Hennessy & Patterson 第 5 章）。

![RQ1](figures/rq1_false_sharing.png)

| 預測 | 結果 |
|---|---|
| P1 packed 的 coherence miss 與 N 成正比 | 每核每次迭代**恰好** 1 次 |
| P2 padded 的 coherence miss 為 0 | 所有組合都是 0 |
| P3 packed 的總 cycle 數較大，差距隨 N 增加 | N = 400 時 4892 對 2092 cycles，2.3 倍 |
| P4 16 / 32 / 64 bytes 的 line 都成立 | 三種 line size 的數字完全相同 |
| P5 三個 protocol 的方向相同 | coherence miss、invalidation、cycle 數完全相同 |

**結論：** 五條預測全部一致。line size 沒有影響，因為 packed 的兩個計數器在三種 line size 下都在同一條 line，padded 的則都在不同 line。

### 4.2 RQ5：L1 容量與關聯度改變時，miss 組成是否符合 3C 模型？

**Workload：** 2 核，每核重複掃描自己的陣列 `a`、`b`，每趟結束時寫一次共用的 `progress` line。`b` 剛好在 `a` 之後 8 KiB，所以 `a[i]` 與 `b[i]` 在所有 ≤ 8 KiB 的 L1 中都落在同一個 set。掃描 L1 大小 256 B～8 KiB × 1 / 2 / 4-way × 每核工作集 512 B、2 KiB，共 36 次執行（MESI、16-byte line）。

**出處：** Hill 的 3C 模型（Hill & Smith 1989），加上多處理器的第四個 C：coherence miss（Hennessy & Patterson 第 5 章）。

![RQ5](figures/rq5_l1_capacity.png)

| 預測 | 結果 |
|---|---|
| P1 cold miss 不隨容量改變 | 每個工作集各自固定（68、260 次） |
| P2 容量大於工作集後，capacity miss 降到 0 | 兩個工作集都在「L1 > 工作集」的第一個點降到 0 |
| P3 conflict miss 隨關聯度提高而減少 | 1-way 有數千次；2-way、4-way 都是 0 |
| P4 coherence miss 不會因容量變大而減少 | 不但沒有減少，反而從 7～8 次增加到 15 次 |
| P5 本 workload 的 conflict miss 在 2-way 以上為 0 | 是 |

**結論：** 五條預測全部一致。另外有兩個現象需要說明：

- **P4 的 coherence miss 反而增加：** 這是「coherence 優先」定義（D041）的結果。L1 很小時，`progress` line 還沒被對方 invalidate 就先被工作集擠出 cache，之後的 miss 算成 capacity；L1 夠大時它一直留在 cache 裡，每一趟都被 invalidate。coherence miss 的上限由「趟數」決定，不由容量決定。
- **direct-mapped 加大容量幾乎沒有效果：** 工作集 2 KiB 時，總 miss 數在所有容量下都約 8200 次，只是從 capacity 被重新歸類成 conflict。總 cycle 數從 164249 降到 164018，幾乎沒變；2-way 則在容量超過工作集時從 42764 降到 18284 cycles。

### 4.3 RQ2：MSI → MESI → MOESI 的差異是否符合 protocol 的設計意圖？

**Workload：**
- **private_rw**（S4）：2 核各自先讀後寫自己的陣列，完全沒有共享。
- **producer_consumer**（S5）：hart 0 每輪寫一個 buffer，hart 1 讀；兩核用一般 load / store 的旗標同步，這在 sequential consistency 下是正確的。

掃描 3 個 protocol × 2 個 workload × 2 種大小，共 12 次執行。

**出處：** MESI 的 `E` 讓沒有人共享的資料寫入時不必上匯流排（Papamarcos & Patel 1984）；MOESI 的 `O` 讓 dirty 資料可以分享而不寫回記憶體（Sweazey & Smith 1986）。

![RQ2](figures/rq2_protocols.png)

| 預測 | 結果 |
|---|---|
| P1 private_rw：MESI、MOESI 的 `BusUpgr` 為 0 | MSI 64 次與 1024 次；MESI、MOESI 都是 0 |
| P2 private_rw：總 cycle 數 MESI < MSI，MOESI = MESI | MESI 少 13% 與 17%；MOESI 與 MESI 完全相同 |
| P3 private_rw：miss 數相同，沒有 cache-to-cache 傳輸 | 完全相同；c2c 為 0 |
| P4 producer_consumer：MOESI 沒有 snoop 寫回 | MOESI 0 次；MSI、MESI 48 次與 144 次 |
| P5 producer_consumer：各類交易數相同 | 三個 protocol 完全相同 |
| P6 producer_consumer：MOESI 與 MESI 的 cycle 數差 < 1% | 完全相同 |

**結論：** 六條預測全部一致，每多一個狀態只帶來它設計要帶來的那一個效果：

- **MSI → MESI：** 私有資料先讀後寫時不再需要 `BusUpgr`，總 cycle 數少 13～17%。producer_consumer 的資料一直有兩核共用，`E` 沒有機會出現，所以兩者完全相同。
- **MESI → MOESI：** dirty 資料被讀取時不必寫回 DMEM，snoop 寫回降為 0，其他交易與 cycle 數不變。

## 5. 每一項驗證能證明什麼

「零違規」「全部相同」聽起來很強，但每一項檢查都有它看不到的錯。判斷一項檢查有多可信，關鍵在於：**拿來判斷對錯的依據，和被檢查的程式是不是同一個來源？** 如果是，兩邊會一起錯，檢查就看不出來。本報告稱之為「同源」問題。

### 5.1 逐項說明

| 項目 | 它真正證明的 | 它看不到的錯 | 可信度 |
|---|---|---|---|
| **VAL-1** golden model 一致 | 加上 cache 與匯流排之後，程式的最終記憶體與不經 cache 時相同 | golden model 與有 cache 的模擬共用 decoder、ALU、ELF loader，指令本身算錯時兩邊一起錯（這部分由 ISA 測試負責）。只比較最終結果，有 race 的程式不比較 | 對 coherence 高 |
| **VAL-2** checker 零違規 | **值的檢查**與 **line 內容檢查**：每個 load 都讀到最後寫入的值，而且每個 cycle 每條有效 line 都是最新的資料。這兩項不依賴 protocol，是整套驗證最可靠的部分 | **狀態檢查**中的「可寫」「dirty」是從 protocol 本身推導出來的，protocol 的狀態定義錯了，checker 會跟著錯。「最後寫入」依模擬器自己的執行順序，所以看不出時序或仲裁的錯。零違規只代表被執行到的情況沒出錯 | 值與 line 內容的檢查高；狀態檢查中等 |
| **VAL-3** 轉移表符合規格 | 程式與 `docs/protocols/*.md` 逐列相同 | **規格文件本身設計錯誤**：文件與程式出自同一批人，這項只證明「照文件做」，不證明「文件對」。也不檢查 cache 與匯流排有沒有正確套用 protocol 的回答（那部分靠 VAL-1、VAL-2） | 對「照規格做」高；對「規格正確」沒有證明力 |
| **VAL-4** miss 分類 | 與手算的存取序列一致 | 手算的人與寫分類器的是同一批人；「coherence 優先」等定義本身是一種選擇（D041）；沒測到的邊界情況 | 中等 |
| **VAL-5** 統計自洽 | 各計數器之間的交叉檢查（metrics.md §3）都成立 | **一致地算錯**：例如 miss 與 `BusRd` 同時多算，交叉檢查照樣通過。它只證明自洽，不證明每個數字都對 | 低到中 |
| **VAL-6** checker 故障注入 | 10 種植入的 bug，觸發後 425 次全部抓到；line 內容檢查與狀態檢查各自抓到其中 5 種 | 10 個 mutant 是挑過的典型 bug，不是每一列都做了 mutant | 高，但只限這 10 種 bug |
| **VAL-7** 涵蓋率 | 壓力測試執行到了三個 protocol 規格表中每一條可能發生的列，而且零違規（包括 line 內容檢查） | 只數「每一列有沒有被執行」，不數各種前後情境；壓力測試是手寫的指令序列，不經過 C 編譯器 | 對「每一列都被測到」高 |

### 5.2 不依賴上述檢查的旁證：手算吻合

VAL-5 只證明計數器彼此一致。下面幾個數字可以不靠模擬器、只從程式的存取模式用手算推出來，而實測**完全吻合**。這說明至少在這些存取模式下，計數器算的是對的：

| 數字 | 手算 | 實測 |
|---|---|---|
| RQ1 packed 的 coherence miss | 2 核 × N 次迭代 | 2N |
| RQ2 MSI 的 `BusUpgr`（private_rw） | 2 核 × 32 條 line；2 核 × 128 條 × 4 趟 | 64；1024 |
| RQ2 MSI、MESI 的 snoop 寫回（producer_consumer） | 8 輪 ×（buffer 4 條 + `flag` + `ack`） | 48 |
| RQ5 1-way、L1 1 KiB 的 conflict miss | 2 核 × 8 趟 × 128 次存取 − 64 次 cold | 1984 |
| RQ5 cold miss（工作集 512 B） | 2 核 × 32 條陣列 line + 4 | 68 |

RQ5 cold miss 多出的 4 條是參數、`progress` 等非陣列的 line，沒有逐條核對。

### 5.3 補上「2 核以上」的缺口

VAL 掃描用的 C 程式最多 2 核，但 MOESI 最關鍵的情況是「一條 line 在一個 cache 是 `O`、在另外兩個以上的 cache 是 `S`」，至少要 3 核才會出現。3.2 節的涵蓋率表顯示，只靠 C 程式，MOESI 有 5 列、MESI 有 2 列從未被執行。VAL-7 的 4 核壓力測試補上了這個缺口：600 次執行零違規，MOESI 的 200 次都出現了「一個 `O` 加至少兩個 `S`」，三個 protocol 的每一條可能發生的列都被執行到。

### 5.4 該相信什麼、還不能相信什麼

**可以相信：**
- **這些程式在這些設定下，資料是對的。** golden model 與 checker 的值檢查是兩個不同的判斷依據，兩者都通過。
- **程式碼與 protocol 規格文件一致。**
- **三個 RQ 的趨勢方向在這個模型裡成立**，而且好幾個關鍵數字可以用手算驗證（5.2 節）。
- **高競爭的 4 核隨機存取下沒有出現 coherence 違規**，三個 protocol 都一樣，而且規格表的每一條可能發生的列都被執行到（3.2、5.3 節）。
- **checker 抓得到典型的 protocol bug**：10 種植入的 bug 觸發後全部被抓到（3.1 節）。
- **cache 裡沒有舊資料**：所有實驗（C 程式、壓力測試）的每個 cycle，每條有效 line 都等於最新的資料；教學情境與 UI 執行時也有同樣的檢查（D080）。

**還不能相信：**
- **「模擬器在任何程式下都正確」**：涵蓋率只證明每一列都被執行過，不證明每一列在所有前後情境下都正確；故障注入只測了 10 種挑過的 bug。
- **protocol 規格文件本身正確**：VAL-3 只證明程式照文件做；文件是否正確，要靠人對照教科書審。
- **時序與 cycle 數**：沒有獨立的判斷依據。checker 與 golden model 都不檢查時間，只有少數手算 cycle 數的單元測試。RQ 的 cycle 比較建立在「時序照規格實作」的假設上，而規格本身就是簡化模型。
- **miss 分類的邊界情況**，以及和定義有關的解讀（例如 RQ5 的 coherence miss 隨容量增加）。
- **沒測過的範圍**：3 核以上的真實 C 程式、大於 64 bytes 的 line、更多核心、A 擴充（LR/SC、AMO）。

### 5.5 撰寫者相同帶來的風險，以及下一步

本專案的模擬器程式、測試、workload、預測與本報告，大部分由同一位成員以 AI 工具（Claude Code）協助撰寫。這代表盲點可能是**相關的**：如果對某條規則的理解錯了，程式、測試與文件會一致地錯，所有檢查都會通過。最有效的對策是由**沒參與撰寫的成員**獨立審查。依效益排序，下一步是：

1. **獨立審查 protocol 規格**：由其他成員對照教科書審 `docs/protocols/*.md`。這是 VAL-3 無法涵蓋的部分。
2. **擴大故障注入**：對規格表的每一列自動產生 mutant，計算 mutation score，而不只是挑過的 10 種。
3. **時序的獨立檢查**：挑 2～3 個短程式，由人逐 cycle 手算，與模擬器比對。
4. **選做**：單核情況下，miss 分類與獨立的 cache 模擬器（例如 Dinero IV）比對。

## 6. 討論

**1. RQ1 與 RQ2 中，MOESI 減少了 DMEM 寫入次數。** 本模型的 snoop 寫回不另外計時（cache_and_bus.md §3.4），兩個實驗的總 cycle 數因此維持相同。真實硬體的效能差異取決於寫回佔用的頻寬與記憶體系統實作。

**2. 「E 不供應資料」讓 protocol 之間的差異可以清楚歸因。** D038 規定只有 dirty 的 `M`、`O` 供應資料。因此 RQ2 中 MSI → MESI 只差 `BusUpgr`，MESI → MOESI 只差 snoop 寫回，其他指標完全相同。若讓乾淨的副本也供應資料（Illinois 式），MESI 的優勢會混入「供應政策」的影響。

**3. Miss 分類的定義會影響數字，要先讀定義再解讀。** RQ5 中「coherence miss 隨容量增加」與「direct-mapped 的 conflict miss 隨容量增加」看似違反直覺，都是分類定義（D041、全關聯影子 cache）的直接結果，而不是模擬器的錯誤。報告與教學時應同時說明定義。

**4. 確定性讓結果可以重現。** 本報告的掃描關閉匯流排延遲抖動。第 8 節所列的四份輸出合計 930 次執行、約 269 萬個模擬 cycle。

## 7. 限制

- **趨勢一致不代表接近真實硬體。** 預測來自教科書與 protocol 的設計意圖，不是真實硬體的量測。方向一致只代表「模擬器沒有違反已知的行為」，不是新的研究發現。
- **時序是簡化的：** 固定延遲、atomic bus、in-order、沒有 store buffer、snoop 寫回不計時、沒有 write-back buffer。**絕對 cycle 數不代表真實硬體**，本報告只做相對比較。
- **workload 是小型、刻意設計的 C 程式。** 它們把每一種效果放大到最明顯，真實程式的影響通常較小。
- **替換策略是真正的 LRU。** 真實硬體在高關聯度時多用 PLRU，4-way 的結果可能不同。
- **正確性驗證的範圍有限。** 故障注入只測了 10 種挑過的 bug；涵蓋率只證明每一列都被執行過（詳見第 3、5 節）。
- **真實 C 程式只驗證到 2 核。** 4 核只有手寫指令的隨機壓力測試（5.3 節）。核心數擴展（原 RQ4）與 lock 寫法（原 RQ3）依 D072 移到選做。

## 8. 重現方式

核對環境為 Windows、Python 3.10.10。重編已提交的 ELF 時使用 xPack `riscv-none-elf-gcc` 15.2.0-1。

```powershell
python -m pip install -e ".[dev,exp]"
python -m experiments.val_correctness.run      # 約 1 分鐘
python -m experiments.rq1_false_sharing.run
python -m experiments.rq1_false_sharing.plot
python -m experiments.rq5_l1_capacity.run      # 約 1.5 分鐘
python -m experiments.rq5_l1_capacity.plot
python -m experiments.rq2_protocols.run
python -m experiments.rq2_protocols.plot
```

- 輸出在 `results/`（不 commit）。每個資料夾的 `meta.json` 記錄產生結果的 git commit、工作區有沒有未 commit 的修改、Python 版本與掃描參數。
- 本次核對使用下列 `meta.json` 記錄的重跑輸出。`git_dirty` 四份均為 `true`，commit 欄記錄各次執行時的 `HEAD`。

| 驗證 | 次數 | `meta.json` 的 `git_commit` |
|---|---:|---|
| VAL | 810 | `697257f692ac6c97e649390c27d17f7509313c01` |
| RQ1 | 72 | `7891a253bffd00b6905efc312a23d938ffaf08d0` |
| RQ2 | 12 | `48cd09a18fcca3c4a7bdcab64c2b4892e7bd9c4a` |
| RQ5 | 36 | `71138ebff746d22fe731d6a5869cf2486f9e5625` |

- 上表的 VAL 記錄涵蓋 VAL-1～VAL-5 掃描。#49 重跑完整 VAL runner 時，`results/val/meta.json` 記錄的 `HEAD` 為 `0090c33b0b96509376e78fb8303ba0c6520f5cad`，`git_dirty` 為 `true`，Python 為 3.10.10，runner 結束碼為 0。
- #50 重跑 D080 的完整 VAL runner 時，`results/val/meta.json` 記錄的 `HEAD` 為 `767e85460bb2a202c5d20f6cc9248ce26f4739a9`，`git_dirty` 為 `true`，Python 為 3.10.10，runner 結束碼為 0。
- 報告中的圖由 `plot.py` 產生，複製到 `docs/report/figures/`。

| 驗證 | 程式 | 說明 |
|---|---|---|
| VAL | `experiments/val_correctness/`（`run.py`、`stress.py`、`mutants.py`、`coverage.py`） | 通過表、涵蓋率表、故障注入表 |
| RQ1 | `experiments/rq1_false_sharing/`、`programs/workloads/false_sharing/` | |
| RQ2 | `experiments/rq2_protocols/`、`programs/workloads/private_rw/`、`programs/workloads/producer_consumer/` | |
| RQ5 | `experiments/rq5_l1_capacity/`、`programs/workloads/capacity/` | |

## 參考文獻

- J. L. Hennessy and D. A. Patterson, *Computer Architecture: A Quantitative Approach*, Morgan Kaufmann. 第 5 章（多處理器、cache coherence、false sharing）、附錄 B（cache 基礎與 3C）。
- D. A. Patterson and J. L. Hennessy, *Computer Organization and Design RISC-V Edition*, Morgan Kaufmann. 第 5 章。
- M. D. Hill and A. J. Smith, "Evaluating Associativity in CPU Caches," *IEEE Transactions on Computers*, 1989.
- M. S. Papamarcos and J. H. Patel, "A Low-Overhead Coherence Solution for Multiprocessors with Private Cache Memories," *ISCA*, 1984.
- P. Sweazey and A. J. Smith, "A Class of Compatible Cache Consistency Protocols and their Support by the IEEE Futurebus," *ISCA*, 1986.
- D. J. Sorin, M. D. Hill, and D. A. Wood, *A Primer on Memory Consistency and Cache Coherence*, Morgan & Claypool（Synthesis Lectures on Computer Architecture）. SWMR 與 data-value invariant。
- 本專案的設計決策：`docs/DECISIONS.md`（文中以 Dxxx 標示）。

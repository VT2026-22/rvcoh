# 正確性驗證：VAL 通過表

PLAN §1.4 A（D072、D076）。回答「這個模擬器算出來的結果能不能信」的前兩層與第四層；第三層（VAL-7）與 VAL-6 屬 M7.8。

## 預期

正確的模擬器應該讓下表每一格都是 0 或 pass。任何一格不是，代表模擬器有 bug，要先修再做任何趨勢驗證。

## 設定

- `python -m experiments.val_correctness.run`（4 個行程約 1 分鐘）；輸出在 `results/val/`：`runs.csv`（每次執行一列）、`pass_table.csv`（通過表）、`meta.json`。
- **掃描（VAL-1、VAL-2、VAL-5）：** 10 支程式 × 3 個 protocol（MSI / MESI / MOESI）× `l1d.size`（256 B / 1 KiB / 4 KiB）× line size（16 / 32 / 64）× assoc（1 / 2 / 4），共 810 次執行；checker 全程開啟，其他為預設（`dmem.latency` 20），不開抖動。
  - 程式：`programs/scenarios/` 的 two_harts、hello_harts、matmul、matmul 的 `race.elf`；`programs/isa_tests/` 的 rv32i、rv32im；`programs/workloads/` 的四個 workload（用較小的參數）。
  - 每次執行檢查：全部核以結束碼 0 結束；checker 沒有拋出 `CoherenceViolation`（VAL-2）；`Stats.check_consistency()` 為空（VAL-5）；適用 golden model 的程式，最終 DMEM（以 `debug_read()` 讀，dirty L1 優先）與無 cache 的 golden model 完全相同（VAL-1）。
  - `race.elf` 故意有 lost update，最終值取決於交錯，不做 golden 比對（PLAN §7 第 5 點），只看 checker 與交叉檢查。
- **pytest（VAL-1～VAL-5 的單元與整合測試）：** 每個 VAL 項目對應的測試檔各跑一次，記錄結果（對應見 `run.py` 的 `PYTEST_FILES`）。測試暫存目錄建在 `results/val/` 下，執行完成後清除。
- 掃描或 pytest 有失敗時，runner 會保留結果並回傳結束碼 1。golden model 須在 cycle 上限內正常結束，才會比對最終記憶體；golden 本身未正常結束的次數另列為 `golden_failures`。

## 結果（2026-12-10）

| 項目 | 範圍 | 結果 |
|---|---|---|
| VAL-1 golden model 一致 | 9 支程式 × 81 種設定 = 729 次 | 729 次全部相同 |
| VAL-2 checker 零違規 | 10 支程式 × 81 種設定 = 810 次 | 0 次違規 |
| VAL-5 統計自洽 | 同上 810 次 | 0 次交叉檢查失敗 |
| — 正常結束 | 同上 810 次 | 810 次全部以 0 結束 |
| VAL-1 pytest | `test_system_golden.py`、`test_workloads.py` | 58 passed |
| VAL-2 pytest | `test_checker.py`、`test_mesi_system.py`、`test_moesi_system.py` | 69 passed |
| VAL-3 轉移表逐列符合規格 | `test_msi.py`、`test_mesi.py`、`test_moesi.py`（直接讀 `docs/protocols/*.md`） | 194 passed |
| VAL-4 miss 分類 | `test_miss_classifier.py` | 31 passed |
| VAL-5 pytest | `test_stats.py`、`test_stats_resume.py`、`test_system_monitoring.py` | 68 passed |
| VAL-6 checker 故障注入 | M7.8（以 #40 為基礎） | 待 M7.8 |
| VAL-7 隨機壓力與轉移表涵蓋率 | M7.8（以 #40 為基礎） | 待 M7.8；涵蓋率表也由 M7.8 輸出 |

各程式的明細在 `results/val/pass_table.csv`。

## 結論

在 10 支程式、3 個 protocol、27 種 L1 配置下，模擬器沒有違反任何 coherence invariant，統計數字全部自洽，可比對的程式最終記憶體都與 golden model 相同；protocol 實作與規格文件逐列一致，miss 分類與手算一致。

**這個結論的強度取決於 M7.8**（D076）：VAL-6 要證明 checker 真的抓得到錯，VAL-7 要證明這些程式（以及隨機壓力測試）跑到了轉移表的每一列。在 M7.8 完成前，上表只能說明「這些程式在這些設定下沒有出錯」。

## 限制

- 這些程式的存取模式比較溫和，競爭不激烈；高競爭的情況由 VAL-7 負責。
- golden model 只比較最終記憶體，不比較中間過程；中間過程由 checker 每次 load 與每個 cycle 檢查。
- 不開延遲抖動；開抖動的多 seed 測試在 `test_system_golden.py`、`test_race_jitter.py`。

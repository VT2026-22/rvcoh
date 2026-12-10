# 正確性驗證：VAL 通過表

PLAN §1.4 A（D072、D076）。回答「這個模擬器算出來的結果能不能信」的四層：判斷依據可信（VAL-1、VAL-6）、實作符合規格（VAL-3～VAL-5）、測得夠深（VAL-7）、報告用的執行沒有出錯（VAL-2）。

## 預期

正確的模擬器應該讓下表的「違規」「失敗」「不一致」全部是 0；故障注入的每個 mutant 只要 bug 被觸發，就應該被抓到；涵蓋率應該包含規格表中每一條可能發生的列。

## 設定

`python -m experiments.val_correctness.run` 使用 4 個行程，輸出在 `results/val/`：

| 檔案 | 內容 |
|---|---|
| `pass_table.csv` | 通過表（下面的結果） |
| `runs.csv` | VAL-1/2/5 掃描，每次執行一列 |
| `mutants.csv` | VAL-6，每次 mutant 執行一列（哪個檢查抓到、bug 有沒有被觸發） |
| `stress.csv` | VAL-7 壓力測試，每次執行一列 |
| `coverage.csv` | VAL-7 涵蓋率表：每個 protocol 的每一列，分別被壓力測試與 C 程式執行幾次 |
| `meta.json` | git commit、工作區是否乾淨、Python 版本、掃描參數 |

- **VAL-1、VAL-2、VAL-5 掃描：** 10 支程式 × MSI / MESI / MOESI × `l1d.size`（256 B / 1 KiB / 4 KiB）× line size（16 / 32 / 64）× assoc（1 / 2 / 4），共 810 次執行，checker 全程開啟、不開抖動。
  - 程式：`programs/scenarios/` 的 two_harts、hello_harts、matmul、matmul 的 `race.elf`；`programs/isa_tests/` 的 rv32i、rv32im；`programs/workloads/` 的四個 workload（用較小的參數）。
  - 每次執行檢查：結束碼 0；checker 沒有拋出 `CoherenceViolation`（VAL-2）；`Stats.check_consistency()` 為空（VAL-5）；適用 golden model 的程式，最終 DMEM 與無 cache 的 golden model 相同（VAL-1）。`race.elf` 故意有 lost update，不做 golden 比對。
- **VAL-7 壓力測試（`stress.py`，改寫自 #40，張毓倫）：** 4 核各自執行 150 個隨機的 load / store（byte、half、word 都有），集中在 6 個共用的 16-byte 區塊，開啟匯流排延遲抖動（0～4）。3 個 protocol × 5 組很小的 L1（32 B 1-way、64 B 2-way、128 B 4-way、128 B 2-way 32-byte line、256 B 2-way 64-byte line）× 40 個 seed = 600 次。三個 protocol 用同一批隨機程式。
  - **嚴格檢查（D079）：** 除了 checker，每個 cycle 另外檢查「每個 cache 的每條有效 line 都等於 checker 的影子記憶體」。checker 只比對被讀到的值，這項檢查補上「留在 cache 裡、沒人讀的舊資料」。它只在 `experiments/` 裡做，不改 `rvcoh/`。
- **VAL-7 涵蓋率（`coverage.py`）：** 在 cache、匯流排與 protocol 之間放一個記錄器，數每一列被用了幾次。checker 自己的詢問與 debug read 不算，它們不是 protocol 事件。**目標**是規格表中所有「可能發生的列」：標為「報錯」的列不算；snoop 表的 `I` 三列與 evict 表的 `I` 也不算，因為 cache 沒有這條 line 時根本不會詢問 protocol。目標列數：MSI 16、MESI 22、MOESI 28。
- **VAL-6 故障注入（`mutants.py`）：** 10 個 mutant，每個只把某個 protocol 的**一列**改成典型的 coherence bug（前三個來自 #40）。mutant 取代**所有地方**的 protocol，包括 checker 內部，就和真的寫錯 protocol 檔一樣。每個 mutant 跑 5 組 L1 × 10 個 seed = 50 次。
  - **bug 有沒有被觸發：** mutant 在被改的那一列第一次被用到之前，行為和正確的 protocol 完全相同。所以用正確 protocol 跑同一組設定與 seed（就是 VAL-7 的那次壓力測試），看那一列有沒有被用到，就知道這次執行有沒有觸發 bug。
- **pytest：** VAL-1～VAL-7 各自對應的測試檔跑一次（對應見 `run.py` 的 `PYTEST_FILES`）。暫存目錄建在 `results/val/` 下，執行結束後清除。
- Runner 會先寫出報表，再依結果回傳結束碼。程式掃描、壓力測試或 pytest 失敗、有可達列未覆蓋，或任一 mutant 沒有在觸發後被 checker 抓到至少一次時，回傳 1。個別漏抓另列在 `missed_after_trigger`。

## 結果

**VAL-1、VAL-2、VAL-5、VAL-7 壓力測試：**

| 項目 | 範圍 | 結果 |
|---|---|---|
| 正常結束 | 810 次 C 程式 + 600 次壓力測試 | 全部正常結束 |
| VAL-1 golden model 一致 | 9 支程式 × 81 種設定 = 729 次 | 全部相同 |
| VAL-2 checker 零違規 | 810 次 C 程式 + 600 次壓力測試 | 0 次違規 |
| VAL-5 統計自洽 | 同上 1410 次 | 0 次交叉檢查失敗 |
| 嚴格檢查：每條有效 line 都等於影子記憶體 | 600 次壓力測試，約 155 萬個 cycle | 0 次不相等 |
| MOESI「一個 `O` + 至少兩個 `S`」 | 200 次 MOESI 壓力測試 | 200 次都出現 |

**VAL-7 涵蓋率（可能發生的列中，至少被執行一次的列數）：**

| protocol | 目標列數 | 壓力測試 | 真實 C 程式 | C 程式沒跑到的列 |
|---|---|---|---|---|
| MSI | 16 | 16 | 16 | — |
| MESI | 22 | 22 | 20 | snoop `S` + `BusRd`、`S` + `BusRdX` |
| MOESI | 28 | 28 | 23 | snoop `S` + `BusRd`、`S` + `BusRdX`、`O` + `BusRd`、`O` + `BusRdX`；evict `O` |

C 程式最多 2 核，沒跑到的列都需要「第三個 cache 在旁邊持有 `S` 或 `O`」，或 `O` 被擠出 cache。這些列只由壓力測試涵蓋。

**VAL-6 故障注入：**

| mutant（被改的那一列） | 執行 | 觸發 bug | 抓到 | 由哪個檢查抓到 |
|---|---|---|---|---|
| MSI：snoop `S` + `BusUpgr` → 仍是 `S`（#40） | 50 | 50 | 50 | 狀態檢查：Single-Writer |
| MSI：snoop `M` + `BusRd` → 仍是 `M`（#40） | 50 | 50 | 50 | 狀態檢查：Single-Writer |
| MESI：evict `M` → 不寫回（#40） | 50 | 20 | 20 | 值的檢查 |
| MSI：snoop `M` + `BusRd` → `S` 但不寫回 | 50 | 50 | 50 | 值的檢查 |
| MSI：snoop `M` + `BusRdX` → `I` 但不供應 | 50 | 50 | 50 | 值的檢查 |
| MESI：snoop `E` + `BusRd` → 仍是 `E` | 50 | 35 | 35 | 狀態檢查：Single-Writer |
| MESI：fill `BusRd`（有共享）→ `E` | 50 | 50 | 50 | 狀態檢查：Single-Writer |
| MOESI：snoop `O` + `BusRd` → 不供應 | 50 | 50 | **49** | 值的檢查 |
| MOESI：snoop `O` + `BusUpgr` → 仍是 `O` | 50 | 50 | 50 | 狀態檢查：Single-Writer |
| MOESI：evict `O` → 不寫回 | 50 | 20 | 20 | 值的檢查 |
| **合計** | 500 | 425 | **424** | |

- **沒觸發的 75 次**都發生在 L1 較大、dirty line 沒被擠出，或沒發生 `E` 被讀的設定。bug 根本沒出現，不算 checker 漏看。
- **觸發了卻沒抓到的 1 次**（MOESI `O` 不供應，32 B 1-way，seed 1）：bug 觸發了 7 次，讀的一方拿到 DMEM 中的舊資料，cache 裡累計有 1234 個（cycle × line）持有舊的 byte。但程式讀的字剛好都不是舊的，那些 line 之後又被 invalidate，舊資料始終沒被任何 load 讀到，所以程式結果也正確。checker 只檢查「被讀到的值」，看不到「躺在 cache 裡、沒人讀的舊資料」。上面的嚴格檢查在同一次執行中抓得到（`test_val_stress_coverage.py` 有測試）。要不要把它升級成 checker 的正式檢查，需要修改 `rvcoh/checker.py` 與 cache_and_bus.md §3.10，列為待決定。
- 兩個「evict 不寫回」的 mutant 同時改變了 checker 判斷「dirty」的依據，checker 的「最多一個 owner」檢查因此失效，全部靠值的檢查抓到。這是「判斷依據與被檢查的程式同源」的實例（報告第 5 節）。

**pytest：**

| 項目 | 測試檔 | 結果 |
|---|---|---|
| VAL-1 | `test_system_golden.py`、`test_workloads.py` | 46 passed |
| VAL-2 | `test_checker.py`、`test_mesi_system.py`、`test_moesi_system.py` | 67 passed |
| VAL-3 | `test_msi.py`、`test_mesi.py`、`test_moesi.py`（直接讀 `docs/protocols/*.md`） | 194 passed |
| VAL-4 | `test_miss_classifier.py` | 31 passed |
| VAL-5 | `test_stats.py`、`test_stats_resume.py`、`test_system_monitoring.py` | 68 passed |
| VAL-6 | `test_system_monitoring.py`（竄改 load 的資料）、`test_val_fault_injection.py` | 31 passed |
| VAL-7 | `test_val_stress_coverage.py` | 9 passed |

## 結論

在 10 支 C 程式 × 27 種 L1 配置與 600 次 4 核隨機壓力測試中，模擬器沒有違反任何 coherence invariant；壓力測試中，每個 cycle 每條有效 cache line 都等於最新的資料；統計全部自洽，可比對的程式最終記憶體都與 golden model 相同。壓力測試執行到了三個 protocol 規格表中每一條可能發生的列。10 種植入的 protocol bug，只要被觸發，424 / 425 次被 checker 抓到；唯一的例外說明了 checker 的一個限制：它看不到從未被讀到的舊資料，這個限制在壓力測試中由嚴格檢查補上。

## 限制

- 10 個 mutant 是挑過的典型 bug，不是規格表每一列都做了 mutant；全面的 mutation score 列為選做（M8）。
- 壓力測試的程式是手寫的指令序列，不經過 C 編譯器；真實 C 程式只測到 2 核。
- 涵蓋率只數「每一列有沒有被執行」，不數「每一列在各種前後情境下都被執行」。
- **不包含 #40 的 litmus 測試（MP、CoRR、SB）**：本模擬器在設計上就是 sequential consistency（D002），litmus 的結果由設計保證；而 #40 的 SB 只出現一種交錯（D076）。若要加入，須讓各核錯開起跑，並確認所有允許的結果都出現過。

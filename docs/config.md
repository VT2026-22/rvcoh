# Config 參考

> **狀態：骨架**——「待決定」項目討論中。定案後把該項改寫成規格；有取捨的另記 DECISIONS。
> **讀者：** 寫 `config.py` 的人、寫情境 `config.yaml` 的人、寫 `experiments/*/run.py` 的人。
> **上層文件：** PLAN §2.4。
> 新增或修改 config 欄位，要在同一個 PR 更新本文件的欄位表。

---

## 1. 欄位表（目前已知；預設值皆為暫定）

| 欄位 | 型別 / 單位 | 預設 | 驗證 | 說明 |
|---|---|---|---|---|
| `system.num_cores` | 整數 | 2 | 1–8 | UI 最多顯示 4 核 |
| `system.protocol` | 字串 | `MESI` | `MSI` / `MESI` / `MOESI` | |
| `system.check_invariants` | 布林 | `true` | | 實驗時可關閉以加速 |
| `imem.size` | bytes | 16KiB | 2 的冪；放得下 `.text` | |
| `dmem.size` | bytes | 64KiB | 2 的冪；放得下資料段 + 所有 stack | main memory |
| `dmem.latency` | cycles | 20 | ≥ 1 | DMEM 讀取或寫回 |
| `dmem.stack_size` | bytes | 1KiB | `line_size` 的倍數 | 每核 |
| `l1d.size` | bytes | 1KiB | 2 的冪；≥ `line_size × assoc` | 每核 |
| `l1d.line_size` | bytes | 16 | 2 的冪；見 CFG-4 | |
| `l1d.assoc` | 整數 | 2 | 2 的冪 | 1 = direct-mapped |
| `l1d.c2c_latency` | cycles | 5 | ≥ 1 | cache-to-cache 傳輸 |

## 2. 待決定

### CFG-1 大小的寫法
- **建議：** 接受整數（bytes）或字串 `"256B"`、`"16KiB"`、`"1MiB"`。只接受二進位單位（`KiB` / `MiB`）；`"16KB"`、`"16k"` 一律報錯，避免 1000 / 1024 的混淆。
- **狀態：** 待決定

### CFG-2 預設值與情境 config 的合併
- **選項：** A. 預設值寫在 `config.py` 的 dataclass；情境 `config.yaml` 只寫要改的欄位，逐欄覆蓋。B. 每個情境 config 都要寫完整。
- **建議：** A。情境檔短、重點清楚（學生一眼看出「這個情境改了什麼」）。**不認得的欄位一律報錯**（抓打錯字）。實驗腳本在 Python 中載入後用 `dataclasses.replace()` 改參數，不另做命令列覆蓋語法。
- **狀態：** 待決定

### CFG-3 需要新增的欄位
- **建議新增：**
  - `system.max_cycles`（預設例如 1,000,000）：超過即視為 deadlock 停止（platform.md PF-2）。
  - `bus.upgrade_latency`（預設 1）：`BusUpgr` 的延遲（cache_and_bus.md CB-4）。
  - 把 `l1d.c2c_latency` 移到 `bus.c2c_latency`：它描述的是匯流排傳輸，不是 cache 本身。
- **狀態：** 待決定（依 CB-4 的結論）

### CFG-4 驗證規則補完
- **建議再加：**
  - `line_size` ≥ 4（至少一個 word；LR/SC 與對齊檢查需要）。
  - `line_size` > 64 時發出**警告**：D014 的 padding 是 64 bytes，超過後 S2 / RQ1 的 padding 失效。
  - `num_cores × stack_size` + ELF 資料段 ≤ `dmem.size`（載入 ELF 後才能檢查）。
  - `c2c_latency` > `dmem.latency` 時發出警告（不合理但不禁止，留給敏感度測試）。
- **狀態：** 待決定

### CFG-5 config 與實驗結果的綁定
- **建議：** 實驗的 metadata 記錄**合併後的完整 config**（不是只記情境檔），格式見 metrics.md MET-6。
- **狀態：** 待決定

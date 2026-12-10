# 驗證實驗

每個驗證一個資料夾（PLAN §1.4，D072）：`val_correctness/`、`rq1_false_sharing/`、`rq2_protocols/`、`rq5_l1_capacity/`。

| 檔案 | 作用 |
|---|---|
| `run.py` | 掃描參數、headless 執行，輸出到 `results/rqN/`（正確性驗證為 `results/val/`；gitignore） |
| `plot.py` | 只讀 `results/` 的 CSV 畫圖，不跑模擬 |
| `README.md` | **先寫預測與出處**，再寫設定、結果與結論 |

從專案根目錄執行，例如：

```powershell
python -m experiments.rq1_false_sharing.run
python -m experiments.rq1_false_sharing.plot
```

- 輸出格式依 metrics.md MET-6：`runs.csv`、`harts.csv`、`marks.csv`、`meta.json`。共用的程式在 `common.py`。
- `runs.csv` 先放 `run_id`、`workload`、各實驗自訂的標籤欄（例如 `layout`）與 `param.*`（workload 參數，D078），再接完整 config 與指標。另有 `exit_codes`（各核結束碼）與 `cross_check_errors`（metrics.md §3 交叉檢查未通過的項目，空白表示全部通過）。
- 每次執行都設定 `system.max_cycles`；超過上限的執行不拋錯，記為 `finished = False`（MET-9）。分析時只取 `finished = True` 且 `cross_check_errors` 空白的列。
- checker 在實驗中保持開啟：任何 coherence 違規都會讓 `run.py` 直接中止，代表模擬器有 bug，要先修。
- matplotlib 與 multiprocessing 只能出現在 `experiments/`（AGENTS.md）。

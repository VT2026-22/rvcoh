# capacity：各核重複掃描自己的工作集

RQ5（PLAN §1.4 B，情境 S6）用的 workload。每核每一趟讀 `a[i]` 與 `b[i]`（`i < param_elems`），趟末寫一次共用的 `progress` line 上自己那格。四類 miss 各有一個明確的來源：

| miss | 來源 |
|---|---|
| cold | 每條 line 第一次被碰到 |
| capacity | 工作集（`2 × param_elems × 4` bytes）放不進 L1 |
| conflict | `b` 剛好在 `a` 之後 8 KiB，`a[i]` 與 `b[i]` 在所有 ≤ 8 KiB 的 L1 中落在同一個 set：direct-mapped 互相踢掉，2-way 就放得下 |
| coherence | 兩核每一趟都寫同一條 `progress` line 上的不同格（false sharing） |

最多 2 核。結束碼：0 = 正常；1 = 核心數超過 2，或 `param_elems` 超過 2048；2 = 讀到的資料不是 0（陣列在 `.bss`，應全為 0）。

## 參數（D078）

| 變數 | 預設 | 意義 |
|---|---|---|
| `param_elems` | 64 | 每個陣列讀幾個 int（≤ 2048）；工作集 = `2 × param_elems × 4` bytes |
| `param_passes` | 8 | 掃描幾趟 |

## 執行

```powershell
python -m rvcoh run programs/workloads/capacity/main.elf --headless
python -m experiments.rq5_l1_capacity.run
```

## 重編 ELF

與 `programs/workloads/false_sharing/GUIDE.md` 相同，只把 `$d` 改成 `programs/workloads/capacity`。重編後用 `riscv-none-elf-nm` 確認兩個 `param_*` 在 `.data`（`D`），並跑 `python -m pytest -q tests/integration/test_workloads.py`。

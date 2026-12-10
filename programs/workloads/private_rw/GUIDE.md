# private_rw：各核讀後寫自己的私有陣列

RQ2（PLAN §1.4 B，情境 S4）用的 workload。每核對自己的陣列做 `param_passes` 趟「讀一個 word、再寫回同一個 word」，各核從不碰別人的資料，完全沒有共享。

- **MSI**：讀 miss 拿到 `S`，接著的寫入要送 `BusUpgr`。
- **MESI / MOESI**：讀 miss 時沒有其他 cache 有這條 line，拿到 `E`，寫入直接 hit 變 `M`，不上匯流排。

最多 4 核。結束碼：0 = 每個 word 都等於 `param_passes`；1 = 核心數超過 4 或 `param_elems` 超過 1024；2 = 資料錯誤。

## 參數（D078）

| 變數 | 預設 | 意義 |
|---|---|---|
| `param_elems` | 128 | 每核陣列的 int 數（≤ 1024）；工作集 = `param_elems × 4` bytes |
| `param_passes` | 4 | 讀後寫幾趟 |

## 執行與重編

```powershell
python -m rvcoh run programs/workloads/private_rw/main.elf --headless
python -m experiments.rq2_protocols.run
```

重編方式與 `programs/workloads/false_sharing/GUIDE.md` 相同，只把 `$d` 改成 `programs/workloads/private_rw`。

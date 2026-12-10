# producer_consumer：生產者寫、消費者讀

RQ2（PLAN §1.4 B，情境 S5）用的 workload。固定 2 核：hart 0 每輪寫 `param_words` 個 word 到 `buffer`，再把 `flag` 設成輪次；hart 1 等到 `flag` 後把 buffer 加總、檢查、再把 `ack` 設成輪次；hart 0 等到 `ack` 才寫下一輪。

同步只用一般的 load / store：本模擬器是 sequential consistency（in-order、沒有 store buffer、atomic bus，D002），所以「先寫資料、再寫旗標」在另一核看來順序不變（D072）。**真實硬體的弱記憶體模型需要 fence，不要照抄到真機上。**

消費者讀生產者剛寫的 line（`M`）時：

- **MSI / MESI**：生產者供應資料**並寫回 DMEM**，雙方變 `S`。
- **MOESI**：生產者供應資料、變成 `O`，**不寫回**。

結束碼：0 = 正常；1 = 不是 2 核，或 `param_words` 超過 256；2 = 消費者讀到的總和錯誤。

## 參數（D078）

| 變數 | 預設 | 意義 |
|---|---|---|
| `param_words` | 32 | 每輪寫幾個 word（≤ 256） |
| `param_rounds` | 8 | 幾輪 |

## 執行與重編

```powershell
python -m rvcoh run programs/workloads/producer_consumer/main.elf --config programs/scenarios/two_harts/config.yaml --headless
python -m experiments.rq2_protocols.run
```

重編方式與 `programs/workloads/false_sharing/GUIDE.md` 相同，只把 `$d` 改成 `programs/workloads/producer_consumer`。

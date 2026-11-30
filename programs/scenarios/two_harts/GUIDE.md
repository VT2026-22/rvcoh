# 最小雙 Hart 範例

兩個 hardware thread（Hart 0、Hart 1）從同一份 ELF 啟動，透過
`main(int hartid, int num_cores)` 的 `hartid` 選擇自己的資料。
這是 bare-metal 多核程式，不使用 OS / pthread，也不在 C 中建立 thread；
System 依 `config.yaml` 的 `num_cores: 2` 建立兩個 Hart。

## 程式與預期結果

每個 Hart 檢查自己的 result 初值為 0，讀取 input，加 5，寫入 result，印出自己的 Hart ID 後讀回驗證。
兩核共用 IMEM / DMEM / Bus，但各自擁有 registers、PC 與 stack。

| Hart | 輸入 | 寫入位置 | 預期結果 | exit code |
|---|---|---|---|---|
| 0 | `inputs[0] = 7` | `results[0]` | 12 | 0 |
| 1 | `inputs[1] = 11` | `results[1]` | 16 | 0 |

`inputs` 位於 `.data`；`results` 位於 `.bss`，由 ELF loader 在啟動前清零。
各 Hart 只寫自己的位置，不需要 lock / barrier；最終結果不依賴執行交錯，
適用 golden model 比對。`volatile` 保留實際 load / store，不代表原子操作或同步。
目前沒有 cache，本例也不驗證 coherence。

若核心數不是 2，所有 Hart 回傳 1；初值或讀回檢查失敗時，該 Hart 回傳 1。
`crt0.S` 將回傳值交給 ECALL exit（`a7 = 93`），System 等全部 Hart exit 才結束。

## 執行

從專案根目錄執行，必須明確傳入雙核 config：

```powershell
python -m rvcoh run programs/scenarios/two_harts/main.elf --config programs/scenarios/two_harts/config.yaml --steps 4096
python -m rvcoh disasm programs/scenarios/two_harts/main.elf
python -m pytest -q tests/integration/test_two_harts_elf.py
```

程式輸出如下；前綴由 CLI 加上，後面的 ID 由各 Hart 的 C 程式產生：

```text
[hart 0] My Hart ID: 0
[hart 1] My Hart ID: 1
```

使用 `print_str()` 與 `putchar()`；本例限定兩核，因此以單一字元輸出 ID，
不需要呼叫 `print_int()`（其測試另見 `programs/isa_tests/rv32im/`）。加入輸出後，runtime 的字串讀取與 stack 存取也會計時。
逐指令 stub 為 1 cycle、DMEM latency 為 20 時，兩核於 742 cycles 正常 exit，
PC 保留 `0x0000000c`。Bus 暫允許兩核的交易重疊，不將兩核時間相加；
未來一次一筆＋round-robin 接入後需更新時間預期。

整合測試驗證 latency 1 / 3 / 20、兩核 request 重疊、BSS 初值、結果 `[12, 16]`、
輸入不變、兩核 ID 輸出與 exit code、結束後 pending 清空，以及錯誤核心數 1 / 3 的拒絕路徑。
CLI 顯示程式輸出與 Hart / cycle / exit 狀態；陣列結果由整合測試讀取 DMEM 驗證。

## 重新編譯

在 WSL 的專案根目錄執行（本次 compiler：`riscv64-unknown-elf-gcc 10.2.0`）：

```bash
riscv64-unknown-elf-gcc \
  -march=rv32ima -mabi=ilp32 -O1 \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wall -Wextra \
  -I programs/runtime -S programs/scenarios/two_harts/main.c \
  -o programs/scenarios/two_harts/main.s

riscv64-unknown-elf-gcc \
  -march=rv32ima -mabi=ilp32 -O1 \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wl,--gc-sections \
  -T programs/runtime/link.ld \
  programs/runtime/crt0.S programs/runtime/mini_lib.c \
  programs/scenarios/two_harts/main.s \
  -o programs/scenarios/two_harts/main.elf

riscv64-unknown-elf-readelf -h -l programs/scenarios/two_harts/main.elf
riscv64-unknown-elf-objdump -d programs/scenarios/two_harts/main.elf
```

保留 `main.c` → `main.s` → `main.elf`，方便對照 C、組合語言與實際 binary。
雖然編譯 target 為 RV32IMA，本例產物只使用目前已支援的 RV32I 指令與 ECALL。
其他 compiler 版本可能改變指令排列與 cycle 數，重編後應重新執行測試確認。

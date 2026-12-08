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
本例的整合測試涵蓋 MSI cache 與無 cache 的功能式 golden model。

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
逐指令 stub 為 1 cycle、DMEM latency 為 20、MSI L1 + 窺探匯流排（預設）時，兩核於 295 cycles
正常 exit，PC 保留 `0x0000000c`；關掉 cache 的 golden model（`use_cache=False`）為 124 輪。

整合測試驗證 latency 1 / 3 / 20、兩核 request 重疊、BSS 初值、結果 `[12, 16]`、
輸入不變、兩核 ID 輸出與 exit code、結束後 pending 清空，以及錯誤核心數 1 / 3 的拒絕路徑。
CLI 顯示程式輸出與 Hart / cycle / exit 狀態；陣列結果由整合測試讀取 DMEM 驗證。

## 重新編譯

```bash
D=programs/scenarios/two_harts
FLAGS=(
  -march=rv32ima -mabi=ilp32 -O1 -g
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax
  -ffunction-sections -fdata-sections
  "-fdebug-prefix-map=$(pwd -W)=." "-fdebug-prefix-map=$(pwd)=."
)

riscv-none-elf-gcc "${FLAGS[@]}" -Wall -Wextra -I programs/runtime -S "$D/main.c" -o "$D/main.s"

riscv-none-elf-gcc "${FLAGS[@]}" -Wl,--gc-sections -T programs/runtime/link.ld \
  programs/runtime/crt0.S programs/runtime/mini_lib.c "$D/main.s" -o "$D/main.elf"

riscv-none-elf-objdump -d "$D/main.elf"
```

- 在專案根目錄用 **Git Bash** 執行，compiler 為 xPack `riscv-none-elf-gcc` 15.2.0-1。
- `-g` 讓 UI 顯示每核執行到 C 的哪一行，只多出 `.debug_*` sections，不改機器碼。`-fdebug-prefix-map` 把本機絕對路徑換成 `.`，commit 的 ELF 才不會帶個人電腦的路徑；`pwd -W` 是 Windows 寫法、`pwd` 是 Git Bash 寫法，兩個都要給。
- 檢查沒有洩漏路徑：`riscv-none-elf-strings "$D/main.elf" | grep -i users` 應該沒有輸出。
- 換 compiler 版本可能改變指令排列與 cycle 數，重編後要跑 `python -m pytest -q`，並更新本文件與測試裡的 cycle 數。
- 每次重編，ELF 的符號表裡會有一個隨機的暫存檔名（例如 `cc8zbjYl.o`），所以 `.elf` 每次都會有幾個 byte 不同；機器碼、資料與除錯資訊完全相同，不影響執行。

保留 `main.c` → `main.s` → `main.elf`，方便對照 C、組合語言與實際 binary。
雖然編譯 target 為 RV32IMA，本例產物只使用目前已支援的 RV32I 指令與 ECALL。
其他 compiler 版本可能改變指令排列與 cycle 數，重編後應重新執行測試確認。

# 雙 Hart 文字輸出

本例驗證 `print_str()`、`putchar()` 與 `sys_write()` 編譯成 ELF 後，
由 ECALL write（`a7 = 64`）輸出。預設雙核，各 Hart 分次寫入一行，
最後輸出沒有換行的 `done`，驗證 exit 時的尾段處理。
Hart 數字以單一字元呈現，本例供 1–2 核示範，不使用 `print_int()`。

```powershell
python -m rvcoh run programs/scenarios/hello_harts/main.elf --config programs/scenarios/hello_harts/config.yaml --steps 4096
python -m pytest -q tests/integration/test_hello_harts_elf.py
```

預期程式輸出：

```text
[hart 0] Hello from Hart 0
[hart 1] Hello from Hart 1
[hart 0] OK
[hart 1] OK
[hart 0] done
[hart 1] done
```

兩核均 exit code 0，目前 ELF 在預設 DMEM latency 20、MSI L1 時共 312 cycles（關掉 cache 的 golden model 為 159 輪）。
`sys_write()` 的回傳值應為寫出的 byte 數，本例亦自行檢查 3-byte write 的回傳值。
測試覆蓋 latency 1 / 3 / 20、逐 cycle 暫停／續跑、CLI 顯示與正常 exit。
此程式不修改共享資料，每核 stack 私有，適用 golden model 比對。

Console 保留原始 bytes，按 Hart 緩衝至換行；CLI 以 UTF-8 顯示，
無效編碼替換成替代字元。write 本身只計 ECALL 基本 cycles，debug read 不加延遲；
`strlen()` 的 load 與 `putchar()` 的 stack 存取仍使用正常 DMEM 時序。

## 重新編譯

```bash
D=programs/scenarios/hello_harts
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

未加入標準 `printf()` / libc；M 與 `print_int()` 的測試另見 `programs/isa_tests/rv32im/`。
不同 compiler 版本的指令與 cycle 數可能不同。

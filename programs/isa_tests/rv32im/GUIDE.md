# RV32IM 指令與整數輸出測試

`main.c` 使用 inline asm 強制產生全部 8 條 M 指令與 FENCE，不依賴 compiler
是否會把常數運算消去。除以零與 signed overflow 用 asm 測試，避免 C 未定義行為。
此案例不使用 atomic，每核只寫自己的 stack，適用 golden model 比對。

檢查 signed / unsigned 乘法高位、除法向零截斷、餘數、除以零與 INT_MIN / -1。
失敗回傳 1；成功透過 runtime `print_int()` 輸出四個數字後回傳 0：

```text
[hart 0] -2147483648
[hart 0] 2147483647
[hart 0] 0
[hart 0] -123
```

```powershell
python -m rvcoh run programs/isa_tests/rv32im/main.elf --config programs/isa_tests/rv32im/config.yaml --steps 20000
python -m pytest -q tests/unit/test_m_extension.py tests/unit/test_fence.py tests/integration/test_rv32im_elf.py
```

目前 xPack GCC 15.2.0-1 產物在預設 latency 20、逐指令 stub 1 cycle、MSI L1 時，599 cycles 正常 exit（關掉 cache 的 golden model 為 539 輪）。
整合測試另以 latency 1 / 3 / 20 執行，並檢查 ELF 確實包含所有 M 指令與 FENCE。
本例不執行 EBREAK；其執行環境行為依 ISA-6 定案。

## 重新編譯

```bash
D=programs/isa_tests/rv32im
FLAGS=(
  -march=rv32im -mabi=ilp32 -O1 -g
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

單元測試以明確預期值驗證每條 M 指令的邊界、x0、來源／目的 register 重疊與
1 / 3 / 7 cycles；FENCE 測試涵蓋 pred / succ、保留欄位與前一筆 store 完成後才前進。

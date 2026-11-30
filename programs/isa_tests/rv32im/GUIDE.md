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

目前 GCC 10.2.0 產物在預設 latency 20、逐指令 stub 1 cycle 時，1096 cycles 正常 exit。
整合測試另以 latency 1 / 3 / 20 執行，並檢查 ELF 確實包含所有 M 指令與 FENCE。
本例不執行 EBREAK；其執行環境行為依 ISA-6 定案。

## 重編（WSL 專案根目錄）

```bash
riscv64-unknown-elf-gcc \
  -march=rv32im -mabi=ilp32 -O1 \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wall -Wextra \
  -I programs/runtime -S programs/isa_tests/rv32im/main.c \
  -o programs/isa_tests/rv32im/main.s

riscv64-unknown-elf-gcc \
  -march=rv32im -mabi=ilp32 -O1 \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wl,--gc-sections \
  -T programs/runtime/link.ld \
  programs/runtime/crt0.S programs/runtime/mini_lib.c \
  programs/isa_tests/rv32im/main.s \
  -o programs/isa_tests/rv32im/main.elf
```

單元測試以明確預期值驗證每條 M 指令的邊界、x0、來源／目的 register 重疊與
1 / 3 / 7 cycles；FENCE 測試涵蓋 pred / succ、保留欄位與前一筆 store 完成後才前進。

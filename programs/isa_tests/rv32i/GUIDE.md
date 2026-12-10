# RV32I 指令測試

`main.c` 檢查 RV32I 的 37 條指令，多數以 inline asm 指定。跳躍由函式呼叫產生，ECALL 由 runtime 產生，FENCE 與 EBREAK 另有測試。每個檢查都用固定的預期值：

| 函式 | 檢查的指令 |
|---|---|
| `check_register_ops` | `add` `sub` `sll` `slt` `sltu` `xor` `srl` `sra` `or` `and`（含溢位、shift 只取低 5 bits、signed / unsigned 比較） |
| `check_immediate_ops` | `addi` `slti` `sltiu` `xori` `ori` `andi` `slli` `srli` `srai`（含負的 immediate） |
| `check_upper_immediates` | `lui`；兩條相鄰的 `auipc` 相差 4 |
| `check_loads_and_stores` | `sw` 後用 `lb` `lbu` `lh` `lhu` 讀出（sign / zero extension），再用 `sb` `sh` 只改部分 bytes，最後 `lw` 檢查 |
| `check_branches` | `beq` `bne` `blt` `bge` `bltu` `bgeu` 各測「跳」與「不跳」 |
| `check_jumps` | 經 function pointer 呼叫，產生 `jalr`；一般呼叫產生 `jal` |

**結束碼就是失敗的檢查編號**：全部通過回傳 0；第 N 個檢查失敗就回傳 N（從 `check_register_ops` 的第一行開始數）。不印任何輸出。此案例單核、不使用 atomic，適用 golden model 比對。

```powershell
python -m rvcoh run programs/isa_tests/rv32i/main.elf --config programs/isa_tests/rv32i/config.yaml --steps 20000
python -m pytest -q tests/integration/test_rv32i_elf.py
```

目前 xPack GCC 15.2.0-1 產物在預設 latency 20、每條指令 1 cycle、MSI L1 時，316 cycles 正常 exit（關掉 cache 的 golden model 為 255 輪）。整合測試另以 latency 1 / 3 / 20、有／無 cache 執行，並檢查 ELF 包含這 37 條指令及 ECALL。

## 重新編譯

```bash
D=programs/isa_tests/rv32i
mkdir -p build
ASM=build/rv32i-main.s
FLAGS=(
  -march=rv32im -mabi=ilp32 -O1 -g
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax
  -ffunction-sections -fdata-sections
  "-fdebug-prefix-map=$(pwd -W)=." "-fdebug-prefix-map=$(pwd)=."
)

riscv-none-elf-gcc "${FLAGS[@]}" -Wall -Wextra -I programs/runtime -S "$D/main.c" -o "$ASM"

riscv-none-elf-gcc "${FLAGS[@]}" -Wl,--gc-sections -T programs/runtime/link.ld \
  programs/runtime/crt0.S programs/runtime/mini_lib.c "$ASM" -o "$D/main.elf"

riscv-none-elf-objdump -d "$D/main.elf"
```

- 在專案根目錄用 **Git Bash** 執行，compiler 為 xPack `riscv-none-elf-gcc` 15.2.0-1。參數說明與 `rv32im/GUIDE.md` 相同。
- 檢查沒有洩漏路徑：`riscv-none-elf-strings "$D/main.elf" | grep -i users` 應該沒有輸出。
- 換 compiler 版本可能改變指令排列與 cycle 數，重編後要跑 `python -m pytest -q`，並更新本文件的 cycle 數。

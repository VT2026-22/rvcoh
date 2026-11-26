# 最小 Memory 測資

`main.c` 以 Hart 0 讀取 `input = 7`，加 5 後寫入 `result`，再讀回確認為 12。
其他 Hart 直接回傳 0。`volatile` 確保 GCC 保留實際 load / store。

本測資適用 golden model 比對；預設使用同目錄 `config.yaml` 的單核設定。

## 預期結果

| 項目 | 載入後 | 執行結束 |
|---|---|---|
| `input`（`.data`） | 7 | 7 |
| `result`（`.bss`） | 0 | 12 |
| Hart 0 exit code | — | 0 |

若 `result` 初值不是 0，或計算後不等於 12，回傳 1。
`crt0.S` 將 main 回傳值放在 `a0`，使用 `a7 = 93` 的 ECALL 結束。

ELF loader 必須清零 `.bss`；reset 時依平台規格設定 `a0 = hartid`、
`a1 = num_cores`、`sp = stack 頂端`，PC 設為 ELF entry point。

## 重新編譯與檢查

從專案根目錄，在 WSL 執行：

```bash
riscv64-unknown-elf-gcc \
  -march=rv32ima -mabi=ilp32 -O1 \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wall -Wextra \
  -I programs/runtime -S programs/scenarios/simple_memory/main.c \
  -o programs/scenarios/simple_memory/main.s

riscv64-unknown-elf-gcc \
  -march=rv32ima -mabi=ilp32 -O1 \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wl,--gc-sections \
  -T programs/runtime/link.ld \
  programs/runtime/crt0.S programs/runtime/mini_lib.c \
  programs/scenarios/simple_memory/main.s \
  -o programs/scenarios/simple_memory/main.elf

riscv64-unknown-elf-readelf -h -l -S programs/scenarios/simple_memory/main.elf
riscv64-unknown-elf-objdump -d programs/scenarios/simple_memory/main.elf
```

Windows xPack 環境：將指令 prefix 換成 `riscv-none-elf-`，
PowerShell 的續行符號改用反引號，或將每條指令寫成單行。

先用 `-S` 將 `main.c` 編譯成同目錄的 `main.s`，再將組合語言組譯、
連結成 `main.elf`，保留 `main.s` 方便閱讀。

編譯使用 RV32IMA / ILP32、`-O1` 及專案 linker script，連結 `crt0.S`、
`mini_lib.c`。額外使用 `-ffunction-sections -fdata-sections -Wl,--gc-sections`，
移除沒有引用的 runtime 函式，讓反組譯保持精簡。

## 本次產物

編譯器：WSL APT `riscv64-unknown-elf-gcc 10.2.0`。

| 項目 | 位址 | 大小 |
|---|---|---|
| Entry / `_start` | `0x00000000` | — |
| `.text` | `0x00000000` | 92 bytes |
| `input` / `.data` | `0x80000000` | 4 bytes |
| `result` / `.bss` | `0x80000004` | 4 bytes |

ELF 為 little-endian ELF32 RISC-V，包含兩個 PT_LOAD segment：
IMEM 為 RX；DMEM 為 RW，檔案內容 4 bytes、記憶體需求 8 bytes。
其他 compiler 版本可能改變指令排列與 symbol 位址，應以該次 ELF 為準。

目前已確認編譯、section、segment 與反組譯；`tests/integration/test_elf_program.py`
透過 ELF loader 直接載入本檔、清零 `.bss` 並執行 Hart，已驗證 `result = 12`、`a0 = 0`。
另保留手動指令序列測試，覆蓋錯誤初值與其他 Hart 路徑。

從專案根目錄執行：

```powershell
python -m rvcoh run programs/scenarios/simple_memory/main.elf --config programs/scenarios/simple_memory/config.yaml --steps 256
```

目前產物的 Hart 0 在第 18 條指令 ECALL 正常結束，`exit_code = 0`，PC 保留為 `0x0000000c`。
目前逐指令 stub 為 1 cycle，4 次 DMEM 存取各加 `dmem.latency`，因此預設延遲 20 時共 `18 + 4 × 20 = 98 cycles`。256 是 cycle 上限，所有 Hart 結束時提前停止；只給 97 cycles 會暫停於 ECALL 前。未指定 `--steps` 時只載入與 reset。
`--config` 必須明確傳入；省略時使用全域預設（目前為 1 核），不會自動尋找本目錄的 config。
已驗證正常結束碼；非零結束碼讓 CLI 回傳失敗。其他 compiler 產物的步數應以該次指令排列為準；ECALL write 尚未實作。

只查看 emulator 的反組譯列表，不執行程式：

```powershell
python -m rvcoh disasm programs/scenarios/simple_memory/main.elf
```

目前 ELF 會列出 23 條指令；這是 code 的靜態列表，不是實際執行的指令數。

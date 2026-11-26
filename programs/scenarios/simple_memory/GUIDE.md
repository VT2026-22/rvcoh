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

目前已確認編譯、section、segment 與反組譯。Hart 整合測試手動載入本次產物的
指令序列與資料，已驗證 Hart 0 的 `result = 12`、`a0 = 0`，以及錯誤初值和其他 Hart 路徑。
測試在 ECALL 前檢查結果；目前 ECALL 仍會報不支援，尚無正常 exit。
完整 ELF 載入與結束碼驗證，需等 ELF loader 與 ECALL 支援完成。

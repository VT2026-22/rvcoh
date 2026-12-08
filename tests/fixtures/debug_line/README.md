# debug_line 測試資料

`tests/unit/test_debug_line.py` 用這裡的檔案檢查 `rvcoh/debug_line.py`：

- `main.c`：只為了產生行號表的小程式（有迴圈、函式呼叫、被 inline 的函式），測試不會執行它。
- `main.elf`：用 `-g` 編譯，含 DWARF 5 的 `.debug_line`。
- `main_nodebug.elf`：同一個程式去掉除錯資訊（`riscv-none-elf-strip --strip-debug`），給「沒有 `-g`」的測試用。
- `expected.txt`：`riscv-none-elf-addr2line` 對每個指令位址給出的「檔案 行號」，是測試的標準答案。

## 重新產生

在專案根目錄用 Git Bash 執行（xPack `riscv-none-elf-gcc` 15.2.0-1）。`-fdebug-prefix-map` 把本機的絕對路徑換成 `.`，ELF 裡才不會留下個人電腦的路徑；`pwd -W` 是 Windows 路徑寫法，`pwd` 是 Git Bash 寫法，兩個都要給。

```bash
D=tests/fixtures/debug_line
riscv-none-elf-gcc -march=rv32ima -mabi=ilp32 -O1 -g \
  -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax \
  -ffunction-sections -fdata-sections -Wl,--gc-sections \
  -fdebug-prefix-map="$(pwd -W)"=. -fdebug-prefix-map="$(pwd)"=. \
  -T programs/runtime/link.ld -I programs/runtime \
  programs/runtime/crt0.S programs/runtime/mini_lib.c $D/main.c -o $D/main.elf

{ echo "# address  file  line   (from riscv-none-elf-addr2line; '-' = no source line)"
  for a in $(seq 0 4 76); do
    h=$(printf "0x%08x" $a)
    r=$(riscv-none-elf-addr2line -e $D/main.elf $h | sed 's/ (discriminator [0-9]*)//; s#^\./##')
    if [ "$r" = "??:0" ]; then echo "$h - -"; else echo "$h ${r%:*} ${r##*:}"; fi
  done; } > $D/expected.txt

riscv-none-elf-strip --strip-debug $D/main.elf -o $D/main_nodebug.elf
```

檢查沒有洩漏本機路徑：`riscv-none-elf-strings $D/main.elf | grep -i users` 應該沒有輸出。

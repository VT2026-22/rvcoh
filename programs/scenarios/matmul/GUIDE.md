# 雙 Hart 矩陣乘法

兩顆 Hart 跑同一份 ELF，各算 C 的一列。每格做一個長度 2 的內積：

```text
A = [1 2]   B = [5 6]   C = [19 22]
    [3 4]       [7 8]       [43 50]
```

A、B 是唯讀輸入；C 的兩列落在同一條 cache line，但兩核從不寫同一格。這是 **false sharing**，不是 data race，不需要 atomic 或鎖。三個矩陣各對齊到 16 bytes；每核 L1 只有一個 set、兩個 way，所以第三條 line 進來時需要替換。

## 執行

在專案根目錄執行：

```powershell
python -m ui programs/scenarios/matmul/main.elf --config programs/scenarios/matmul/config.yaml
python -m rvcoh run programs/scenarios/matmul/main.elf --config programs/scenarios/matmul/config.yaml --steps 1024
python -m pytest -q tests/integration/test_matmul_elf.py
```

以隨附 ELF 跑出 **107 cycles**（MSI）；兩顆 Hart 都以 0 結束。功能式 golden model 用 **55 輪**，不比較 cycle 數。整合測試用 `System.debug_read()` 驗證兩條路徑的 A、B、C；只讀實體 DMEM 可能還沒看到 dirty line 裡的最新結果。

| Cycle | UI 上看什麼 |
|---|---|
| 16 | Hart 0 冷 miss；L1 出現 A 的 shared line（位址 `0x80000010`）。 |
| 34 | 兩核都已有 A、B 兩條 shared line，兩個 way 都滿了。 |
| 46 | Hart 0 第一次寫 C，C 進入 M 並替換 A；這時 Hart 0 仍在等交易完成。 |
| 52 | Hart 1 寫 C 的不同一列；Hart 0 的 C 變 I，Hart 1 的 C 變 M。這是 snooping 與 false sharing 的關鍵畫面。 |
| 96 | 第二次交棒：Hart 1 寫不同字位址 `0x8000002c`，仍是同一條 C line（起點 `0x80000020`）。 |

可先調慢速度，再用 Space 單步；B 回上一個 cycle、R 重設。上述 cycle 依這份 ELF 與 YAML，換編譯器或延遲後會變。

## 重編 ELF

同既有情境，使用 xPack `riscv-none-elf-gcc` 15.2.0-1。從專案根目錄以 PowerShell 執行：

```powershell
$d = "programs/scenarios/matmul"
$flags = @(
  "-march=rv32ima", "-mabi=ilp32", "-O1", "-g", "-ffreestanding",
  "-nostdlib", "-msmall-data-limit=0", "-mno-relax",
  "-ffunction-sections", "-fdata-sections",
  "-fdebug-prefix-map=$($PWD.Path)=.",
  "-fdebug-prefix-map=$($PWD.Path.Replace('\', '/'))=."
)
riscv-none-elf-gcc @flags -Wall -Wextra -I programs/runtime -S "$d/main.c" -o "$d/main.s"
riscv-none-elf-gcc @flags "-Wl,--gc-sections" -T programs/runtime/link.ld `
  programs/runtime/crt0.S programs/runtime/mini_lib.c "$d/main.s" -o "$d/main.elf"
riscv-none-elf-gcc @flags -Wall -Wextra -I programs/runtime -S "$d/race.c" -o "$d/race.s"
riscv-none-elf-gcc @flags "-Wl,--gc-sections" -T programs/runtime/link.ld `
  programs/runtime/crt0.S "$d/race.s" -o "$d/race.elf"
```

`-g` 與 `-fdebug-prefix-map` 讓 pygame 能顯示目前執行的 C 行且不帶本機絕對路徑（D065）。重編後請用 `riscv-none-elf-objdump --dwarf=rawline` 與 `pytest` 重新驗證路徑與表中的 cycle。

## 上台顯示與競態對照
- 32 B、16 B/line、2-way 是**報告專用**設定，不改預設 1024 B。兩個輸入加一個輸出共三條 line，所以一個 2-way set 已能在 46 拍出現容量替換；用大矩陣不會讓此觀察更清楚。
- 啟動先按一次 `-`，標頭顯示 `x0.1`（每 10 畫面一步；30 FPS 時每秒 3 拍）。按 Enter 播放／暫停、Space 單步、B 往回、H 切十進位。`MISS` 只在該 Hart 等待缺失 line 時亮，不是每次匯流排交易都代表 miss。
- 正常矩陣不會觸發 lost-update 亮燈。按下列命令開啟獨立對照，避免把兩個現象混為一談。兩顆 Hart 先讀同一個 `shared_counter`，再分別加一寫回。Cycle 30 顯示原生 `Possible race`；最後 34 拍，應是 2 的 counter 只剩 1。此程式故意有 race，不拿它當矩陣的 golden model。

```powershell
python -m ui programs/scenarios/matmul/race.elf --config programs/scenarios/matmul/config.yaml
```

兩支 ELF 皆以專案統一的 xPack `riscv-none-elf-gcc` 15.2.0-1 編譯（含相對路徑 DWARF 資訊）。若改版重編，請先重驗 cycle。

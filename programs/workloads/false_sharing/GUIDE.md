# false_sharing：各核累加自己的計數器

RQ1（PLAN §1.4 B）用的 workload。每核把**自己的**計數器加 `param_iterations` 次，各核從不碰別人的計數器，所以沒有 data race。差別只在計數器放在哪裡：

| `param_padded` | 擺放 | 說明 |
|---|---|---|
| 0 | packed：全部計數器放在同一個 16-byte 區塊 | 不論 line size 是 16、32 或 64，計數器都在同一條 line：**false sharing** |
| 1（預設） | padded：每個計數器各自從一個 64-byte 區塊開頭（`RVCOH_PAD`） | 任何兩個計數器都不在同一條 line |

同一支 ELF 適用所有 line size 與兩種擺放（D014、D078），最多 4 核。結束碼：0 = 自己的計數器等於 `param_iterations`；1 = 核心數超過 4；2 = 計數錯誤。

## 參數（D078）

| 變數 | 預設 | 意義 |
|---|---|---|
| `param_iterations` | 100 | 每核累加的次數；每次是一個 load 加一個 store |
| `param_padded` | 1 | 0 = packed，1 = padded |

## 執行

```powershell
python -m rvcoh run programs/workloads/false_sharing/main.elf --headless
python -m experiments.rq1_false_sharing.run
```

## 重編 ELF

使用 xPack `riscv-none-elf-gcc` 15.2.0-1，從專案根目錄以 PowerShell 執行：

```powershell
$d = "programs/workloads/false_sharing"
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
```

重編後用 `riscv-none-elf-nm` 確認兩個 `param_*` 在 `.data`（`D`），並跑 `python -m pytest -q tests/integration/test_workloads.py`。

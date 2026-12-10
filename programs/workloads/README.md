# 驗證用 workload

給 `experiments/` 用的 C 程式（PLAN §1.4，D072）。每個 workload 一個資料夾：`main.c`、`main.s`、`main.elf` 與 `GUIDE.md`（用途、參數、重編指令）。教學情境（`programs/scenarios/`）的 GUIDE 與 UI 走查屬 M6，之後可以直接沿用這裡的程式。

## 參數（D078）

同一支 ELF 要跑不同大小時，不重編，改用**具名的全域變數**當參數：

```c
volatile int param_iterations = 100;  /* 初值不可為 0，才會放在 .data */
```

`experiments/common.py` 的 `set_param()` 在建立 System **之前**修改 ELF 映像中這個變數的初值，所以 checker 的影子記憶體也是新值。目標必須位於可寫區段，且四個 bytes 均須存在於 ELF 檔中。規則：

- 名稱以 `param_` 開頭，型別 `volatile int`，**初值不可為 0**（初值 0 會被放進 `.bss`，ELF 檔裡沒有它的 bytes，`set_param()` 會報錯）。
- 預設值要能直接執行（`python -m rvcoh run ... --headless`）。
- workload 自己檢查結果，錯誤時以非 0 結束碼結束（platform.md PF-2），實驗腳本用結束碼判斷。

## 重編

編譯參數與 `programs/scenarios/matmul/GUIDE.md` 相同（xPack `riscv-none-elf-gcc` 15.2.0-1，`-march=rv32ima -mabi=ilp32 -O1 -g`）。各 workload 的 GUIDE 列出完整指令。

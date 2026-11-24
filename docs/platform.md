# 執行環境：C 程式看到的世界

> **狀態：骨架**——「待決定」項目討論中。定案後把該項改寫成規格；有取捨的另記 DECISIONS。全部定案後，PLAN §2.3、§2.5 縮成摘要並連到本文件。
> **讀者：** 寫教學情境、workload、`programs/runtime/`、`elf_loader.py` 的人。
> **上層文件：** PLAN §2.3、§2.5；D007、D008、D009、D011、D014。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 已定案（摘要）
- **記憶體配置：** IMEM `0x0000_0000`（`.text`，只能 fetch）、DMEM `0x8000_0000`（`.rodata` `.data` `.bss`、各核 stack，load/store 一律經 L1）。越界或打錯區域 → 模擬器停止並報錯（hart、PC、位址）。
- **編譯參數：** `-march=rv32ima -mabi=ilp32 -O1 -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax -T programs/runtime/link.ld`。
- **開機：** reset 時每核 `pc = _start`、`a0 = hartid`、`a1 = num_cores`、`sp = 該核 stack 頂端`。
- **程式進入點：** 所有核心跑同一個 ELF，`int main(int hartid, int num_cores)`；共享變數一律 `volatile`。
- **runtime：** `crt0.S`（`call main` → ecall 結束）、`link.ld`、`rvcoh.h`、`mini_lib.c`（memset / memcpy）。
- **Padding：** 要避免 false sharing 的資料一律對齊並補到 64 bytes（D014）。

## 2. 待決定

### PF-1 ecall 編號
- **選項：** A. Linux 慣例（`a7=93` exit、`a7=64` write）。B. 自訂小編號。
- **建議：** B。我們本來就需要 Linux 沒有的呼叫（量 lock 延遲的標記），而且 `write` 要傳 buffer 和長度，比單一字元的 `putchar` 難講解。建議表：

| `a7` | 名稱 | 參數 | 作用 |
|---|---|---|---|
| 0 | `exit` | `a0` = 結束碼 | 本 hart 停止（見 PF-2） |
| 1 | `putchar` | `a0` = 字元 | 輸出一個字元（見 PF-6） |
| 2 | `mark_begin` | `a0` = 標記編號 | 記錄目前 cycle，給統計用（如 lock 開始搶） |
| 3 | `mark_end` | `a0` = 標記編號 | 與同編號的 `mark_begin` 配對，算出經過 cycle 數 |
- **狀態：** 待決定（STATUS 列為 M1 前決定）

### PF-2 程式結束條件
- **選項：** A. 每核各自 `exit`，全部 exit 才結束模擬。B. 任一核 exit 就全部停止。
- **建議：** A。已 exit 的 hart 不再執行，但它的 cache 仍回應 snoop。「總 cycle 數」= 最後一核 exit 的 cycle。`main` 的回傳值由 `crt0` 當作結束碼；任一核結束碼非 0 → headless 回報失敗（測試用）。超過 `system.max_cycles`（config.md CFG-3）→ 視為 deadlock，停止並報錯。
- **狀態：** 待決定

### PF-3 三種 lock 的 C 寫法（S3、RQ3）
- **問題：** 不同 `__atomic` builtin 會編成不同指令，RQ3 要比較的正是指令序列的差異，必須固定下來。
- **建議：**

| 函式 | 寫法 | 預期指令 |
|---|---|---|
| `spin_lock_tas` | `while (__atomic_exchange_n(l, 1, __ATOMIC_ACQUIRE)) ;` | `amoswap.w.aq` 迴圈 |
| `spin_lock_ttas` | 先 `while (*l) ;` 在本地讀到 0，再 `__atomic_exchange_n` | `lw` 迴圈 + `amoswap.w.aq` |
| `spin_lock_lrsc` | inline asm 直接寫 `lr.w` / `sc.w` 迴圈 | `lr.w.aq` / `sc.w` |
| `spin_unlock` | `__atomic_store_n(l, 0, __ATOMIC_RELEASE)` | `fence` + `sw` |

  LR/SC 版用 inline asm 而不是 `__atomic_compare_exchange`，因為後者產生的序列依 GCC 版本而變，教學與實驗都需要固定。M5.2 完成時用 objdump 確認每個函式的指令序列，貼進本文件。
- **狀態：** 待決定

### PF-4 Barrier 演算法
- **建議：** sense-reversing centralized barrier：一個計數器（`amoadd.w`）+ 一個全域 sense 旗標，各核在本地 sense 上自旋。計數器與旗標各自放在獨立的 64-byte 區塊，避免 barrier 本身造成 false sharing。
- **狀態：** 待決定

### PF-5 Stack 擺放順序與統計
- **建議：** hart 0 的 stack 在 DMEM 最頂端，hart *i* 的 stack 頂端 = DMEM 結尾 − *i* × `stack_size`。stack 存取照常經過 L1、照常計入統計（真實情況就是如此）；stack 是私有且對齊 line 的，不會產生 coherence 流量，但會造成 cold / capacity miss，影響 RQ5——在 RQ5 README 註明。是否要另外統計 stack 區的存取見 metrics.md MET-7。
- **狀態：** 待決定

### PF-6 putchar 的輸出位置
- **建議：** headless 模式印到 stdout，每行加 `[hart N]` 前綴；UI 在畫面底部留一條輸出列。需在 M2 前決定，影響 UI 版面。
- **狀態：** 待決定

### PF-7 資料擺放的控制方式
- **問題：** 兩個全域變數會不會落在同一條 line，取決於 linker 的擺放順序，情境的現象可能因此不穩定。
- **建議：** `rvcoh.h` 提供 `RVCOH_PAD`（= 64）與 `RVCOH_ALIGNED`（`__attribute__((aligned(64)))`）。情境中**刻意要放在同一條 line** 的變數包進同一個 `struct`；**刻意要分開**的用 `RVCOH_ALIGNED`。不依賴全域變數的宣告順序。
- **狀態：** 待決定

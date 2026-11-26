# 執行環境：C 程式看到的世界

> **狀態：部分定案**——PF-1、PF-2、PF-5、PF-7 已定案（D017、D018）；§7 仍有「待決定」項目。定案後把該項改寫成規格；有取捨的另記 DECISIONS。全部定案後，PLAN §2.3、§2.5 縮成摘要並連到本文件。
> **讀者：** 寫教學情境、workload、`programs/runtime/`、`elf_loader.py`、`hart.py`（ecall）的人。
> **上層文件：** PLAN §2.3、§2.5；D007、D008、D009、D011、D014、D017、D018。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 總覽
- **記憶體配置：** IMEM `0x0000_0000`（`.text`，只能 fetch）、DMEM `0x8000_0000`（`.rodata` `.data` `.bss`、各核 stack，load/store 一律經 L1）。越界或打錯區域 → 模擬器停止並報錯（hart、PC、位址）。
- **編譯參數：** `-march=rv32ima -mabi=ilp32 -O1 -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax -T programs/runtime/link.ld`。
- **開機：** reset 時每核 `pc = _start`、`a0 = hartid`、`a1 = num_cores`、`sp = 該核 stack 頂端`（§4）。
- **程式進入點：** 所有核心跑同一個 ELF，`int main(int hartid, int num_cores)`；共享變數一律 `volatile`。
- **Padding：** 要避免 false sharing 的資料一律對齊並補到 64 bytes（D014、§5）。

## 2. 系統呼叫（ecall）——PF-1 定案（D017）
採 **Linux RISC-V 慣例**：`a7` = 呼叫編號，`a0`～`a2` = 參數，執行 `ecall`，結果放回 `a0`。

| `a7` | 名稱 | 參數 | 回傳 `a0` | 作用 |
|---|---|---|---|---|
| 64 | `write` | `a0` = fd、`a1` = buffer 位址、`a2` = 長度 | 寫出的 byte 數 | 輸出 `a2` 個 byte（輸出位置見 PF-6；buffer 怎麼讀見 PF-8） |
| 93 | `exit` | `a0` = 結束碼 | —（不返回） | 本 hart 停止（§3） |

- `write` 的 fd 只接受 `1`（stdout）；其他 fd → 模擬器停止並報錯。
- 未列出的 `a7` → 模擬器停止並報錯（hart、PC、`a7`）。
- 量 lock 延遲用的標記呼叫（`mark_begin` / `mark_end`）的編號見 §7 PF-1b。
- C 程式不直接寫 `ecall`，改用 `rvcoh.h` 的 `sys_write()`、`putchar()`、`hart_exit()`。

## 3. 程式結束——PF-2 定案（D018）
- 每核各自 `exit`；**全部 hart 都 exit 後模擬才結束**。
- 已 exit 的 hart 不再 fetch/執行，但它的 L1 仍照常回應 snoop。
- `main` 的回傳值由 `crt0` 當作結束碼呼叫 `exit`；程式中途也可呼叫 `hart_exit(code)`。
- 任一核結束碼非 0 → headless 模式回報失敗（測試與實驗腳本用來判斷 workload 自我檢查是否通過）。
- 「總 cycle 數」= 最後一核 exit 時的 cycle（metrics.md `cycles`）。
- 超過 `system.max_cycles`（config.md CFG-3）仍有 hart 未 exit → 視為 deadlock，停止並報錯。

## 4. Stack——PF-5 定案（D018）
- hart 0 的 stack 在 DMEM 最頂端；hart *i* 的 stack 頂端 = `0x8000_0000 + dmem.size − i × dmem.stack_size`，向下長 `stack_size` bytes。
- `sp` 由模擬器在 reset 時設定；`crt0` 與 `link.ld` 都不處理 stack，因此 stack 大小只出現在 config 裡。
- stack 存取照常經過 L1、照常計入統計（與真實硬體相同）。stack 是私有且對齊 line 的（`stack_size` 為 line size 倍數），不會產生 coherence 流量，但會造成 cold / capacity miss，影響 RQ5——在 RQ5 README 註明。是否另外統計 stack 區的存取見 metrics.md MET-7。
- 模擬器不偵測 stack overflow；載入時檢查 `num_cores × stack_size` + 資料段 ≤ `dmem.size`（config.md）。

## 5. 資料擺放——PF-7 定案（D018）
`rvcoh.h` 提供：

| 名稱 | 定義 | 用途 |
|---|---|---|
| `RVCOH_PAD` | `64` | 支援的最大 line size；padding 一律補到這個大小 |
| `RVCOH_ALIGNED` | `__attribute__((aligned(RVCOH_PAD)))` | 讓變數從新的一條 line 開始 |

- **刻意要放在同一條 line** 的變數 → 包進同一個 `struct`。
- **刻意要分開** 的變數 → 各自加 `RVCOH_ALIGNED`。
- 不依賴全域變數的宣告順序（linker 不保證順序）。

```c
struct { volatile int a; volatile int b; } same_line RVCOH_ALIGNED;  // false sharing
volatile int x RVCOH_ALIGNED;                                        // x、y 各佔一條 line
volatile int y RVCOH_ALIGNED;
```

## 6. Runtime 檔案（`programs/runtime/`）
| 檔案 | 內容 |
|---|---|
| `link.ld` | `.text` → IMEM（`crt0` 的 `.text.start` 放最前面，`_start` 在 `0x0`）；`.rodata` `.data` `.bss` → DMEM。`MEMORY` 的 `LENGTH` 只是上限，實際大小由 config 決定、ELF loader 檢查。提供 `_end` = 資料段結束位址。 |
| `crt0.S` | `_start: call main` → `li a7, 93` → `ecall`。不設 `gp`（`-msmall-data-limit=0 -mno-relax` 下用不到）、不清 `.bss`。 |
| `rvcoh.h` | §2 的系統呼叫包裝、§5 的擺放巨集、`mini_lib.c` 的宣告。lock / barrier 在 M5.2 加入（PF-3、PF-4）。 |
| `mini_lib.c` | `memset` `memcpy` `memmove` `memcmp`（GCC 可能自行呼叫，freestanding 也必須提供）、`strlen`、`print_str`、`print_int`。一律逐 byte 迴圈，反組譯好讀。 |

- **`.bss` 由 ELF loader 清零**：program header 中 `p_memsz > p_filesz` 的部分填 0。`crt0` 不清 `.bss`，因為所有 hart 同時執行 `crt0`，各核一起清會互相覆蓋已開始使用的變數。
- 編譯時要一起連結 `crt0.S`、`mini_lib.c` 與程式本身（`tools/build_programs.py`，M0.3）。

## 7. 待決定

### PF-1b 標記呼叫的 ecall 編號
- **問題：** PF-1 採 Linux 慣例，但 Linux 沒有「記錄目前 cycle」的呼叫；RQ3 的 lock 取得延遲需要 `mark_begin(id)` / `mark_end(id)`。
- **建議：** 用 Linux 不會用到的大編號，例如 `a7 = 0x1000` `mark_begin`、`0x1001` `mark_end`（`a0` = 標記編號），在表中註明是 rvcoh 自訂。
- **狀態：** 待決定（M5.2 前）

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

### PF-6 輸出位置
- **建議：** headless 模式印到 stdout，每行加 `[hart N]` 前綴（各 hart 各自緩衝到換行才印，避免多核輸出交錯成一團）；UI 在畫面底部留一條輸出列。需在 M2 前決定，影響 UI 版面。
- **狀態：** 待決定

### PF-8 `write` 的 buffer 怎麼讀
- **問題：** `write` 的 buffer 在 DMEM，最新的值很可能還在某個 L1 的 dirty line 裡（例如 `putchar` 的字元就放在 stack 上）。模擬器若直接讀 DMEM，會印出舊值。
- **選項：** A. **debug read**：先查本核 L1，再查其他核 L1 中 dirty 的副本，最後才讀 DMEM；不上匯流排、不改 cache 狀態、不計統計、不花 cycle。B. hart 把 buffer 逐 byte 當成一般 load 執行（真實，但會改變 cache 狀態與統計，印一行字就擾動實驗）。
- **建議：** A。輸出是觀察用的，不該影響被觀察的系統；M1（尚無 cache）時直接讀 DMEM 即可，M3 接上 L1 時改成 debug read。
- **狀態：** 待決定（M3 前；M1 不受影響）

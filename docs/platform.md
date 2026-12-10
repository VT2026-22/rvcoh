# 執行環境：C 程式看到的世界

> **狀態：全部定案**——PF-1、PF-2、PF-5、PF-7（D017、D018）、PF-6（D033）、PF-8（D056）、PF-2 執行上限（D061）；PF-1b、PF-3、PF-4 依原建議定案（D073），實作為選做（M5.2，D072）。PLAN §2.3、§2.5 已縮成摘要並連到本文件。
> **讀者：** 寫教學情境、workload、`programs/runtime/`、`elf_loader.py`、`hart.py`（ecall）的人。
> **上層文件：** PLAN §2.3、§2.5；D007、D008、D009、D011、D014、D017、D018。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 總覽
- **記憶體配置：** IMEM `0x0000_0000`（`.text`，只能 fetch）、DMEM `0x8000_0000`（`.rodata` `.data` `.bss`、各核 stack，load/store 一律經 L1）。越界或打錯區域 → 模擬器停止並報錯（hart、PC、位址）。
- **編譯參數：** `-march=rv32ima -mabi=ilp32 -O1 -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax -T programs/runtime/link.ld`。
- **除錯資訊（D065）：** 另加 `-g -fdebug-prefix-map=<專案根目錄>=.`，讓 UI 顯示每核執行到 C 的哪一行。`-g` 只多出 `.debug_*` sections，機器碼不變（已用 two_harts 比對 `.text`）；prefix map 把本機絕對路徑換成 `.`，commit 的 ELF 才不會帶個人電腦路徑。行號表必須是 DWARF 5（GCC ≥ 11 的預設）。既有情境 ELF 在 M0.3 改用 xPack 重編時一併加上；沒有 `-g` 的 ELF 照常執行，只是 UI 不顯示原始碼。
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
- 量 lock 延遲用的標記呼叫 `mark_begin` / `mark_end` 是 rvcoh 自訂編號，見 §7 PF-1b（D073；實作為選做，D072）。
- C 程式不直接寫 `ecall`，改用 `rvcoh.h` 的 `sys_write()`、`putchar()`、`hart_exit()`。
- **目前實作：** ECALL 支援 `exit`（93）與 `write`（64），不加入 CSR / trap handler。Write 僅接受 fd 1，依 a1 / a2 讀取完整 buffer（允許未對齊與內含 NUL），write-back 才發布 bytes、將長度寫回 a0，PC 前進 4；不會 exit。長度 0 不讀取指標並回傳 0。錯誤 fd 或未知 syscall 報 `ValueError`，越界報 `IndexError`，均含 Hart / PC；錯誤不輸出、不寫回。
- **Write 時序（D033）：** execute 以 debug read 取得 buffer 的 bytes 快照（有 cache 時依 PF-8：本核 L1 → 其他核的 dirty 副本 → DMEM），不送 Bus request、不加 memory stall；僅等待 ECALL 基本 cycles，完成才發布。Reset 取消尚未提交的輸出。

## 3. 程式結束——PF-2 定案（D018）
- 每核各自 `exit`；**全部 hart 都 exit 後模擬才結束**。
- 已 exit 的 hart 不再 fetch/執行，但它的 L1 仍照常回應 snoop。
- 目前功能模型在 execute 擷取 a0 的完整 32-bit 值，於 write-back 更新 `exited` / `exit_code`；PC 留在 ECALL 方便觀察，不執行其後指令。reset 清除 exit 狀態（D026）。
- `main` 的回傳值由 `crt0` 當作結束碼呼叫 `exit`；程式中途也可呼叫 `hart_exit(code)`。
- 任一核結束碼非 0 → headless 模式回報失敗（測試與實驗腳本用來判斷 workload 自我檢查是否通過）。
- 「總 cycle 數」= 最後一核 exit 時的 cycle（metrics.md `cycles`）。
- **取代的舊規則：** ~~超過 cycle 上限仍有 hart 未 exit → 視為 deadlock，停止並報錯；上限放 config 或函式參數待定。~~
- **執行上限（D061，已實作）：** `system.max_cycles` 預設 `null`（Python `None`）不設上限，指定正整數才啟用。全域 cycle 達上限時，若全部 Hart 已 exit 則正常結束，否則拋 `TimeoutError`，包含 cycle、上限及未結束的 Hart ID / PC；不執行下一 cycle，不回滾已完成的操作與統計，也不清除在途交易。此為 timeout，不等同 deadlock 偵測。
- `run(steps)` 分段步進與 `step()` 共用這個全域上限；前者步數先用完且尚未達上限時仍只暫停。達上限後再次要求步進仍報錯；`run(0)` 不執行、只返回 0。

## 4. Stack——PF-5 定案（D018）
- hart 0 的 stack 在 DMEM 最頂端；hart *i* 的 stack 頂端 = `0x8000_0000 + dmem.size − i × dmem.stack_size`，向下長 `stack_size` bytes。
- `sp` 由模擬器在 reset 時設定；`crt0` 與 `link.ld` 都不處理 stack，因此 stack 大小只出現在 config 裡。
- stack 存取照常經過 L1、照常計入統計（與真實硬體相同）。stack 是私有且對齊 line 的（`stack_size` 為 line size 倍數），不會產生 coherence 流量，但會造成 cold / capacity miss，影響 RQ5——在 RQ5 README 註明。stack 存取不另外統計（metrics.md MET-7，D050）。
- 模擬器不偵測執行中的 stack overflow；載入前確認所有 stack 放得進 DMEM，且各資料 segment 的結尾（含 BSS 與位址空洞）不超過最低 stack 位址，相等允許。空間不足或重疊報 `ValueError`，不寫入任何 segment（config.md CFG-4、D025）。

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
| `rvcoh.h` | §2 的系統呼叫包裝、§5 的擺放巨集、`mini_lib.c` 的宣告。lock / barrier 依 PF-3、PF-4 在 M5.2 加入（選做，D072）。 |
| `mini_lib.c` | `memset` `memcpy` `memmove` `memcmp`（GCC 可能自行呼叫，freestanding 也必須提供）、`strlen`、`print_str`、`print_int`。一律逐 byte 迴圈，反組譯好讀。 |

- **`.bss` 由 ELF loader 清零**：program header 中 `p_memsz > p_filesz` 的部分填 0。`crt0` 不清 `.bss`，因為所有 hart 同時執行 `crt0`，各核一起清會互相覆蓋已開始使用的變數。
- 編譯時要一起連結 `crt0.S`、`mini_lib.c` 與程式本身；指令見各測資的 `GUIDE.md`（M0.3）。
- **UI 入口的編譯（M2.7，D071）：** `ui/toolchain.py` 用 §1 的參數加 `-g`、`-Wall -Wextra`、兩種寫法的 `-fdebug-prefix-map`，在專案根目錄以**一次** gcc 呼叫連結 `crt0.S`、`mini_lib.c` 與使用者的 C 檔（不產生 `.s`），輸出到 `build/<名稱>.elf`（git 忽略；`main.c` 以所在資料夾命名）。commit 的情境 ELF 仍照各 `GUIDE.md` 的兩步驟編譯。專案外的 C 檔在行號表中保留絕對路徑，只在編譯的那台電腦看得到原始碼。

### 6.1 ELF loader 與目前 CLI

`rvcoh/elf_loader.py` 以 Python `struct` 解析靜態 ELF32 little-endian RISC-V executable（`ET_EXEC`、ILP32、`e_flags = 0`）。
格式依據：[ELF header](https://gabi.xinuos.com/elf/02-eheader.html)、[program header / PT_LOAD](https://gabi.xinuos.com/elf/07-pheader.html)、[symbol table](https://gabi.xinuos.com/elf/05-symtab.html) 與 [RISC-V psABI](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/)。

- `ELFLoader.from_file(path).parse()` 回傳 `ELFImage`：`entry_point`、`segments`、`symbols`、`line_table`。也可用 `ELFLoader(data)` 直接解析 bytes。
- `line_table`：ELF 有 `.debug_line` 時由 `rvcoh/debug_line.py` 建立（D065），`line_table.lookup(pc)` 回傳 `SourceLine(path, line)` 或 `None`；同一位址有多列時取最後一列，與 `addr2line` 相同。沒有 `.debug_line` 時為 `None`。支援 RV32 的 32-bit DWARF 5 行號表（32 位元位址、無 segment selector、每指令一個 operation）。截斷或格式錯誤以 `ValueError` 報錯。路徑相對於編譯時的專案根目錄（`-fdebug-prefix-map`）。
- `ELFSegment` 保存 `address`（`p_vaddr`）、`memory_size`（`p_memsz`）、`flags`、`data`（`p_filesz` 個原始 binary bytes）。不另外輸出 `.bin`，也不把 ELF header 當成指令載入。
- `image.load_into(imem, dmem, stack_bytes=...)` 先確認所有 segment 的容量、目的區域與 stack 空間，再寫入。`stack_bytes` 是所有 Hart 預留的總容量，必須明確傳入；無 stack 的純載入測試可傳 0。帶 `PF_X` 的 code 載入 IMEM；其餘資料（含唯讀 `.rodata`）載入 DMEM。使用 ELF 給定的絕對 `p_vaddr`，不加 memory base；`p_paddr` 不參與載入。
- 每個 segment 尾端 `p_memsz - p_filesz` bytes 清零，包括純 `.bss` segment；不清除 segment 以外的 memory。
- 支援可省略的靜態 symbol table，提供已定義名稱到位址的對照（例如 `_start`、`main`、`result`）。沒有 section / symbol table 的 stripped ELF 仍可載入；載入不依賴 section 名稱。
- 截斷檔案、錯誤格式、重疊 segment、不合法大小／alignment、entry 不在可執行資料或未 4-byte 對齊、容量不足等以 `ValueError` 報錯。尚不支援 ELF64、big-endian、relocatable / dynamic ELF、TLS、RVC / 浮點 ABI、extended section numbering、可寫入的 code。
- Loader 不預先 decode 整份 binary；是否支援指令由 Hart 執行時檢查。符號僅供觀察，不做 relocation。
- main 讀取 Config 與 ELFImage，再交給 `System(config, image)` 建立共享 IMEM / DMEM；System 傳入 `num_cores × stack_size` 供 loader 檢查並載入一次，再依 §4 reset 各 Hart。重疊或 stack 容量不足時，在寫入 memory 與建立 Hart 前報錯（D025、D027）。
- `run <ELF> --config <YAML> --steps N` 呼叫 `System.run(N)`，最多前進 N cycles；每 cycle 依 cache_and_bus.md §3.1 推進匯流排與各 Hart（有 L1，D058），全部 exit 時提前停止。指令使用逐條 1-cycle stub；DMEM、c2c、`BusUpgr` 延遲依 config。省略 `--config` 用 `Config()`，不自動搜尋情境設定；省略 `--steps` 為 0，只載入與初始化。加上 `--headless` 則改為執行到全部 exit（或 `system.max_cycles`），並印出 metrics.md 的指標與交叉檢查結果（M7.0）。
- `--steps` 用完但未達 `system.max_cycles` 時只回報暫停，不宣稱程式結束；輸出包含目前 `Cycle`。全部 exit 才顯示 `Program exited` 與各 Hart 的結束碼。達全域上限而未完成時報 timeout、CLI 回傳 1；任一已結束 Hart 的 code 非 0 或執行錯誤也回傳 1。

```powershell
python -m rvcoh run programs/scenarios/two_harts/main.elf --config programs/scenarios/two_harts/config.yaml --steps 4096
```

目前 two_harts 產物於預設延遲下在 MSI L1 模式 295 cycles、無 cache 的功能式 golden model 124 輪 正常 exit，兩核 PC = `0x0000000c`、exit_code = 0；分別印出自己的 Hart ID，整合測試確認 `results = [12, 16]`。本次步數不足且未達全域上限時可暫停並續跑。
測試見 `tests/unit/test_elf_loader.py`、`tests/unit/test_cli.py`、`tests/integration/test_elf_program.py`。

僅查看組合語言，不載入 memory 或執行 Hart：

```powershell
python -m rvcoh disasm programs/scenarios/two_harts/main.elf
```

CLI 呼叫 `decoder.disassemble()` 列出可執行 segment 的位址、machine word 與組合語言；不需要 config。格式與不支援編碼的顯示方式見 [isa.md §1.1](isa.md#11-decoder-目前實作範圍)。

## 7. 其他規格

本節各項原為「待決定」，已全部定案。PF-1b、PF-3、PF-4 尚未實作，實作為選做（M5.2，D072）。

### PF-1b 標記呼叫的 ecall 編號
- **問題：** PF-1 採 Linux 慣例，但 Linux 沒有「記錄目前 cycle」的呼叫；RQ3 的 lock 取得延遲需要 `mark_begin(id)` / `mark_end(id)`。
- **規格：** 用 Linux 不會用到的大編號：`a7 = 0x1000` 為 `mark_begin`、`0x1001` 為 `mark_end`，`a0` = 標記編號；M5.2 實作時加入 §2 的表格並註明是 rvcoh 自訂。
- **狀態：** 定案（D073）；實作為選做（M5.2，D072）

### PF-3 三種 lock 的 C 寫法（S3、RQ3）
- **問題：** 不同 `__atomic` builtin 會編成不同指令，RQ3 要比較的正是指令序列的差異，必須固定下來。
- **規格：**

| 函式 | 寫法 | 預期指令 |
|---|---|---|
| `spin_lock_tas` | `while (__atomic_exchange_n(l, 1, __ATOMIC_ACQUIRE)) ;` | `amoswap.w.aq` 迴圈 |
| `spin_lock_ttas` | 先 `while (*l) ;` 在本地讀到 0，再 `__atomic_exchange_n` | `lw` 迴圈 + `amoswap.w.aq` |
| `spin_lock_lrsc` | inline asm 直接寫 `lr.w` / `sc.w` 迴圈 | `lr.w.aq` / `sc.w` |
| `spin_unlock` | `__atomic_store_n(l, 0, __ATOMIC_RELEASE)` | `fence` + `sw` |

  LR/SC 版用 inline asm 而不是 `__atomic_compare_exchange`，因為後者產生的序列依 GCC 版本而變，教學與實驗都需要固定。M5.2 完成時用 objdump 確認每個函式的指令序列，貼進本文件。
- **狀態：** 定案（D073）；實作為選做（M5.2，D072）

### PF-4 Barrier 演算法
- **規格：** sense-reversing centralized barrier：一個計數器（`amoadd.w`）+ 一個全域 sense 旗標，各核在本地 sense 上自旋。計數器與旗標各自放在獨立的 64-byte 區塊，避免 barrier 本身造成 false sharing。
- **狀態：** 定案（D073）；實作為選做（M5.2，D072）

### PF-6 輸出位置（已定案，D033）
- **決定：** 採逐 Hart 緩衝至換行，CLI stdout 每行加 `[hart N]` 前綴；各行依完成順序顯示，exit 時發布尚未換行的尾段。
- **介面：** System 持有共享 `Console`，Hart 在 write-back 發布資料；Console 不做 host I/O，`drain_lines()` 取出 `(hart_id, bytes)` 並清除已完成行，供 CLI / 未來 UI 使用。CLI 於本次 run 結束、暫停或錯誤後顯示已完成行。
- **續跑／reset：** 暫停不 flush 半行，續跑接續內容；Hart reset 丟棄本核未換行尾段，不刪除已完成行或其他 Hart 資料。已提交輸出不因後續執行錯誤回滾。
- **文字顯示：** 核心保留原始 bytes，CLI 以 UTF-8 解碼，無效編碼以替代字元顯示。跨 write 的 UTF-8 bytes 在組成完整行後才解碼。
- **範例：** `programs/scenarios/hello_harts/` 驗證 print_str / putchar / sys_write 與雙核輸出；`programs/isa_tests/rv32im/` 已驗證 M 與 print_int（含 INT_MIN / INT_MAX / 0 / 負數）。標準 printf 尚未提供；UI 底部輸出列留待 M2。

### PF-8 `write` 的 buffer 怎麼讀
- **問題：** `write` 的 buffer 在 DMEM，最新的值很可能還在某個 L1 的 dirty line 裡（例如 `putchar` 的字元就放在 stack 上）。模擬器若直接讀 DMEM，會印出舊值。
- **規格：** ECALL write 以 **debug read** 讀 buffer，逐 byte 決定來源：本核 L1 有該 line → 讀本核；否則任何一核持有 dirty（`on_evict` 為 true）的副本 → 讀該副本；都沒有 → 讀 DMEM。不上匯流排、不改 cache 狀態與替換順序、不計統計、不花 cycle。無 cache 模式直接讀 DMEM。
- 實作：`SnoopBus.debug_read_bytes(hart_id, address, size)`；`System.debug_read(address, size)` 用同一規則但不指定核（給 UI、測試、golden model）。
- **不採用：** hart 把 buffer 逐 byte 當成一般 load 執行（真實，但會改變 cache 狀態與統計，印一行字就擾動實驗）。
- **狀態：** 定案（D056）

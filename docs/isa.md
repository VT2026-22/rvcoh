# 指令集：支援清單與實作選擇

> **狀態：全部定案、部分實作**——ISA-1～ISA-7 已定案（D022、D028、D060、D074）。48 條非 atomic 指令已完成 Decode / 反組譯與 Hart 處理（含 M、FENCE、ECALL exit / write、EBREAK 拋錯）；A extension 的規格依 ISA-2～ISA-4、ISA-7，實作為選做（M5.1，D072）。
> **讀者：** 寫 `decoder.py`、`hart.py`、`programs/isa_tests/` 的人。
> **上層文件：** PLAN §1.5；D009。
> 本文件**不重寫 RISC-V 規格**。指令語意以 *The RISC-V Instruction Set Manual, Volume I: Unprivileged ISA* 為準，這裡只記「支援哪些」與「規格留給實作決定的部分」。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 目標支援清單（共 59 條；主線 48 條，A 擴充 11 條為選做，D072）

每條指令的目前實作狀態見本文最下方 [§4](#4-逐條指令實作狀態)。

「測試檔」欄在寫 `isa_tests` 時填入；M1 完成條件 = RV32I + M 每列都有測試檔且通過。

| 類別 | 指令 | 數量 | 測試檔 |
|---|---|---|---|
| 上半立即值 | `LUI` `AUIPC` | 2 | |
| 跳躍 | `JAL` `JALR` | 2 | |
| 分支 | `BEQ` `BNE` `BLT` `BGE` `BLTU` `BGEU` | 6 | |
| Load | `LB` `LH` `LW` `LBU` `LHU` | 5 | |
| Store | `SB` `SH` `SW` | 3 | |
| 立即值運算 | `ADDI` `SLTI` `SLTIU` `XORI` `ORI` `ANDI` `SLLI` `SRLI` `SRAI` | 9 | |
| 暫存器運算 | `ADD` `SUB` `SLL` `SLT` `SLTU` `XOR` `SRL` `SRA` `OR` `AND` | 10 | |
| 系統 | `FENCE` `ECALL` `EBREAK` | 3 | `programs/isa_tests/rv32im/`（FENCE / ECALL）；`tests/unit/test_ebreak.py` |
| M 乘除法 | `MUL` `MULH` `MULHSU` `MULHU` `DIV` `DIVU` `REM` `REMU` | 8 | `programs/isa_tests/rv32im/` |
| A 原子指令 | `LR.W` `SC.W` `AMOSWAP.W` `AMOADD.W` `AMOXOR.W` `AMOAND.W` `AMOOR.W` `AMOMIN.W` `AMOMAX.W` `AMOMINU.W` `AMOMAXU.W` | 11 | 選做（D072） |

**不支援**（遇到 → 停止並報錯，顯示 hart、PC、指令 word）：C extension（壓縮指令）、CSR 指令（`Zicsr`）、`FENCE.I`、特權指令。

### 1.1 Decoder 目前實作範圍

上表為完整目標清單，不代表目前已全部實作。第一版 `rvcoh/decoder.py` 只提供純解碼：

- `decode(word)` 接收 unsigned 32-bit integer，回傳 frozen `Instruction`。
- 固定欄位以 `_rd()`、`_rs1()`、`_rs2()`、`_funct3()`、`_funct7()` 共用擷取；R / U 格式由 `_decode_r()` / `_decode_u()` 處理。各格式的 immediate 與 shamt 保留獨立位元處理，不套用 register 欄位名稱。
- 目前解碼完整目標 RV32I + M，共 48 條非 atomic 指令；A extension 仍拒絕。
- 結果包含 `word`、大寫 `op`、`rd`、`rs1`、`rs2`、`imm`；該指令沒有的 operand 為 `None`。
- I / S / B / J immediate 做 sign extension；B / J 為 byte offset，不包含 PC。U immediate 已左移 12 bits 並以 signed 32-bit 表示；shift immediate 為 0–31 的 `shamt`。
- 依 opcode 與相關的 funct3 / funct7 檢查支援性。未支援或非法編碼拋出含 instruction word 的 `ValueError`，不默默跳過；Hart / PC 錯誤資訊由後續 Hart 層補上。
- pseudo-instruction 依實際編碼解碼，例如 `nop` → `ADDI`、`ret` → `JALR`。
- ECALL / EBREAK 只接受精確編碼 `0x00000073` / `0x00100073`，無顯式 operands；其餘 SYSTEM encoding 仍報錯。OP opcode `0x33` 的 funct7=1 解碼 8 條 M 指令。MISC-MEM opcode `0x0f` 僅接受 funct3=0 的 FENCE，FENCE.I 仍不支援。
- FENCE 保存 `pred`、`succ`、`fm`；依 base ISA 忽略 rd / rs1，非零 fm 仍採普通 fence 的較強排序語意。反組譯顯示 i/o/r/w 集合（空集合為 0），非零 fm 附註原始 mode，不宣稱支援額外 extension。
- 不讀寫 memory、不修改 registers / PC、不處理 cycle、alignment 或指令執行行為。單元測試見 `tests/unit/test_decoder.py`。
- `disassemble(instruction: Instruction) -> str` 將上述 48 條解碼結果轉成小寫 mnemonic 與 ABI register 名稱（zero / ra / sp / a0 等）；無副作用，不讀 Hart 狀態。測試見 `tests/unit/test_disassemble.py`、`test_m_extension.py`、`test_fence.py`。
- 輸出真實指令，不轉成 `li` / `ret` / `nop` 等 pseudo-instruction；load / store / JALR 使用 `offset(base)`，U-type 顯示原始 20-bit 十六進位 immediate，其他立即值為十進位。Branch / JAL 目標以 `.+N` / `.-N` 表示相對於該指令 PC 的 byte offset，不假裝是絕對位址。
- `python -m rvcoh disasm <ELF>` 由 CLI 走訪可執行 segment 的檔案 bytes，列出位址、machine word 與組合語言。不建立 memory / Hart、不執行、不列 DMEM / BSS；未知編碼以 `.word` 加註不支援，未對齊前綴或不足 4 bytes 的尾端以 `.byte` 顯示。這是線性列表，不還原原始註解、labels 或 code 中混入的資料結構。

### 1.2 Hart 目前實作範圍

`rvcoh/hart.py` 的 `Hart(hart_id, imem, bus, console=None)` 接收 IMEM、共享 Bus 與可選的 Console（未指定時建立獨立 Console），
每個 Hart 各自保存 `regs[32]`、`pc`、`state`、`exit_code`；`exited`、`stalled` 由 `state` 推得（`EXITED`、`WAIT_BUS`，architecture.md §3.1）。
建構時 registers 為 0、PC 為 IMEM base；程式啟動時再呼叫 `reset()` 設定平台初值。

| Method | 責任 |
|---|---|
| `reset(entry_point, stack_pointer, num_cores)` | 清空 registers，設定 PC、x2/sp、x10/a0 = hart_id、x11/a1 = num_cores，`state` 回到 `IDLE`、清除 pending 狀態；不清 memory，不改 cycle 設定。在 `WAIT_BUS`（等匯流排）時拋 `RuntimeError`、不改任何狀態（D081）。建構時 `stats` 與 `classifier` 必須一起給或都不給，否則 `ValueError`。 |
| `read_reg(index)` / `write_reg(index, value)` | 集中 register 存取；x0 讀取為 0、寫入忽略，寫回截斷為 32 bits。外部要修改 registers 時也使用 `write_reg()`。 |
| `fetch()` | 只從 IMEM 的 PC 位址讀取 4 bytes，不推進 PC。 |
| `decode(word)` | 呼叫純 Decoder；解碼錯誤補上 Hart / PC。 |
| `execute(instruction)` | 計算 ALU 結果、有效位址、store 資料與 next PC，回傳 `ExecutionResult`；不修改 registers、PC 或 memory。 |
| `memory_access(result)` | load 從 DMEM 讀取並處理符號延伸，更新 `result.value`；store 將 execute 階段取得的資料寫入 DMEM。其他指令直接通過，回傳同一份 result。 |
| `write_back(result)` | 有 rd 時經 `write_reg()` 寫回結果，之後更新 PC；store / branch 沒有 rd，只更新 PC。 |
| `step()` | 無時序功能路徑（golden model），串起五階段並回傳本次 `Instruction`；已 exit 時回傳 `None`。`state` 不是 `IDLE`（有 timed instruction 未完成）或有 L1 時報錯。 |
| `tick(cycle)` | cache 模式的時序入口；依 `state` 前進一個 cycle（architecture.md §3.1 狀態轉換表）。指令完成才寫回並回傳 `Instruction`，否則回傳 `None`；不在同 cycle 執行下一條指令（D062）。 |

- 執行範圍為 48 條非 atomic 指令（含 ISA-6 的 EBREAK 拋錯處理）。Load / store 預設經 L1 與 SnoopBus（cache_and_bus.md §3，D058），有 L1 時不能用功能路徑 `step()`；沒有 L1 時只能用 `step()`，經直接 Bus 立即讀寫 DMEM，`tick()` 遇到 load / store 報錯（D062）。尚無通用 event queue。ECALL write 使用無時序 debug read（PF-8，D056）。
- `alu.py` 集中整數與 M 運算，Hart 保留取 operand 與 write-back。乘法使用完整精度後取高／低位；signed 除法只用整數、向零截斷，餘數符號跟隨被除數，最後寫回截斷 32 bits。M 與 FENCE 各有獨立 cycle 設定，stub 皆為 1；M 不額外送 memory request。
- 時序控制是顯式狀態機（D062，取代 D030）：`state` 加上 `pending_result`、`pending_request`、`remaining_cycles` 就是完整的執行狀態，外部直接讀取；reset 回到 `IDLE`，等匯流排時不能 reset（D081）。
- `ExecutionResult` 包含 `instruction`、`next_pc`、`value`、`address`、`exit_code`，供單條指令傳值；timed 路徑保存到 `pending_result` 跨 cycle 使用，不是 architectural register 或 event。不模擬多條指令重疊的 pipeline（D023、D029）。
- 功能路徑的 store 在 `memory_access()` 更新 DMEM；timed 路徑在 L1 hit（或 miss 後的重新存取）時更新 L1。兩者的 register / PC 都在 write-back 更新，錯誤不寫回。詳細 cycle 邊界見 architecture.md §3。
- PC、register 寫回與有效位址限制為 32 bits；signed 比較、算術右移與 LB / LH 符號延伸在執行時處理。
- JALR 先用原 rs1 計算目標並清除最低 bit，再寫入返回位址，支援 rd 與 rs1 相同。
- 未對齊處理見 ISA-1；越界或錯誤區域存取拋出 `IndexError`，包含 Hart、PC、address。這些錯誤不更新 PC、目的 register 或 memory。
- ECALL 在 execute 檢查 a7：93 擷取 a0 的完整 32-bit 結束碼，write-back 才設定 `exited` / `exit_code`，PC 保留在 ECALL；64 驗證 fd 1 並讀取 a1 / a2 指定的 DMEM bytes，存到 `ExecutionResult.output`，write-back 發布到 Console、a0 回傳 byte 數、PC 前進 4。其他 a7 報含 Hart / PC / a7 的 `ValueError`。Write 僅計 ECALL 基本 cycles，不加 DMEM stall，完整規則見 platform.md PF-6（D033）。測試見 `test_ecall.py`、`test_ecall_write.py`；A 本次不實作。
- EBREAK 在 execute 立即拋出含 Hart ID / PC 的 `RuntimeError`，不寫回、不 retire、不當成正常 exit；功能與 timed 路徑一致，詳見 ISA-6。測試見 `tests/unit/test_ebreak.py`。
- 測試見 `tests/unit/test_hart.py`、`tests/unit/test_hart_memory.py`、`tests/unit/test_hart_stages.py`、`tests/integration/test_hart_program.py`。階段測試驗證各階段修改狀態的時機。
- 整合測試直接將 little-endian 指令寫入 IMEM，再用 `Hart.step()` 執行；涵蓋逐步 PC / register / DMEM、不同寬度 load/store、branch loop、call/return 與 stack、錯誤前已完成的指令及錯誤後不再執行。新增案例使用兩組 memory 容量與非零 entry PC。
- 手動指令測試以指定結束 PC 與步數上限控制執行，無限迴圈會讓測試失敗；保留獨立的 memory 指令序列與 ECALL exit 測試，不依賴情境 ELF。測試不含 cycle 模擬。執行指令：`python -m pytest tests/integration/test_hart_program.py -v`。
- 另有 `tests/integration/test_elf_program.py`，直接從 ELF loader 載入 `two_harts/main.elf` 的 code / data、清零 BSS 並 reset Hart；驗證正常 exit、多核先後結束與資料結果。CLI 串接見 [platform.md §6.1](platform.md#61-elf-loader-與目前-cli)。

## 2. 已定案的行為

規格核對：[官方 M extension](https://github.com/riscv/riscv-isa-manual/blob/main/src/unpriv/m-st-ext.adoc)、[官方 RV32I（FENCE / SYSTEM）](https://github.com/riscv/riscv-isa-manual/blob/main/src/unpriv/rv32.adoc)。

- `FENCE` 為 no-op：in-order + blocking cache 下本來就循序一致（D009）。
- `ECALL` 的編號與作用見 platform.md PF-1。
- 寫入 `x0` 一律忽略。
- 除以零、溢位依規格處理，**不產生例外**：`DIV`/`DIVU` 除以 0 → 全 1；`REM`/`REMU` 除以 0 → 被除數；`DIV` 的 −2³¹ ÷ −1 → −2³¹、`REM` → 0。（每一條都要有 isa_test。）
- A 指令的 `aq` / `rl` 位元解碼並顯示在反組譯中，但不影響行為（模擬器已是循序一致）。

## 3. 實作選擇（全部定案）

### ISA-1 未對齊存取
- **選項：** A. 停止並報錯（hart、PC、位址）。B. 支援，跨 line 時拆成兩次存取。
- **建議：** A。正常 C 程式在 `-O1` 下不會產生未對齊存取；規格允許實作直接 trap；A 指令的未對齊存取本來就必須 trap。B 會讓 cache 存取路徑多一個少見分支。
- **決定：** 採 A（D022）。Hart 的 load / store 位址必須為存取寬度的倍數：byte 不限制、halfword 為 2-byte 對齊、word 為 4-byte 對齊。違反時拋出 `ValueError`，包含 Hart、PC、address，且不產生寫回或 memory 修改。
- **指令位址：** 目前無 C extension，fetch 與已採用的 branch / jump 目標須 4-byte 對齊。跳轉目標未對齊在跳轉指令報錯，且不寫回 link register；未成立的 branch 不檢查目標。JALR 先清除 bit 0 再檢查。
- **狀態：** 已定案；目前已支援指令沿用上述規則，未來 A 指令沿用自然對齊要求。

### ISA-2 LR/SC 的 reservation 規則
- **問題：** 規格把 reservation 的範圍與失效條件留給實作。**這會直接影響 RQ3 的 LR/SC 結果。**
- **規格：**
  - 範圍 = 一條 cache line（與真實實作一致，也能展示 coherence 與 LR/SC 的關係）。
  - 失效條件：本 hart 執行任何 SC；該 line 被其他核的 `BusRdX` / `BusUpgr` invalidate；該 line 被 evict；本 hart 對其他位址再做 LR（只保留一個 reservation）。
  - SC 執行時 reservation 已失效 → 立即失敗（`rd = 1`），**不上匯流排**。
  - SC 需要上匯流排（例如 line 在 S）→ stall；重新存取 L1 時（cache_and_bus.md §3.3）再檢查一次 reservation，失效就失敗。
- **狀態：** 定案（D074）；實作為選做（M5.1，D072）

### ISA-3 LR 用什麼權限取 line
- **選項：** A. LR 當一般讀（`op="read"`，可能拿到 S，SC 時再升級）。B. LR 直接要求寫入權限（`BusRdX`），SC 必定 hit。
- **決定：** A。protocol 只需要 `read` / `write` 兩種 op，概念最少；學生能看到「LR 拿 S → SC 觸發 BusUpgr」的過程。代價是 LR/SC 迴圈多一筆匯流排交易，**在 RQ3 結論中註明這是本模擬器的選擇**，真實實作多半用 B。
- **狀態：** 定案（D074）；實作為選做（M5.1，D072）

### ISA-4 AMO 怎麼對應到 cache 存取
- **規格：** 所有 AMO 都以 `op="write"` 存取 cache（需要寫入權限）；取得權限後在同一個 cycle 內完成「讀舊值 → 運算 → 寫回」，中間不可能被其他核插入。
- **狀態：** 定案（D074）；實作為選做（M5.1，D072）

### ISA-5 每條指令的 cycle 數
- **否決的原提案：** ~~所有指令（含 `MUL` / `DIV`）固定都是 1 cycle。~~
- **規格：** 每條指令各自有基本執行 cycle 設定，不以 opcode 類別或指令格式共用固定耗時。目前每條指令（含 `MUL` / `DIV`）都是 1 cycle。
- **設定位置（D074，照現有實作）：** 表格是 `rvcoh/config.py` 的 `INSTRUCTION_CYCLES`（mnemonic → cycle 數），每個 Hart 複製成自己的 `instruction_cycles`，開始指令時驗證其值為正整數。**不提供 YAML 欄位**：主線沒有需要改指令耗時的情境或實驗；要做敏感度測試時，在 Python 中改 `hart.instruction_cycles` 即可。日後真的需要 YAML 欄位再另開決策。
- load / store / AMO 若需要匯流排，另加 stall（cache_and_bus.md §3.4），不包含在指令的基本 cycle 設定中。本專案不模擬 pipeline，時序只用於相對比較。
- **狀態：** 定案並實作（D028、D029、D074）。

### ISA-6 EBREAK 的行為
- **否決的原提案：** ~~UI 模式：暫停在該指令（當作斷點，學生可在 C 裡用 `__builtin_trap()` 或 inline asm 設斷點）；headless 模式：停止並報錯。~~
- **決定：** 不分 UI / headless，執行 EBREAK 一律立即拋出既有的 `RuntimeError`，訊息為 `Hart N, PC=0x........: EBREAK: breakpoint encountered`（D060）。不提供 debugger 暫停／繼續或 semihosting 處理。
- **狀態與時序：** 在 execute 拋錯，PC 保留在 EBREAK、不改 registers / memory、不設定 `exited` / `exit_code`、不計 retired instructions。Timed 路徑在開始執行該指令的 cycle 報錯，不等待額外基本 cycles；System 已推進的 cycle 與先前完成的操作不回滾，例外向呼叫端傳遞。
- **語意：** EBREAK 是 breakpoint，不必然表示 C 程式有 bug；本專案將一般測資遇到 breakpoint 視為應中止的執行事件，與 ECALL 正常 exit 分開。
- **狀態：** 已定案並實作（2026-12-07）；`tests/unit/test_ebreak.py` 覆蓋功能／timed、cache 開關、Checker 開關、統計與 CLI。

### ISA-7 Golden model 的 LR/SC
- **問題：** golden model 關掉 cache（PLAN §7 第 5 點），但 LR/SC 仍需要 reservation。
- **規格：** 同樣以「line 大小的位址範圍」為 reservation 單位（用 config 的 `line_size` 算），失效條件改為「其他 hart 寫入該範圍」，讓兩種模式的語意盡量一致。
- **狀態：** 定案（D074）；實作為選做（M5.1，D072）

## 4. 逐條指令實作狀態

> 最後更新：2026-12-10。此表記錄實作進度，不代表已完成 review 或合併。

- **Decode：48 / 59 條完成**，已含 M、FENCE、EBREAK，atomic 維持拒絕。
- **Hart 處理：48 條完成**，含 M、FENCE、ECALL exit / write 與 EBREAK 拋錯（不 retire）。`tests/unit/test_m_extension.py`、`test_fence.py`、`test_ebreak.py` 與 `tests/integration/test_rv32im_elf.py` 覆蓋新增功能；`programs/isa_tests/rv32i/` 以真實 ELF 逐條檢查 RV32I 的 37 條指令（`tests/integration/test_rv32i_elf.py`，有／無 cache）。
- **反組譯：48 / 59 條完成**；`disassemble()` 對應所有目前可 decode 的指令，CLI 可列出 ELF code。
- 「未實作」表示仍在目標範圍內，預計後續補上；不是永久不支援。§1 列出的 C / CSR / FENCE.I / 特權指令仍屬範圍外。

| 類別 | 指令 | Decode | Hart 執行 | 反組譯 |
|---|---|---|---|---|
| 上半立即值 | `LUI` | 完成 | 完成 | 完成 |
| 上半立即值 | `AUIPC` | 完成 | 完成 | 完成 |
| 跳躍 | `JAL` | 完成 | 完成 | 完成 |
| 跳躍 | `JALR` | 完成 | 完成 | 完成 |
| 分支 | `BEQ` | 完成 | 完成 | 完成 |
| 分支 | `BNE` | 完成 | 完成 | 完成 |
| 分支 | `BLT` | 完成 | 完成 | 完成 |
| 分支 | `BGE` | 完成 | 完成 | 完成 |
| 分支 | `BLTU` | 完成 | 完成 | 完成 |
| 分支 | `BGEU` | 完成 | 完成 | 完成 |
| Load | `LB` | 完成 | 完成 | 完成 |
| Load | `LH` | 完成 | 完成 | 完成 |
| Load | `LW` | 完成 | 完成 | 完成 |
| Load | `LBU` | 完成 | 完成 | 完成 |
| Load | `LHU` | 完成 | 完成 | 完成 |
| Store | `SB` | 完成 | 完成 | 完成 |
| Store | `SH` | 完成 | 完成 | 完成 |
| Store | `SW` | 完成 | 完成 | 完成 |
| 立即值運算 | `ADDI` | 完成 | 完成 | 完成 |
| 立即值運算 | `SLTI` | 完成 | 完成 | 完成 |
| 立即值運算 | `SLTIU` | 完成 | 完成 | 完成 |
| 立即值運算 | `XORI` | 完成 | 完成 | 完成 |
| 立即值運算 | `ORI` | 完成 | 完成 | 完成 |
| 立即值運算 | `ANDI` | 完成 | 完成 | 完成 |
| 立即值運算 | `SLLI` | 完成 | 完成 | 完成 |
| 立即值運算 | `SRLI` | 完成 | 完成 | 完成 |
| 立即值運算 | `SRAI` | 完成 | 完成 | 完成 |
| 暫存器運算 | `ADD` | 完成 | 完成 | 完成 |
| 暫存器運算 | `SUB` | 完成 | 完成 | 完成 |
| 暫存器運算 | `SLL` | 完成 | 完成 | 完成 |
| 暫存器運算 | `SLT` | 完成 | 完成 | 完成 |
| 暫存器運算 | `SLTU` | 完成 | 完成 | 完成 |
| 暫存器運算 | `XOR` | 完成 | 完成 | 完成 |
| 暫存器運算 | `SRL` | 完成 | 完成 | 完成 |
| 暫存器運算 | `SRA` | 完成 | 完成 | 完成 |
| 暫存器運算 | `OR` | 完成 | 完成 | 完成 |
| 暫存器運算 | `AND` | 完成 | 完成 | 完成 |
| 系統 | `FENCE` | 完成 | 完成：no-op | 完成 |
| 系統 | `ECALL` | 完成 | 完成：exit / write | 完成 |
| 系統 | `EBREAK` | 完成 | 完成：拋 RuntimeError，不 retire | 完成 |
| M 乘除法 | `MUL` | 完成 | 完成 | 完成 |
| M 乘除法 | `MULH` | 完成 | 完成 | 完成 |
| M 乘除法 | `MULHSU` | 完成 | 完成 | 完成 |
| M 乘除法 | `MULHU` | 完成 | 完成 | 完成 |
| M 乘除法 | `DIV` | 完成 | 完成 | 完成 |
| M 乘除法 | `DIVU` | 完成 | 完成 | 完成 |
| M 乘除法 | `REM` | 完成 | 完成 | 完成 |
| M 乘除法 | `REMU` | 完成 | 完成 | 完成 |
| A 原子指令 | `LR.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `SC.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOSWAP.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOADD.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOXOR.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOAND.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOOR.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOMIN.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOMAX.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOMINU.W` | 未實作 | 未實作 | 未實作 |
| A 原子指令 | `AMOMAXU.W` | 未實作 | 未實作 | 未實作 |

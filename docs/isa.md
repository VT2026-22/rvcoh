# 指令集：支援清單與實作選擇

> **狀態：骨架**——「待決定」項目討論中。定案後把該項改寫成規格；有取捨的另記 DECISIONS。
> **讀者：** 寫 `decoder.py`、`hart.py`、`programs/isa_tests/` 的人。
> **上層文件：** PLAN §1.5；D009。
> 本文件**不重寫 RISC-V 規格**。指令語意以 *The RISC-V Instruction Set Manual, Volume I: Unprivileged ISA* 為準，這裡只記「支援哪些」與「規格留給實作決定的部分」。
> 改了這裡描述的行為，要在同一個 PR 更新本文件。

---

## 1. 支援清單（共 59 條）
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
| 系統 | `FENCE` `ECALL` `EBREAK` | 3 | |
| M 乘除法 | `MUL` `MULH` `MULHSU` `MULHU` `DIV` `DIVU` `REM` `REMU` | 8 | |
| A 原子指令 | `LR.W` `SC.W` `AMOSWAP.W` `AMOADD.W` `AMOXOR.W` `AMOAND.W` `AMOOR.W` `AMOMIN.W` `AMOMAX.W` `AMOMINU.W` `AMOMAXU.W` | 11 | |

**不支援**（遇到 → 停止並報錯，顯示 hart、PC、指令 word）：C extension（壓縮指令）、CSR 指令（`Zicsr`）、`FENCE.I`、特權指令。

## 2. 已定案的行為
- `FENCE` 為 no-op：in-order + blocking cache 下本來就循序一致（D009）。
- `ECALL` 的編號與作用見 platform.md PF-1。
- 寫入 `x0` 一律忽略。
- 除以零、溢位依規格處理，**不產生例外**：`DIV`/`DIVU` 除以 0 → 全 1；`REM`/`REMU` 除以 0 → 被除數；`DIV` 的 −2³¹ ÷ −1 → −2³¹、`REM` → 0。（每一條都要有 isa_test。）
- A 指令的 `aq` / `rl` 位元解碼並顯示在反組譯中，但不影響行為（模擬器已是循序一致）。

## 3. 待決定

### ISA-1 未對齊存取
- **選項：** A. 停止並報錯（hart、PC、位址）。B. 支援，跨 line 時拆成兩次存取。
- **建議：** A。正常 C 程式在 `-O1` 下不會產生未對齊存取；規格允許實作直接 trap；A 指令的未對齊存取本來就必須 trap。B 會讓 cache 存取路徑多一個少見分支。
- **狀態：** 待決定

### ISA-2 LR/SC 的 reservation 規則
- **問題：** 規格把 reservation 的範圍與失效條件留給實作。**這會直接影響 RQ3 的 LR/SC 結果。**
- **建議：**
  - 範圍 = 一條 cache line（與真實實作一致，也能展示 coherence 與 LR/SC 的關係）。
  - 失效條件：本 hart 執行任何 SC；該 line 被其他核的 `BusRdX` / `BusUpgr` invalidate；該 line 被 evict；本 hart 對其他位址再做 LR（只保留一個 reservation）。
  - SC 執行時 reservation 已失效 → 立即失敗（`rd = 1`），**不上匯流排**。
  - SC 需要上匯流排（例如 line 在 S）→ stall；重新執行時（cache_and_bus.md CB-3）再檢查一次 reservation，失效就失敗。
- **狀態：** 待決定

### ISA-3 LR 用什麼權限取 line
- **選項：** A. LR 當一般讀（`op="read"`，可能拿到 S，SC 時再升級）。B. LR 直接要求寫入權限（`BusRdX`），SC 必定 hit。
- **建議：** A。protocol 只需要 `read` / `write` 兩種 op，概念最少；學生能看到「LR 拿 S → SC 觸發 BusUpgr」的過程。代價是 LR/SC 迴圈多一筆匯流排交易，**在 RQ3 結論中註明這是本模擬器的選擇**，真實實作多半用 B。
- **狀態：** 待決定

### ISA-4 AMO 怎麼對應到 cache 存取
- **建議：** 所有 AMO 都以 `op="write"` 存取 cache（需要寫入權限）；取得權限後在同一個 cycle 內完成「讀舊值 → 運算 → 寫回」，中間不可能被其他核插入。
- **狀態：** 待決定

### ISA-5 每條指令的 cycle 數
- **建議：** 所有指令（含 `MUL` / `DIV`）都是 1 cycle；load / store / AMO 若需要匯流排，另加 stall（cache_and_bus.md CB-4）。本專案不模擬 pipeline，時序只用於相對比較。
- **狀態：** 待決定

### ISA-6 EBREAK 的行為
- **建議：** UI 模式：暫停在該指令（當作斷點，學生可在 C 裡用 `__builtin_trap()` 或 inline asm 設斷點）；headless 模式：停止並報錯。
- **狀態：** 待決定

### ISA-7 Golden model 的 LR/SC
- **問題：** golden model 關掉 cache（PLAN §7 第 5 點），但 LR/SC 仍需要 reservation。
- **建議：** 同樣以「line 大小的位址範圍」為 reservation 單位（用 config 的 `line_size` 算），失效條件改為「其他 hart 寫入該範圍」，讓兩種模式的語意盡量一致。
- **狀態：** 待決定

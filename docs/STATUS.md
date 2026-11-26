# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準；這裡只記整體狀態與需要交接的細節。

**最後更新：** 2026-11-27
**目前里程碑：** M0 工具鏈與 M1 模擬器基礎元件進行中

## 目前狀態
- 已完成：專案計劃、AI 協作規則、GitHub private repo `jackson8994/rvcoh`（只允許 squash merge、合併後自動刪分支）。
- 已定案（見 DECISIONS D005–D033）：
  - 定位：大學生教學 demo，CHIP-8 風格，好讀 > 真實 > 速度
  - C 程式 → xPack `riscv-none-elf-gcc` → ELF，自寫精簡 ELF loader
  - RV32IMA；IMEM `0x0000_0000` / DMEM `0x8000_0000`，大小皆可設定；L1 大小可設定
  - MSI + MESI + MOESI；pygame UI 直接驅動模擬器
  - 註解英文、文件繁中
  - 研究內容 RQ1–RQ5 全部納入（D011，PLAN §1.4，里程碑 M7）
  - 多人協作流程（D012）：feature branch + PR + review + squash merge；PLAN §0 協作者名單、§6.1 進度追蹤表；`.gitattributes`、PR 模板已建立
  - Protocol 介面改為 `INVALID` + `on_cpu` / `on_fill` / `on_snoop` / `on_evict`，新增 `WriteBack` 交易（D013）
  - 計劃一致性修正：~~核心數 1–8~~（由 D021 取代為 1–256）、刪 seed、golden model 適用範圍、padding 補到 64 bytes（D014、D021）
- 細部規格文件骨架已建立：`cache_and_bus`、`platform`、`isa`、`config`、`metrics`，各列出待決定項目與建議（追蹤表 M0.6–M0.8、M3.0、M3.5）。
- M0.1 完成（分支 `chore/m0.1-repo-setup`）：`.gitignore`、`pyproject.toml`（pygame-ce、pyyaml；`[exp]` matplotlib；`[dev]` pytest、ruff）、`rvcoh/`、`ui/` 空套件、`tests/unit`、`tests/integration`。
  - 開發環境：`python -m venv .venv` → 啟用後 `pip install -e ".[dev]"`；`python -m pytest -q`、`ruff check . && ruff format --check .` 皆通過。
  - `tests/unit/test_layering.py`：自動檢查 `rvcoh/` 沒有 import `ui`、pygame、matplotlib、multiprocessing。
- M0.2 runtime（分支 `feat/m0.2-runtime`）：`programs/runtime/` 的 `crt0.S`、`link.ld`、`rvcoh.h`、`mini_lib.c`。
  - platform.md PF-1（**Linux 慣例**：`a7=93` exit、`a7=64` write，D017）、PF-2、PF-5、PF-7（採建議，D018）已定案。
  - `.bss` 由 ELF loader 清零，`crt0` 不清（platform.md §6）；目前 loader 已實作。
- 模擬器：`rvcoh/config.py` 預設單核（可設定 1–256），已實作 YAML 部分覆寫、dataclass、大小解析與集中驗證；CFG-4 的 stack / ELF 重疊檢查已定案並放在 loader（D025），其他待決規則未先加入。
- ELF / System / CLI：main 載入 config / ELFImage 後交給 System；`step()` 推進 1 cycle，依序 DMEM → Bus → Hart；`run(N)` / CLI `--steps N` 是 cycle 上限，可續跑，全部 exit 提前停止（D029、D032）。預設 0 cycles 僅載入。
- Memory：共用同步讀寫保留，IMEM 無額外延遲；DMEM 各 request 改用 while / yield 等到 `送出 cycle + latency`，保留完成時間／資料／done／cancelled。多筆可重疊，完成或取消後清除 generator，不含仲裁（D031）。
- Decoder：已支援 38 條 RV32I 解碼與 `disassemble()`（含 ECALL）；`decode()` 每個 opcode 獨立 case 並附同行中文功能註解，底層共用欄位解析；SYSTEM 由 `_decode_system()` 辨識 ECALL，其餘編碼呼叫 `_unsupported()`。`python -m rvcoh disasm <ELF>` 可列出位址 / machine word / ABI 組合語言，不執行 Hart。M / A、FENCE / EBREAK 待補。
- Hart / Bus：Hart 以 yield 等待，資料存取走共享 Bus，暫允許多筆重疊、依送出順序完成、不加延遲；一次一筆＋round-robin 保留為後續目標（D032）。ECALL exit / write 已支援，Console 按 Hart 緩衝，CLI 加標籤逐行顯示（D033）；尚無 cache / snoop。
- 指令時序：已接入 `STUB_INSTRUCTION_CYCLES`，38 條支援指令各為 1 cycle，每核複製設定；可獨立調整，正式 YAML 格式仍待定（D028、D029）。
- Hart 整合測試：直接載入 IMEM，由 `step()` 執行；20 個案例涵蓋算術、load/store、branch loop、call/return 與 stack、錯誤停止及步數上限；新增案例驗證兩組 memory 容量與非零 entry PC。
- 情境測資：移除 simple_memory；two_harts 印出各自 Hart ID，742 cycles、results = [12, 16]；hello_harts 880 cycles。全專案 755 tests 通過，含 latency 1 / 3 / 20、write 驗證／提交邊界、逐核緩衝與 CLI 輸出；既有 ELF / CLI 測試已改用 two_harts。

## 進行中
- M0.2（楊凱鈞）：PR #4 待 review；合併前確認追蹤表的「實際完成」日期。
- M1.1（吳宗喬）：`config.py` 實作已完成，待 review；依目前任務不新增測試，尚未標記完成。
- M1.2 / M1.6（吳宗喬）：ELF loader、stack 重疊檢查、cycle System 與 CLI 已實作，所有 Hart exit 後結束，非零 code 回報失敗；正式 headless 待補，尚待 review。
- M1.3（吳宗喬）：IMEM / DMEM 與單元測試已完成，待 review。
- M1.4 / M1.5（吳宗喬）：38 / 59 條 Decode 與反組譯；Hart 原 37 條與 ECALL exit / write 已測試，其餘指令待補，尚待 review；逐條狀態見 [isa.md §4](isa.md#4-逐條指令實作狀態)。
- M0.3（吳宗喬）：保留 two_harts / hello_harts 的 C / 組合語言 / ELF、編譯說明與執行測試，待 review。
- M4.1（吳宗喬）：暫時性 Bus 與多核整合已測試；一次一筆＋round-robin / snoop 後續實作。

## 下一步（M0）
1. 協作者：吳宗喬（wdfw）、張毓倫（chullukechul）已加入 repo；謝旻晏（BunanSia）的邀請待接受。PR #1–#3 已合併；M0.2 的 PR 需一位協作者 review。
   - `main` **不設分支保護**（D015）：GitHub 不會擋直接 push 或未經 review 的合併，全靠大家遵守 CLAUDE.md 的 Git 規則。
2. 每位協作者安裝 xPack GNU RISC-V Embedded GCC，確認 `riscv-none-elf-gcc --version` 可執行（需加入 PATH）；README 寫安裝步驟含上面的 Python 環境（M0.4）。
3. Review ECALL write、PF-6 Console 逐行輸出與 hello_harts ELF；M 指令尚未支援，print_int / 標準 printf 不在本次範圍，UI 輸出列待 M2。
4. Review D029～D032 的 cycle 邊界、Hart / Memory / Bus generator 與公開狀態；正式指令 cycle config 格式與 Event 欄位仍待補。
5. 後續擴充其餘指令與 cache；Bus 一次一筆＋round-robin / snoop 及交易時序依 CB 決議接入。

## 待決定
- 細部文件中的待決定項目（各附建議）。依需要的時間排序：
  - M1 前：isa.md ISA-2～ISA-4 / ISA-6～ISA-7、ISA-5 的 config 格式、config.md CFG-3 / CFG-5 與 CFG-4 其餘規則；PF-6 已定案（D033），每指令 cycles / stub、CFG-1、CFG-2、ISA-1 與 stack 重疊檢查亦已定案
  - M3 前：cache_and_bus.md CB-1～CB-10、metrics.md 初版、platform.md PF-8（`write` 的 buffer 要經 L1 的 debug read，否則會讀到舊值）
  - M5 前：platform.md PF-1b（mark 標記的 ecall 編號）、PF-3、PF-4（lock / barrier 寫法）
- 4 核時的畫面版面——M4 前決定。
- 各項目的負責人與預計完成日——分工會議後填入 PLAN §6.1。

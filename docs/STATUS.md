# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準；這裡只記整體狀態與需要交接的細節。

**最後更新：** 2026-11-26
**目前里程碑：** M0 工具鏈與 M1 模擬器基礎元件進行中

## 目前狀態
- 已完成：專案計劃、AI 協作規則、GitHub private repo `jackson8994/rvcoh`（只允許 squash merge、合併後自動刪分支）。
- 已定案（見 DECISIONS D005–D027）：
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
- ELF / System / CLI：main 讀取 config 與 ELFImage 後交給 `System(config, image)` 組裝 memory / Harts、載入與 reset，再呼叫 `run(N)`；支援 step、續跑與 finished / failed，不含 cycle / events（D027）。CLI 預設 0 步僅載入。
- Memory：`rvcoh/memory.py` 已實作共用 `Memory`，IMEM / DMEM 共用 little-endian 讀寫與越界檢查；ISA-1 已定案（D022），alignment 與錯誤的 Hart / PC 資訊由 Hart 處理。
- Decoder：已支援 38 條 RV32I 解碼與 `disassemble()`（含 ECALL）；固定欄位共用 function。`python -m rvcoh disasm <ELF>` 可列出位址 / machine word / ABI 組合語言，不執行 Hart。M / A、FENCE / EBREAK 待補。
- Hart：已實作 registers、reset 與五階段（D023）；支援原 37 條指令與 ECALL exit（a7=93），write-back 保存結束碼並停止該 Hart（D026）。直接接 IMEM / DMEM，未加入 cycle / cache；write syscall 仍報錯。
- Hart 整合測試：直接載入 IMEM，由 `step()` 執行；20 個案例涵蓋算術、load/store、branch loop、call/return 與 stack、錯誤停止及步數上限；新增案例驗證兩組 memory 容量與非零 entry PC。
- 最小情境測資：`simple_memory/main.elf` 已透過 System 整合測試，18 輪後正常 exit，result = 12、exit_code = 0、PC 保留 0x0c；全專案 639 tests 通過，含 System 初始化 / 續跑 / 多核 exit 與 CLI 串接。

## 進行中
- M0.2（楊凱鈞）：PR #4 待 review；合併前確認追蹤表的「實際完成」日期。
- M1.1（吳宗喬）：`config.py` 實作已完成，待 review；依目前任務不新增測試，尚未標記完成。
- M1.2 / M1.6（吳宗喬）：ELF loader、stack 重疊檢查、功能 System 與 CLI 已實作，所有 Hart exit 後結束，非零 code 回報失敗；正式 headless 待補，尚待 review。
- M1.3（吳宗喬）：IMEM / DMEM 與單元測試已完成，待 review。
- M1.4 / M1.5（吳宗喬）：38 / 59 條 Decode 與反組譯；Hart 原 37 條與 ECALL exit 已測試，write 與其餘指令待補，尚待 review；逐條狀態見 [isa.md §4](isa.md#4-逐條指令實作狀態)。
- M0.3（吳宗喬）：最小 C / 組合語言 / ELF 與編譯說明已建立，待 review。

## 下一步（M0）
1. 協作者：吳宗喬（wdfw）、張毓倫（chullukechul）已加入 repo；謝旻晏（BunanSia）的邀請待接受。PR #1–#3 已合併；M0.2 的 PR 需一位協作者 review。
   - `main` **不設分支保護**（D015）：GitHub 不會擋直接 push 或未經 review 的合併，全靠大家遵守 CLAUDE.md 的 Git 規則。
2. 每位協作者安裝 xPack GNU RISC-V Embedded GCC，確認 `riscv-none-elf-gcc --version` 可執行（需加入 PATH）；README 寫安裝步驟含上面的 Python 環境（M0.4）。
3. Review ELF loader、stack 邊界、ECALL exit、CLI 與真實 ELF 整合測試；確認 PF-6 後補 write syscall。
4. Review `docs/architecture.md` 功能 System 初版（M0.5）；Event 欄位與 cycle 時序仍待補。
5. Review System / Decoder / Hart 的介面、指令支援與整合測試；後續擴充其餘指令，再加入 cycle 與事件收集。

## 待決定
- 細部文件中的待決定項目（各附建議）。依需要的時間排序：
  - M1 前：isa.md ISA-2～ISA-7、config.md CFG-3 / CFG-5 與 CFG-4 其餘規則、platform.md PF-6（putchar 輸出）；CFG-1、CFG-2、ISA-1 與 stack 重疊檢查已定案（D019、D020、D022、D025）
  - M3 前：cache_and_bus.md CB-1～CB-10、metrics.md 初版、platform.md PF-8（`write` 的 buffer 要經 L1 的 debug read，否則會讀到舊值）
  - M5 前：platform.md PF-1b（mark 標記的 ecall 編號）、PF-3、PF-4（lock / barrier 寫法）
- 4 核時的畫面版面——M4 前決定。
- 各項目的負責人與預計完成日——分工會議後填入 PLAN §6.1。

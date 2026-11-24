# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。

**最後更新：** 2026-11-24
**目前里程碑：** M0 骨架（尚未開始）

## 目前狀態
- 已完成：專案計劃（`docs/PROJECT_PLAN.md`）、AI 協作規則（`CLAUDE.md`、`.claude/settings.json`）。
- 已定案：哈佛架構（IMEM/DMEM 分離）、L1/IMEM/DMEM 大小皆為 config 變數（D004、PLAN §2.4）。
- 程式碼：尚無。

## 進行中
- **待使用者確認的計劃修改**（已討論，尚未寫入 PLAN/DECISIONS）：
  - 使用者會拿 C 程式編譯成 RISC-V 來研究 → 改用 GCC 工具鏈（xPack `riscv-none-elf-gcc`）+ ELF 載入（pyelftools），推翻 D003、刪除自寫組譯器；ELF 載入從 M7 提前到 M1。
  - ISA 改為 RV32IMA（加 M extension），編譯參數 `-march=rv32ima -mabi=ilp32`，不開壓縮指令。
  - 修正 D004：IMEM/DMEM 實體分開，但在**同一位址空間的不重疊範圍**（例如 IMEM `0x0000_0000`、DMEM `0x8000_0000`，用 linker script 指定），符合 RISC-V 規格（類似 SweRV 的 ICCM/DCCM）。刪掉「與真實 RISC-V 不同」的錯誤說法。
  - 需要 bare-metal 執行環境：`crt0.S`（每核設定 stack、呼叫 `main(hartid)`）、結束機制（寫入特定位址或 ecall）、`-nostdlib`。
  - 尚未回答：使用者是自己用 GCC 編譯，還是從 godbolt 複製組語？

## 下一步
1. 建立 `.gitignore`（含 `results/`、`.venv/`、`__pycache__/`）。（`git init` 已完成）
2. 建立 `pyproject.toml`、`src/rvcoh/` 套件骨架、`tests/`、`python -m rvcoh --help`。
3. 撰寫 `docs/architecture.md` 初版（模組介面 + trace schema v1）。
4. 開始 M1：`isa/instructions.py` 指令表與 decoder。

## 已知問題 / 待決定
- FENCE 語意：在 in-order + blocking cache 下視為 no-op 是否足夠？（M4 前決定，記入 DECISIONS）
- 視覺化技術：暫定 Streamlit，M6 前再確認。

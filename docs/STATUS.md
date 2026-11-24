# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。

**最後更新：** 2026-11-24
**目前里程碑：** M0 骨架與工具鏈（尚未開始寫程式）

## 目前狀態
- 已完成：專案計劃、AI 協作規則、git repo（`main` 分支）。
- 已定案（見 DECISIONS D005–D010）：
  - 定位：大學生教學 demo，CHIP-8 風格，好讀 > 真實 > 速度
  - C 程式 → xPack `riscv-none-elf-gcc` → ELF，自寫精簡 ELF loader
  - RV32IMA；IMEM `0x0000_0000` / DMEM `0x8000_0000`，大小皆可設定；L1 大小可設定
  - MSI + MESI + MOESI；pygame UI 直接驅動模擬器
  - 註解英文、文件繁中
  - 研究內容 RQ1–RQ5 全部納入（D011，PLAN §1.4，里程碑 M7）
- 程式碼：尚無。

## 進行中
- （無）

## 下一步（M0）
1. 建立 `.gitignore`、`pyproject.toml`（pygame-ce、pyyaml；dev：pytest、ruff）、`rvcoh/` 與 `ui/` 空套件、`tests/`。
2. 使用者安裝 xPack GNU RISC-V Embedded GCC，確認 `riscv-none-elf-gcc --version` 可執行（需加入 PATH）。
3. 寫 `programs/runtime/`：`crt0.S`、`link.ld`（IMEM 0x0、DMEM 0x8000_0000）、`rvcoh.h`、`mini_lib.c`。
4. 寫 `tools/build_programs.py`，編一支最小 C 程式，用 objdump 確認段的位址。
5. 撰寫 `docs/architecture.md` 初版（類別關係、`step()` 流程、Event 欄位）。

## 待決定
- `ecall` 的呼叫編號（exit / putchar 用 Linux 慣例 93 / 64，還是自訂？）——M1 前決定。
- 4 核時的畫面版面——M4 前決定。

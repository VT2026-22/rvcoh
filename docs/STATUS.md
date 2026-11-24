# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時**覆寫**下面各節，不要往下累加。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準；這裡只記整體狀態與需要交接的細節。

**最後更新：** 2026-11-24
**目前里程碑：** M0 骨架與工具鏈（尚未開始寫程式）

## 目前狀態
- 已完成：專案計劃、AI 協作規則、GitHub private repo `jackson8994/rvcoh`（只允許 squash merge、合併後自動刪分支）。
- 已定案（見 DECISIONS D005–D014）：
  - 定位：大學生教學 demo，CHIP-8 風格，好讀 > 真實 > 速度
  - C 程式 → xPack `riscv-none-elf-gcc` → ELF，自寫精簡 ELF loader
  - RV32IMA；IMEM `0x0000_0000` / DMEM `0x8000_0000`，大小皆可設定；L1 大小可設定
  - MSI + MESI + MOESI；pygame UI 直接驅動模擬器
  - 註解英文、文件繁中
  - 研究內容 RQ1–RQ5 全部納入（D011，PLAN §1.4，里程碑 M7）
  - 多人協作流程（D012）：feature branch + PR + review + squash merge；PLAN §0 協作者名單、§6.1 進度追蹤表；`.gitattributes`、PR 模板已建立
  - Protocol 介面改為 `INVALID` + `on_cpu` / `on_fill` / `on_snoop` / `on_evict`，新增 `WriteBack` 交易（D013）
  - 計劃一致性修正：核心數 1–8、刪 seed、golden model 適用範圍、padding 補到 64 bytes（D014）
- 細部規格文件骨架已建立：`cache_and_bus`、`platform`、`isa`、`config`、`metrics`，各列出待決定項目與建議（追蹤表 M0.6–M0.8、M3.0、M3.5）。
- 程式碼：尚無。
- 分支：`docs/m0-detail-docs`（協作規則、協作者名單、細部文件骨架），已開 PR 等待 review。

## 進行中
- （無；見 PLAN §6.1 狀態為「進行中」的項目）

## 下一步（M0）
1. 邀請其他三位協作者加入 repo，並在 PLAN §0 填入 GitHub 帳號；由其中一位 review 並合併第一個 PR。
   - **`main` 分支保護尚未生效**：private repo 需要 GitHub Pro（403）。楊凱鈞取得 Pro（Student Developer Pack）後設定：合併需 PR + 1 位 review、管理員不可略過、禁止 force-push 與刪除。生效前大家自律遵守。
2. 建立 `.gitignore`、`pyproject.toml`（pygame-ce、pyyaml；dev：pytest、ruff）、`rvcoh/` 與 `ui/` 空套件、`tests/`（M0.1）。
3. 每位協作者安裝 xPack GNU RISC-V Embedded GCC，確認 `riscv-none-elf-gcc --version` 可執行（需加入 PATH）（M0.4）。
4. 寫 `programs/runtime/`：`crt0.S`、`link.ld`（IMEM 0x0、DMEM 0x8000_0000）、`rvcoh.h`、`mini_lib.c`（M0.2）。
5. 寫 `tools/build_programs.py`，編一支最小 C 程式，用 objdump 確認段的位址（M0.3）。
6. 撰寫 `docs/architecture.md` 初版（M0.5）——M1 起要分工，介面必須先講好。

## 待決定
- 細部文件中的待決定項目（各附建議）。依需要的時間排序：
  - M0.2 前：platform.md PF-1（ecall 編號）、PF-2（結束條件）、PF-7（資料擺放）
  - M1 前：isa.md ISA-1～ISA-7、config.md CFG-1～CFG-5、platform.md PF-6（putchar 輸出，影響 M2 版面）
  - M3 前：cache_and_bus.md CB-1～CB-10、metrics.md 初版
  - M5 前：platform.md PF-3、PF-4（lock / barrier 寫法）
- 4 核時的畫面版面——M4 前決定。
- 各項目的負責人與預計完成日——分工會議後填入 PLAN §6.1。

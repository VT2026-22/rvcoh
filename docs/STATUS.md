# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時覆寫各節，舊紀錄交給 git。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準。

**最後更新：** 2026-12-10
**目前里程碑：** M0、M1、M3 完成（M0、M1 在分支 `chore/m0-m3-cleanup`，待合併）；M2 只剩 M2.7（#38 送審中）；M4、M5 進行中。2026-12-08 合併 #23、#25～#34，2026-12-09 合併 #35、#36。

## 目前狀態
- #37 已合併追蹤表補登，#38 已合併 M2.7 啟動入口。#39 的基底是仍在審查的 #41（`chore/m0-m3-cleanup`）。
- `main` 已包含 #23（`ab03ca5`）與 #25（`523f78d`），設計依 DECISIONS D005～D062。
- 開發環境：`python -m venv .venv` → `pip install -e ".[dev]"`；驗證：`python -m pytest -q`、`python -m ruff check .`、`python -m ruff format --check .`。
- **M0 完成（本分支，待合併）**：M0.3 位址驗證、M0.5 architecture.md 對照實作；platform.md、isa.md 全部定案（D073、D074；ISA-5 不開 YAML 欄位）；Event 欄位移到 M4.8、不做 `build_programs.py`（D075）。
- **M1 完成（本分支，待合併）**：config、ELF loader、IMEM / DMEM、decoder、RV32IM + FENCE + ECALL Hart、System、CLI（#5，吳宗喬）；補 `test_config.py`、`isa_tests/rv32i`（37 條 RV32I 逐條檢查），`rvcoh/` 與相關測試的中文註解改為英文。headless 就是 `python -m rvcoh run`，匯出統計屬 M7.0。
- **已合併元件**：cache（#11）、可插拔替換策略（#15）、MSI（#12）、MissClassifier（#13）、Stats（#17）、抖動（#10）、Checker（#21）、SnoopBus 與 cache 接入（#20，隨 #19）。
- **目前模型**：預設 `Hart → L1 → SnoopBus → DMEM`；一次一筆、round-robin；System 每 cycle：bus 完成 → Hart 依 ID 推進 → bus 選中 → 可選 coherence 檢查，最後更新統計快照。
- **觀測接點**：第一次 L1 access 計 hit / miss / upgrade 與 miss 分類，重試不重複計數；bus fill / snoop invalidation 更新分類，實際 load / store 比對／更新影子記憶體；retire、exit、實際 bus 交易、排隊／交易等待時間均已統計。
- **Checker 開關**：`system.check_invariants=false` 不建立 Checker、不複製影子記憶體，但仍計 Stats / MissClassifier；逐 cycle 狀態、時序及統計與開啟時相同。
- **Hart 狀態機（M4.7，D062，#25）**：`Hart.state` = `IDLE` / `EXECUTE` / `WAIT_BUS` / `EXITED`，`tick()` 照 architecture.md §3.1 的表格前進，`exited` / `stalled` 由 `state` 推得。
- **golden model**：`use_cache=False` 改為功能式（D062）：每 cycle 每核 `step()` 一整條指令、直接 Bus 立即讀寫 DMEM、不計時間，不建立 cache 觀測元件；以 `debug_read()` 比較完整邏輯記憶體（含 dirty L1），two_harts / rv32im 的 registers、記憶體、exit code 與各核輸出皆一致，不要求 cycle 或跨核輸出順序相同。
- **執行邊界**：分段 `run()` / `step()` 可續跑，busy 快照不重複累加；一次量測對應一個 System，重新量測請建立新 System。初始資料隨 ELFImage 載入，直接改 DMEM 不會同步 Checker。
- 預設 protocol 暫為 MSI（D057）；PR #26 已可選 MESI，MOESI 選了會報「尚未實作」。two_harts 為 MSI L1 295 cycles、golden model 124 輪；hello_harts 為 312 cycles、159 輪。
- **workload 注意**：無鎖 `counter++` 緊迴圈在 MSI + round-robin 下可能不同 seed 仍同結果；共享存取間需留純運算且開抖動，才能呈現不同交錯（`test_race_jitter.py`）。golden 比對不使用這類 race 的最終值。

## 進行中與交接
- **M0.10 範圍縮減（楊凱鈞，草稿，D072、D076）**：研究問題改為模擬器驗證（正確性 VAL-1～VAL-7 分四層 + RQ1、RQ2、RQ5 趨勢驗證）；A 擴充、lock / barrier、S3、RQ3、RQ4 移到選做，M5 只剩 MOESI。D076 把 #40（張毓倫）的故障注入與隨機壓力測試納入為 VAL-6、VAL-7，並要求轉移表涵蓋率；新增 M7.8。分支 `docs/m0.10-scope-validation`，**一位 reviewer 同意即可合併**。
- **UI 已進 main**：`python -m ui` 單步／連續／後退／重設、Hart 格（暫存器、反組譯、C 原始碼，D065）與 L1 表格（D067）分開排版（D070），H / V 切換與 MISS / race 高亮（D068、D069）。#27～#34 在 GitHub 上沒有 review 紀錄，由謝旻晏直接合併。
- **已合併並補完追蹤表**：M1.5、M4.1、M4.3（#23）、M4.7（#25）、M5.3（#26）、M2.3、M6.8（#35、#36）。M4.4 的 BUS 面板已合併，依備註等 M4.8 `events.py` 完成才結案。#25、#26 在 GitHub 上也沒有 review 紀錄。
- **#23 的 review 意見（楊凱鈞，2026-12-07）後續修正**：(1) Hart 只檢查 `classifier` 就呼叫 `stats.record_access()`，兩者只給一個會出錯或計數不一致；(2) `Hart.reset()` 取消排隊中的請求後，`Stats.queued_at` 沒清，下次 miss 會拋 ValueError（M2.1 UI 重設鍵會碰到）；(3) 全部 exit 後再呼叫 `step()` 仍會超過 `max_cycles`，與 D061 / CFG-3 文字不一致。
- 新測試：`test_system_monitoring.py` 覆蓋計數、分類、Checker 故障注入、分段續跑與多 cycle 指令；`test_system_golden.py` 覆蓋不同 cache 大小／line size／assoc、抖動、Checker 開關與無 cache golden 比對。
- **M4.6 / M0.8 已進 main**：bus 的 c2c / upgrade latency 已由 SnoopBus 使用；config.md 依既有實作定案，不做 CFG-4 警告（D059）；不提供 max_cycles 的舊規則已由本地 D061 取代。
- **M0.3（PR #32）**：用 xPack GCC 15.2.0-1 加除錯資訊重編兩個情境與 RV32IM 測資，更新 GUIDE 與測試。
- **執行上限本地完成**（D061）：config `system.max_cycles` 預設 null / None 不設上限；正整數啟用 timeout。run / step 共用全域上限，恰好於上限全部 exit 正常結束，否則拋 TimeoutError；不是 deadlock 判定。函式不新增上限參數。
- 其餘：`ui/`、`programs/scenarios/` 若還有中文註解再整理（`rvcoh/` 已改完）。

## 下一步
1. 請協作者 review #41（M0、M1、M3 結案）與 #39（驗證範圍）。#41 合併後，將 #39 rebase 到 `main` 並更新 PR 基底。
2. M5.4 MOESI、M7.0 `run_headless` 與匯出統計。
3. 切換預設 protocol 時另增決策取代 D057，並讓依賴 MSI 時序的測試明確選 MSI。
4. 通知協作者確認各自的工具已載入 #29 合併的 `AGENTS.md`；之後合併前請在 GitHub 留 review 紀錄。

## 待決定
- issue #24 第 3 點：Hart 狀態表的測試要不要比照 D054 直接讀 architecture.md §3.1 表格（目前在測試 docstring 註明對應的列）；在 #25 review 時決定。
- 執行上限已定案並實作於 config（PF-2、CFG-3、D061）。
- D072 草稿（#39）待一位 reviewer 同意；S5 的旗標同步寫法在做 S5 時決定。
- M7.0 前：MET-8 的 ROI。
- M2、M4.4、M5、M6、M7 等尚無負責人的項目，由分工會議填 PLAN。

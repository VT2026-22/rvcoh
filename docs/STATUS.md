# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時覆寫各節，舊紀錄交給 git。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準。

**最後更新：** 2026-12-10
**目前里程碑：** M2 / M3 / M4 進行中。2026-12-08 合併 #27～#34：pygame UI（M2.1、M2.2、M2.4、M2.5、M2.6、M3.4）、AGENTS.md（M0.9）、情境 ELF 重編（M0.3 部分）；2026-12-09 合併 #35、#36（M2.3、M4.4、M6.8）。

## 目前狀態
- **M2**：M2.1～M2.6 的實作與 #37 追蹤表補登均已合併。#38 的 M2.7 啟動入口已 rebase 到 `main`，含情境選擇、C／ELF、YAML 和 GCC 設定。依 README §4 於 2026-12-10 完成原版手動驗證；本次另修正建置目錄、YAML 與偏好設定寫入失敗的處理。
- `main` 已包含 #23（`ab03ca5`）與 #25（`523f78d`），設計依 DECISIONS D005～D062。
- 開發環境：`python -m venv .venv` → `pip install -e ".[dev]"`；驗證：`python -m pytest -q`、`python -m ruff check .`、`python -m ruff format --check .`。
- **M0**：M0.1（#2）、M0.2 runtime（#4）、M0.4 README（#7）、M0.8 config 文件（#22，D059）完成；M0.3、M0.5 進行中，M0.6 / M0.7 未開始。
- **M1**（#5，吳宗喬）：config、ELF loader、IMEM / DMEM、decoder、RV32IM + FENCE + ECALL Hart、暫時性 Bus、System、CLI；其他待補見下節。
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
- **UI 已進 main**：`python -m ui` 單步／連續／後退／重設、Hart 格（暫存器、反組譯、C 原始碼，D065）與 L1 表格（D067）分開排版（D070），H / V 切換與 MISS / race 高亮（D068、D069）。#27～#34 在 GitHub 上沒有 review 紀錄，由謝旻晏直接合併。
- **已合併並補完追蹤表**：M1.5、M4.1、M4.3（#23）、M4.7（#25）、M5.3（#26）、M2.3、M6.8（#35、#36）。M4.4 的 BUS 面板已合併，依備註等 M4.8 `events.py` 完成才結案。#25、#26 在 GitHub 上也沒有 review 紀錄。
- **#23 的 review 意見（楊凱鈞，2026-12-07）後續修正**：(1) Hart 只檢查 `classifier` 就呼叫 `stats.record_access()`，兩者只給一個會出錯或計數不一致；(2) `Hart.reset()` 取消排隊中的請求後，`Stats.queued_at` 沒清，下次 miss 會拋 ValueError（M2.1 UI 重設鍵會碰到）；(3) 全部 exit 後再呼叫 `step()` 仍會超過 `max_cycles`，與 D061 / CFG-3 文字不一致。
- 新測試：`test_system_monitoring.py` 覆蓋計數、分類、Checker 故障注入、分段續跑與多 cycle 指令；`test_system_golden.py` 覆蓋不同 cache 大小／line size／assoc、抖動、Checker 開關與無 cache golden 比對。
- **M4.6 / M0.8 已進 main**：bus 的 c2c / upgrade latency 已由 SnoopBus 使用；config.md 依既有實作定案，不做 CFG-4 警告（D059）；不提供 max_cycles 的舊規則已由本地 D061 取代。
- **M0.3（PR #32）**：用 xPack GCC 15.2.0-1 加除錯資訊重編兩個情境與 RV32IM 測資，更新 GUIDE 與測試。
- **M1.5 EBREAK 本地補完**（ISA-6 / D060）：不分 UI / headless，一律拋含 Hart ID / PC 的 RuntimeError，PC 不前進、不 retire、不當正常 exit；原 UI 暫停提案以刪除線保留。功能／timed、cache / Checker 開關與 CLI 測試已補齊。
- **執行上限本地完成**（D061）：config `system.max_cycles` 預設 null / None 不設上限；正整數啟用 timeout。run / step 共用全域上限，恰好於上限全部 exit 正常結束，否則拋 TimeoutError；不是 deadlock 判定。函式不新增上限參數。
- 其餘：M0.5 Event 欄位、M1.1 `test_config.py` 其餘部分、M1.6 正式 headless；既有中文程式註解尚待整理。本次不擴充 atomic、Event 或 CSV 輸出。

## 下一步
1. #38 的啟動入口已合併，待補 M2.7 與 M2 里程碑。#40 已在本機 rebase，待在 Python 環境重跑 coherence 整合測試（含 16／32-byte line 與故障注入對照）後送審。
2. M5.4 MOESI、M1.6 正式 headless 與 M7.0 匯出統計。
3. 切換預設 protocol 時另增決策取代 D057，並讓依賴 MSI 時序的測試明確選 MSI。
4. 通知協作者確認各自的工具已載入 #29 合併的 `AGENTS.md`；之後合併前請在 GitHub 留 review 紀錄。

## 待決定
- ISA-5 的指令 cycle YAML 格式（M0.7）；ISA-6 已定案（D060）。
- issue #24 第 3 點：Hart 狀態表的測試要不要比照 D054 直接讀 architecture.md §3.1 表格（目前在測試 docstring 註明對應的列）；在 #25 review 時決定。
- 執行上限已定案並實作於 config（PF-2、CFG-3、D061）；正式 run_headless 介面仍待完成。
- M5 前：ISA-2～ISA-4、ISA-7（LR/SC、AMO）；PF-1b（mark ECALL 編號）、PF-3 / PF-4（lock / barrier）。
- M7.0 前：MET-8 的 ROI。
- M2、M4.4、M5、M6、M7 等尚無負責人的項目，由分工會議填 PLAN。

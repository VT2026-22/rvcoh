# 專案狀態

> AI 每次新對話必讀。保持 ≤ 60 行：每次更新時覆寫各節，舊紀錄交給 git。
> 誰在做哪個項目，以 [PROJECT_PLAN.md](PROJECT_PLAN.md) §6.1 追蹤表為準。

**最後更新：** 2026-12-10
**目前里程碑：** M0、M1、M3 已結案；M2 的 M2.7 已由 #38 合併，里程碑待補登；M4 進行中；M5.4 已由 #43 合併；M7 三個 RQ 與 VAL 通過表已合併，驗證報告由 #48 送審。

## 目前狀態
- #39 的驗證範圍調整已隨 #41 合併。#42 提供 `run_headless()`、CLI `--headless`、MET-6 CSV 與 ELF workload 參數覆寫。
- `main` 已包含 #23（`ab03ca5`）與 #25（`523f78d`），設計依 DECISIONS D005～D062。
- 開發環境：`python -m venv .venv` → `pip install -e ".[dev]"`；驗證：`python -m pytest -q`、`python -m ruff check .`、`python -m ruff format --check .`。
- **M0、M1 結案已合併（#41）**：platform 與 ISA 定案（D073、D074），Event 欄位移到 M4.8（D075），補 config 與 RV32I ELF 測試。
- **已合併元件**：cache（#11）、可插拔替換策略（#15）、MSI（#12）、MissClassifier（#13）、Stats（#17）、抖動（#10）、Checker（#21）、SnoopBus 與 cache 接入（#20，隨 #19）。
- **目前模型**：預設 `Hart → L1 → SnoopBus → DMEM`；一次一筆、round-robin；System 每 cycle：bus 完成 → Hart 依 ID 推進 → bus 選中 → 可選 coherence 檢查，最後更新統計快照。
- **觀測接點**：第一次 L1 access 計 hit / miss / upgrade 與 miss 分類，重試不重複計數；bus fill / snoop invalidation 更新分類，實際 load / store 比對／更新影子記憶體；retire、exit、實際 bus 交易、排隊／交易等待時間均已統計。
- **Checker 開關**：`system.check_invariants=false` 不建立 Checker、不複製影子記憶體，但仍計 Stats / MissClassifier；逐 cycle 狀態、時序及統計與開啟時相同。
- **Hart 狀態機（M4.7，D062，#25）**：`Hart.state` = `IDLE` / `EXECUTE` / `WAIT_BUS` / `EXITED`，`tick()` 照 architecture.md §3.1 的表格前進，`exited` / `stalled` 由 `state` 推得。
- **golden model**：`use_cache=False` 改為功能式（D062）：每 cycle 每核 `step()` 一整條指令、直接 Bus 立即讀寫 DMEM、不計時間，不建立 cache 觀測元件；以 `debug_read()` 比較完整邏輯記憶體（含 dirty L1），two_harts / rv32im 的 registers、記憶體、exit code 與各核輸出皆一致，不要求 cycle 或跨核輸出順序相同。
- **執行邊界**：分段 `run()` / `step()` 可續跑，busy 快照不重複累加；一次量測對應一個 System，重新量測請建立新 System。初始資料隨 ELFImage 載入，直接改 DMEM 不會同步 Checker。
- 預設 protocol 為 MSI（D057）；可選 MESI（#26）與 MOESI（#43）。#44 使用 #42 的 headless 批次執行與 CSV 匯出驗證 RQ1，掃描三種 protocol、16／32／64-byte line 與兩種計數器擺放。
- **workload 注意**：無鎖 `counter++` 緊迴圈在 MSI + round-robin 下可能不同 seed 仍同結果；共享存取間需留純運算且開抖動，才能呈現不同交錯（`test_race_jitter.py`）。golden 比對不使用這類 race 的最終值。

## 進行中與交接
- **M0.10 範圍縮減（D072、D076）**：主線包含 VAL-1～VAL-7 與 RQ1、RQ2、RQ5。#40 的故障注入與隨機壓力測試已合併，轉移表涵蓋率由 M7.8 補上。
- **M7 正確性驗證**：#47 已合併 VAL-1～VAL-5 的 810 筆掃描通過表。#49 新增 VAL-6 故障注入、VAL-7 四核心壓力測試與轉移表涵蓋率，並更新 #48 的驗證報告。
- **UI 已進 main**：`python -m ui` 單步／連續／後退／重設、Hart 格（暫存器、反組譯、C 原始碼，D065）與 L1 表格（D067）分開排版（D070），H / V 切換與 MISS / race 高亮（D068、D069）。#27～#34 在 GitHub 上沒有 review 紀錄，由謝旻晏直接合併。
- **已合併並補完追蹤表**：M1.5、M4.1、M4.3（#23）、M4.7（#25）、M5.3（#26）、M2.3、M6.8（#35、#36）。M4.4 的 BUS 面板已合併，依備註等 M4.8 `events.py` 完成才結案。#25、#26 在 GitHub 上也沒有 review 紀錄。
- **#23 的 review 意見（楊凱鈞，2026-12-07）後續修正**：(1) Hart 只檢查 `classifier` 就呼叫 `stats.record_access()`，兩者只給一個會出錯或計數不一致；(2) `Hart.reset()` 取消排隊中的請求後，`Stats.queued_at` 沒清，下次 miss 會拋 ValueError（M2.1 UI 重設鍵會碰到）；(3) 全部 exit 後再呼叫 `step()` 仍會超過 `max_cycles`，與 D061 / CFG-3 文字不一致。
- 新測試：`test_system_monitoring.py` 覆蓋計數、分類、Checker 故障注入、分段續跑與多 cycle 指令；`test_system_golden.py` 覆蓋不同 cache 大小／line size／assoc、抖動、Checker 開關與無 cache golden 比對。
- **M4.6 / M0.8 已進 main**：bus 的 c2c / upgrade latency 已由 SnoopBus 使用；config.md 依既有實作定案，不做 CFG-4 警告（D059）；不提供 max_cycles 的舊規則已由本地 D061 取代。
- **M0.3（PR #32）**：用 xPack GCC 15.2.0-1 加除錯資訊重編兩個情境與 RV32IM 測資，更新 GUIDE 與測試。
- **執行上限本地完成**（D061）：config `system.max_cycles` 預設 null / None 不設上限；正整數啟用 timeout。run / step 共用全域上限，恰好於上限全部 exit 正常結束，否則拋 TimeoutError；不是 deadlock 判定。函式不新增上限參數。
- 其餘：`ui/`、`programs/scenarios/` 若還有中文註解再整理（`rvcoh/` 已改完）。

## 下一步
1. #49 的針對性 pytest（11 通過）、Ruff 與完整 VAL runner 已通過，runner 結束碼為 0，待審查。#38 的 M2.7 與 M2 里程碑待補登。
2. 獨立審查 protocol 轉移表規格，並逐 cycle 手算短程式的時序。
3. M6 教學情境可沿用 `programs/workloads/` 的程式。
4. 切換預設 protocol 時另增決策取代 D057，並讓依賴 MSI 時序的測試明確選 MSI。
5. 通知協作者確認各自的工具已載入 #29 合併的 `AGENTS.md`；之後合併前請在 GitHub 留 review 紀錄。

## 待決定
- issue #24 第 3 點：Hart 狀態表的測試要不要比照 D054 直接讀 architecture.md §3.1 表格（目前在測試 docstring 註明對應的列）；在 #25 review 時決定。
- 執行上限已定案並實作於 config（PF-2、CFG-3、D061）。
- S5 旗標同步可沿用 `producer_consumer` workload 的一般 load / store（SC）。
- checker 是否加入「每條有效 cache line 都等於影子記憶體」的每 cycle 檢查（M7.8 發現的盲點，D079 第 6 點；要改 cache_and_bus.md §3.10）。目前只在 VAL-7 壓力測試中做，正確 protocol 下 0 次違反。
- M2、M4.4、M5、M6、M7 等尚無負責人的項目，由分工會議填 PLAN。

# Emulator 架構：Hart / Bus / Memory 的 cycle 模型

> **狀態：定案，與實作一致（M0.5）。** M4.1（D058）接上 L1 與 `SnoopBus`：預設資料路徑為 Hart → L1 → SnoopBus → DMEM；`use_cache=False` 是不計時間的功能式 golden model（Hart → 直接 Bus → DMEM，D062）。Hart 的時序是一個顯式狀態機（§3.1）。Event 欄位由 M4.8 實作 `events.py` 時寫進本文件（D075）。

## 1. 責任與資料流

```text
main：讀取 config 與 ELF
  ├─ Config / load_config() → Config
  ├─ ELFLoader.parse()      → ELFImage
  └─ System(config, image)
       ├─ IMEM（所有 Hart 共用）
       ├─ DMEM（所有 Hart 共用）
       ├─ L1 Cache 0 … N-1（use_cache=True，每核一份）
       ├─ SnoopBus（use_cache=True）或 Bus（use_cache=False，立即轉送至 DMEM）
       ├─ Stats、每核 MissClassifier、可選 Checker（有 cache 時的觀測元件）
       ├─ Console（各 Hart 獨立緩衝，保存完成行）
       └─ Hart 0 … N-1（各自 registers、PC、state、自己的 L1）
            ↑
       System.run(steps) → System.step()
                            ├─ cycle += 1
                            ├─ 有 cache：SnoopBus.complete → Hart.tick（依 ID）→ SnoopBus.select → Checker
                            └─ 無 cache：Hart.step（依 ID，每核一整條指令、不計時間）
```

- **main：** 解析 CLI、讀取檔案、建立 System 並呼叫 `run()`；只讀取狀態顯示結果與轉換 process exit code，不建立 memory / Hart、不安排指令執行。
- **ELFLoader / ELFImage：** 解析 entry、segments、binary、symbols，以及 `-g` 編譯時的 C 行號表（`debug_line.py`，D065）；`load_into()` 檢查目的位址、容量與 stack 預留空間，再載入與清零 BSS。詳見 [platform.md §6.1](platform.md#61-elf-loader-與目前-cli)。
- **System：** 持有 `config`、`image`、`imem`、`dmem`、`protocol`、`caches`、`bus`、`harts`、`use_cache` 與全域 `cycle`；不讀檔、不 print、不依賴 CLI / UI。建構時載入 ELF 一次並 reset 各 Hart，這些初始化不耗 cycle。
- **SnoopBus（M4.1，D058）：** `snoop_bus.py`，有 cache 時全系統一份。`enqueue(hart_id, address, op)` 放進該核的一格佇列（一核最多一筆），回傳 `BusRequest`（`bus_tx`、`supplier`、`write_back`、`selected_cycle`、`ready_cycle`、`done`）。`select(cycle)`（第 3 步）在匯流排空閒時從上次選中的核 + 1 起 round-robin 選一筆，依 [cache_and_bus.md](cache_and_bus.md) §3.7 一次完成：用當下狀態呼叫 `on_cpu` 決定交易（變成 hit 即報錯）、`allocate` 並寫回 dirty victim、算 `shared`、依核編號 `snoop`、檢查 §3.6、填資料、`on_fill`；忙碌 cycles 依 §3.4 加上一次抖動。`complete(cycle)`（第 1 步）到期時標記 `done`。違反 §3.6 或狀態升級報 `RuntimeError`。`debug_read_bytes()` 依 PF-8（D056）。
- **Bus（無 cache 的 golden model，D062）：** `bus.py`，只有 `read()` / `write()` / `debug_read_bytes()`，每次存取立即讀寫 DMEM：沒有佇列、延遲或抖動。`bus.latency_jitter`、`dmem.latency` 只對 SnoopBus 有效。
- **Console（D033）：** System 持有 `console` 並傳給所有 Hart；ECALL write 在 write-back 發布 bytes，Console 依 Hart 緩衝至換行，exit 發布尾段。`drain_lines()` 回傳並清除已完成的 `(hart_id, bytes)`，CLI 在 run 返回或拋錯後顯示 `[hart N]`，核心不直接 print。暫停保留半行，reset 丟棄本核半行；已完成輸出不回滾。
- **Hart 與 L1（M4.1）：** 有 L1 時，load / store 在基本 cycles 結束的那個 cycle 先檢查對齊與 DMEM 範圍，再呼叫 `l1.access()`：hit 當場完成；miss / upgrade 呼叫 `bus.enqueue()` 並進入 `WAIT_BUS`，交易 `done` 後在同一 cycle 重新存取一次（必定 hit，否則 `RuntimeError`），再寫回（cache_and_bus.md §3.3）。有 L1 時 `step()` 報錯（會繞過 L1）；沒有 L1 時 `tick()` 遇到 load / store 報錯（D062）。ECALL write 一律呼叫 `bus.debug_read_bytes()`。
- **Hart：** cache 模式的 System 使用 `tick(cycle)`，每核同時最多一條指令；`state`（§3.1）加上 `pending_result`、`remaining_cycles`、`pending_request` 就是這條指令的完整執行狀態，指令完成才 write-back。golden model 使用無時序的 `step()`（五階段一次做完）；有 timed instruction 未完成時禁止呼叫 `step()`。詳見 [isa.md §1.2](isa.md#12-hart-目前實作範圍)。
- **ALU：** `alu.py` 提供 RV32 整數與 M 乘除法的純運算，Hart 取得 operand 後呼叫，結果仍等到 write-back 才截斷為 32 bits。FENCE 在目前 blocking / in-order 模型為 no-op，但仍消耗自己的基本 cycles；atomic 未加入。
- **Hart 控制流程（D062，取代 D030）：** `tick()` 依 `state` 用 `if` 分支處理，一個分支對應 §3.1 表格的一或兩列；不使用 generator。
- **Memory：** IMEM / DMEM 只有同步的 `read()` / `write()`，本身不計時；DMEM 的 `latency` 由 SnoopBus 算進交易的忙碌 cycles（cache_and_bus.md §3.4）。
- **Stats（M3.2，M4.1 已接入，不是硬體）：** `System.stats` 全系統一份。Hart 第一次存取 L1 時計 hit / miss / upgrade、入列時間；System 在指令成功 write-back 後記 retire / exit；SnoopBus 記選中、實際交易、snoop 回應與完成時間。每次 `step()` 結尾更新 cycle 與 bus busy 快照，分段 `run()` 不重複累加。詳見 [metrics.md §4](metrics.md#4-system-整合與讀取統計)。
- **MissClassifier（M3.3，M4.1 已接入，不是硬體）：** `System.classifiers` 每核一份，依 [cache_and_bus.md](cache_and_bus.md) §3.9 把 miss 分成 coherence / cold / capacity / conflict。Hart 第一次 L1 access 呼叫 `record_access(address, is_miss)`（hit / upgrade 也更新 shadow LRU），miss 重試不再呼叫；SnoopBus 呼叫 `record_fill(address)`、`record_invalidate(address)`（只有 snoop 使有效 line 變 `INVALID`，evict 不算）。影子 cache 為全關聯 LRU、只存 line 位址，不跟著 invalidate。不改 cache 狀態或時序。
- **Checker（M4.3，已接入，不是硬體）：** `System.checker` 在有 cache 且 `system.check_invariants=true` 時才建立，否則為 `None`。建立時複製 ELF 載入後的 DMEM 為 byte 影子記憶體。Hart 真正 hit 時（含 miss 後的重試），store 呼叫 `record_store()`、load 呼叫 `check_load()`（sign extension 前）；匯流排選中後，每 cycle 呼叫 `check_states()`。違規拋 `CoherenceViolation`，不回滾既有狀態。關閉不建立影子記憶體、不呼叫檢查，不影響統計、cache 狀態與時序。
- **Cache（M3.1，M4.1 起接入 Hart / SnoopBus）：** `cache.py` 的 `Cache(config.l1d, protocol)` 是每核一份的 L1 D-cache 元件，依 [cache_and_bus.md](cache_and_bus.md) §2、§3.7、§3.8 實作 set / way、真正的 LRU、write-back + write-allocate。只透過 protocol 的 `INVALID`、`on_cpu`、`on_snoop`、`on_evict` 得知狀態意義，不寫死狀態名稱，也不直接存取 DMEM。
  - Hart 端：`access(address, op, size, value)` 回傳 `AccessResult`（`HIT` 當場改狀態、讀寫資料、設為 MRU；`UPGRADE` / `MISS` 不改任何東西，只回傳要排隊的 `bus_tx`）。單次存取不得跨越 line（跨越即 `ValueError`）。參數在改動任何狀態、資料或 LRU 前先檢查：`op` 只能是 `"read"` / `"write"`、`size` 必須是正整數、`write` 必須帶整數 `value`；不合法就報錯，cache 保持原狀。
  - 匯流排端（請求方）：`allocate(address)` 回傳 `(way, Eviction | None)`——line 在就沿用原 way；否則挑編號最小的 `INVALID` way，沒有才挑 LRU，有效 victim 先設為 `INVALID` 並回傳（`write_back` 來自 `on_evict`）。`fill(address, way, state, data)` 寫入 tag / 狀態並設為 MRU；`data=None` 表示不帶資料的交易（`BusUpgr`），line 必須已在。`line_data()` 取 line 內容。
  - 匯流排端（其他 cache）：`snoop(address, bus_tx)` 呼叫 `on_snoop` 改狀態，回傳 `SnoopReply`（供應時附 line 內容），不更新 LRU。`state_of()` / `find_way()` 供匯流排算 `shared`。
  - `debug_read()` 不改 LRU、狀態或資料；line 不在時回傳 `None`，由呼叫端決定去哪裡讀（PF-8）。
- **反組譯：** CLI `disasm` 直接使用 ELFImage 與 `decoder.disassemble()`，不建立 System。

## 2. System 公開介面

| 介面 | 目前行為 |
|---|---|
| `System(config, image, *, use_cache=True)` | 接收已建立的 Config 與 ELFImage，建立共享 memory、檢查 stack、載入；`use_cache=True` 時依 `system.protocol` 建立 protocol、每核一個 L1 與 SnoopBus（MSI、MESI、MOESI），否則用直接 Bus（golden model）；再 reset 所有 Hart。 |
| `cycle` | 全域 cycle，初值為 0；元件不維護各自獨立的時鐘。 |
| `step() -> None` | 推進 1 cycle。有 cache：匯流排完成 → 依 Hart ID 推進每核 → 匯流排選中 → 可選 Checker（cache_and_bus.md §3.1；Event 尚未接上），結尾更新 Stats 快照。無 cache：依 Hart ID 呼叫每核的 `step()`，各完成一整條指令，此時 cycle 只代表「第幾輪」（D062）。每核最多完成一條指令。未設上限時，直接呼叫即使全部 exit 仍推進時間；達 `system.max_cycles` 後不再前進（D061）。 |
| `stats` / `classifiers` / `checker` | 有 cache 時為統計、每核分類器、可選檢查器；無 cache 時分別為 `None`、`[]`、`None`，保留獨立 golden model 路徑。 |
| `debug_read(address, size) -> int` | 依 PF-8（D056）讀出程式此刻看到的值：dirty 的 L1 副本優先於 DMEM。不改任何狀態，給 UI、測試、golden model。 |
| `run(steps: int) -> int` | 最多執行指定額外 cycles，所有 Hart exit 即提前停止，回傳本次實際推進 cycles。0 不執行，負值報 ValueError；分段步數不重置 config 的全域 max_cycles。 |
| `run_to_end() -> None` | 一直執行到所有 Hart exit；達到 `system.max_cycles` 時**不拋錯**、直接停止，結果記為未完成（MET-9、D078）。給 headless 執行與實驗用；沒有設定上限時，不會 exit 的程式會一直跑。 |
| `run_headless(config, image) -> System`（模組函式） | 建立有 L1 的 System、呼叫 `run_to_end()` 後回傳；統計從 `system.stats` 讀（PLAN §2.7）。 |
| `finished` | 所有 Hart 都 exit 時為 True。 |
| `failed` | 任一已 exit Hart 的 code 非 0 時為 True，不要求全部已結束。 |

再次呼叫 `run()` 會接續現有狀態，不清 memory、不 reset；已全部結束時回傳 0。
非零結束碼不會阻止其他 Hart 繼續執行。一般執行錯誤直接向呼叫端拋出，停止本 cycle 後續 Hart；cycle 已前進，先前完成的 memory / Hart 變化不回滾。
EBREAK 依 ISA-6 / D060 在 execute 立即拋 `RuntimeError`（含 Hart ID / PC）；不區分 UI / headless，不前進 PC、不 retire、不設定正常 exit。它是 breakpoint 中止，不等同於 `System.failed` 所表示的非零 exit code。
所有 Hart 都在 `WAIT_BUS` 時，System 仍推進匯流排。本次 steps 用完且未達全域上限可續跑；`system.max_cycles` 預設 `None` 不設上限，指定正整數後，達上限而仍有 Hart 未 exit 則拋 `TimeoutError`，不是 deadlock 判定（D061）。上限由 `step()` 統一檢查，恰於最後允許的 cycle 全部 exit 不報錯，之後再呼叫 `step()` 也停在該 cycle、不前進；未完成則在更新 Stats 後報錯，不多跑一個 cycle，保留在途交易與狀態。既有指令例外不被 timeout 覆蓋。

```python
config = load_config(config_path)
image = ELFLoader.from_file(elf_path).parse()
system = System(config, image)
cycles = system.run(256)
```

## 3. 時序與資料可見性

- `config.py` 的 `INSTRUCTION_CYCLES` 按已支援的 mnemonic 各自設為 1；每個 Hart 複製成 `instruction_cycles`。不提供 YAML 欄位（isa.md ISA-5，D074），要驗證時序時在 Python 中調整各指令值。
- 基本耗時為正整數 C：cycle t 開始 fetch / decode / execute 並保存結果，在 t + C − 1 完成基本執行；期間 PC / registers 不提前更新。IMEM / Decode 無獨立延遲，不模擬 pipeline。
- 非 memory 指令在基本執行完成時 write-back。Load / Store 在該 cycle 存取 L1：hit 含在基本 cycles 內；miss / upgrade 為 C + 排隊等待 + 匯流排忙碌 cycles（[cache_and_bus.md](cache_and_bus.md) §3.2～§3.4）。
- ECALL write 為執行環境服務：execute 以無時序 debug read 取得 buffer bytes 快照（PF-8，D056），write-back 才輸出並回傳長度；不送 Bus request，不額外 stall；程式本身的 load / store 不受影響。
- 匯流排 `complete()` 標記 `done` 的同一個 cycle，Hart 就重新存取 L1 並寫回；該 Hart 下一個 cycle 才開始下一條指令。
- 例：C=1、`dmem.latency`=3，cycle 1 load miss 並被選中，cycles 2–3 等待，cycle 4 完成與寫回，cycle 5 開始下一條指令。
- 存取 L1 前檢查 alignment / DMEM 範圍；錯誤包含 Hart / PC / address，不入列、不寫回，Hart 停在 `EXECUTE`（下次 tick 會再試一次）。Hart reset 會清空未完成指令、回到 `IDLE`；不清 memory、不重設 System 時鐘。在 `WAIT_BUS` 時呼叫 `reset()` 拋 `RuntimeError`、不改任何狀態（D081）；要從頭開始請建立新的 System。執行錯誤原樣往外拋，不回滾。
- 無 cache 的 golden model 不計時間：每個 cycle 每核用 `step()` 跑完一整條指令，load / store 立即讀寫 DMEM。它只用來比對最終記憶體、registers、exit code 與各核輸出（PLAN §7），cycle 數沒有時間意義（D062）。

### 3.1 Hart 狀態機（D062）

`Hart.state` 只有下列四個值，外部（UI、測試）直接讀它就知道指令在哪個階段：

| 狀態 | 意義 | 一併查看的欄位 |
|---|---|---|
| `IDLE` | 沒有指令在執行，下一次 tick 會 fetch 新指令 | — |
| `EXECUTE` | 正在數指令的基本 cycles | `pending_result`、`remaining_cycles`（含本 cycle） |
| `WAIT_BUS` | L1 miss / upgrade，等匯流排（`stalled` 為 True） | `pending_result`、`pending_request` |
| `EXITED` | ECALL exit 已寫回，不再執行（`exited` 為 True） | `exit_code` |

`tick(cycle)` 每個 cycle 照下表前進一次。表中「同一個 tick」表示 IDLE 做完後立刻接著做 EXECUTE，所以 1-cycle 指令在第一次 tick 就完成，C-cycle 指令在第 C 次 tick 完成。

| 目前狀態 | 條件 | 動作 | 下一個狀態 |
|---|---|---|---|
| IDLE | — | fetch → decode → execute，`remaining_cycles = C`，同一個 tick 接著做 EXECUTE | EXECUTE |
| EXECUTE | `remaining_cycles > 1` | `remaining_cycles -= 1` | EXECUTE |
| EXECUTE | 最後一個 cycle，不是 load / store | write-back | IDLE（ECALL exit 時 EXITED） |
| EXECUTE | 最後一個 cycle，L1 HIT | 讀寫 L1、write-back | IDLE |
| EXECUTE | 最後一個 cycle，L1 MISS / UPGRADE | `bus.enqueue()` | WAIT_BUS |
| WAIT_BUS | request 還沒 `done` | 無 | WAIT_BUS |
| WAIT_BUS | request `done` | 再存取 L1（必定 HIT）、write-back | IDLE |
| EXITED | — | 無 | EXITED |

`tests/unit/test_timing.py` 的每個測試在 docstring 註明它涵蓋的列。

## 4. 後續範圍

- 尚無通用 Event / event queue 或 System reset / replay；Event 欄位與 `events.py` 屬 M4.8（D075）。UI 的「後退一步」是建立新的 System 再重跑到 cycle − 1（D006），不需要 System reset。`Stats`、`MissClassifier`、`Checker` 已完成 System 整合（M4.1 第三部分）。一次量測對應一個 System；需要重新開始完整量測時，建立新的 System，不以單核 `Hart.reset()` 重設整體統計。
- 原先「一次一筆＋round-robin」的後續目標已由 #20 的 `SnoopBus` 實作；`Bus` 只剩 golden model 的直接存取（D062）。CB-1～CB-10 見 [cache_and_bus.md](cache_and_bus.md) §3（D034～D042），cache 模式的 `System.step()` 已依 §3.1 更新順序。
- 元件測試：`tests/unit/test_miss_classifier.py`、`tests/unit/test_checker.py`、`tests/unit/test_cache.py`、`tests/unit/test_bus.py`、`tests/unit/test_snoop_bus.py`、`tests/unit/test_config.py`。
- 整合與時序測試：`tests/unit/test_system_cache.py`、`tests/unit/test_timing.py`、`tests/unit/test_system.py`、`tests/integration/test_race_jitter.py`、`tests/integration/test_elf_program.py`、`tests/unit/test_cli.py`.
- 觀測元件整合：`tests/integration/test_system_monitoring.py` 驗證計數、分類、Checker 接點與暫停續跑；`test_system_golden.py` 逐 cycle 比較 Checker 開／關的狀態、時序與統計，並對 two_harts / rv32im 比較有 cache 與 golden model 的完整邏輯記憶體、registers、exit code 與各核輸出。不要求兩種模型的 cycle 或跨核輸出順序相同，也不拿 data race 的最終值作 golden 比對。

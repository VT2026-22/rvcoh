# 設計決策紀錄

> 只追加，不修改舊條目。要推翻某條決定時，新增一條並寫「取代 D00X」。
> 格式：編號、日期、決定、理由、考慮過的替代方案。

## D001 — 2026-11-24 — 模擬器與視覺化以 trace 檔解耦
- **決定：** 模擬器輸出 JSONL trace + CSV 統計，視覺化只讀檔案。
- **理由：** UI 技術可替換；trace 可重播、可做差異比對；測試模擬器不需要 UI。
- **替代方案：** UI 直接驅動模擬器即時執行（互動性高，但耦合重、難測試）。

## D002 — 2026-11-24 — 主線採 in-order 核心 + blocking cache + atomic bus
- **決定：** 不模擬 store buffer 與 OoO，記憶體模型為 sequential consistency。
- **理由：** 專注在 L1 coherence protocol 本身；正確性容易用 invariant 驗證。
- **替代方案：** 加 store buffer 研究 TSO/RVWMO（列為延伸 M7）。

## D003 — 2026-11-24 — 自寫組譯器，不依賴 GCC toolchain
- **決定：** 實作 RV32IA 子集的組譯器；ELF 載入列為延伸。
- **理由：** Windows 環境安裝 riscv-gcc 麻煩；實驗程式小，手寫組語能精確控制資料擺放（false sharing 實驗需要）。
- **替代方案：** riscv64-unknown-elf-gcc 編譯 C 再用 pyelftools 載入。

## D004 — 2026-11-24 — 哈佛架構：IMEM 與 DMEM 分開；L1/IMEM/DMEM 大小皆為變數
- **決定：** 指令記憶體（IMEM）與資料記憶體（DMEM = main memory）為兩個獨立位址空間，都從 0x0 開始，大小各自由 config 設定。IMEM 唯讀、所有核心共用、fetch 不經 cache 也不上匯流排；只有 DMEM 的存取經過 L1 D-cache 並參與 coherence。L1 容量、line size、associativity 也都由 config 設定。
- **理由：** 使用者需求。另外指令 fetch 不上匯流排，coherence 統計只反映資料存取，實驗結果比較乾淨；L1 容量可變才能做 RQ5（容量 vs. coherence miss）。
- **影響：** 不支援 self-modifying code；`.text` 內不能放資料常數（一律放 `.data`）；不需要 I-cache。
- **替代方案：** 統一位址空間（von Neumann）+ I-cache/D-cache 分離——較接近真實 RISC-V 系統，但會引入 I-cache 與 fence.i 問題，超出本研究重點。

## D005 — 2026-11-24 — 專案定位改為大學生教學 demo；好讀 > 真實 > 速度
- **決定：** 以 CHIP-8 模擬器的程式風格為範本（直白 class、`if/elif` 解碼、單檔可讀），但功能複雜一級。研究問題改為教學情境 S1–S6。刪除 miss 細分類（4C）、directory protocol、精確時序等「求真實」的項目。
- **理由：** 使用者需求：程式碼要讓大學生看得懂。
- **影響：** 三個 protocol 各自獨立、互不繼承（接受重複）；檔案 ≤ 400 行、函式 ≤ 40 行；視覺化從最後提前到 M2。

## D006 — 2026-11-24 — 取代 D001：UI 直接驅動模擬器，不用 trace 檔
- **決定：** pygame UI 在同一個行程裡呼叫 `System.step()/reset()`，讀取狀態與本 cycle 的 `Event` 清單來畫面；不產生 JSONL trace。「後退一步」= 重設後重跑到 cycle−1。
- **理由：** 少一層檔案格式與 schema，學生比較容易看懂資料怎麼流到畫面；程式都很短，重跑成本低。
- **仍保留的解耦：** `rvcoh/` 不 import `ui/` 或 pygame，可用 `--headless` 單獨測試。
- **替代方案：** trace 檔回放（D001）——解耦更徹底，但多一套 schema 要維護與講解。

## D007 — 2026-11-24 — 取代 D003：C 程式用 GCC 編成 ELF，自寫精簡 ELF loader
- **決定：** 使用 xPack `riscv-none-elf-gcc`，參數 `-march=rv32ima -mabi=ilp32 -O1 -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax`。自寫 ELF32 loader（只處理 PT_LOAD 段與符號表），不用 pyelftools。編好的 `.elf` commit 進 repo。不再自寫組譯器。
- **理由：** 使用者要拿 C 程式來 demo。自寫 loader 約 100 行，本身就是教材，且少一個依賴；符號表讓 UI 能用 C 變數名標示 cache line。commit `.elf` 讓沒裝工具鏈的學生也能跑。
- **替代方案：** 自寫組譯器 + 手寫組語（D003）；pyelftools（功能多但對學生是黑盒）。

## D008 — 2026-11-24 — 修正 D004：IMEM/DMEM 放在同一位址空間的不重疊範圍
- **決定：** IMEM 在 `0x0000_0000`、DMEM 在 `0x8000_0000`，實體分開、大小各自可設定。
- **理由：** D004 讓兩者都從 0x0 開始（兩個獨立位址空間），這不符合 RISC-V 規格，GCC linker 也會因位址重疊報錯。改為不重疊範圍後是合法的 RISC-V 系統（類似嵌入式核心的 ICCM/DCCM）。**更正：** D004「與真實 RISC-V 不同」的說法不正確——規格只要求統一位址空間，不要求實體上共用記憶體。

## D009 — 2026-11-24 — ISA 為 RV32IMA；開機由模擬器設定暫存器
- **決定：** 支援完整 RV32I 使用者層指令 + M + A；不支援 C extension、CSR。FENCE 視為 no-op（in-order + blocking cache 下已是循序一致）。reset 時模擬器直接設定 `pc=_start`、`a0=hartid`、`sp=各核 stack 頂`。`ecall` 提供 exit 與 putchar。
- **理由：** GCC 可能產生任何 RV32I 指令，不能只做子集；M 避免乘除法變成軟體函式呼叫；不用 CSR 讓 crt0 只有幾行。

## D010 — 2026-11-24 — 視覺化用 pygame（pygame-ce）
- **決定：** 桌面視窗、game loop，鍵盤控制 step / run / back / reset。
- **理由：** 與 CHIP-8 範本一致，主迴圈好講解；可自由畫色塊與高亮，投影 demo 效果好。
- **替代方案：** tkinter（元件現成但畫面陽春）、Streamlit（重新執行模型不適合逐 cycle 步進）。

## D011 — 2026-11-24 — 補充 D005：恢復研究內容 RQ1–RQ5
- **決定：** 專案同時是教學 demo 與研究。RQ1（false sharing）、RQ2（protocol 比較）、RQ3（lock 寫法）、RQ4（核心數 1–8）、RQ5（L1 容量 → miss 組成）都納入主線（M7）。恢復 miss 分類 cold/capacity/conflict/coherence，用同容量全關聯 LRU 影子 cache 區分 capacity 與 conflict。reset 時另設 `a1 = num_cores`。
- **理由：** 使用者要求計劃保有研究內容。教學情境與 RQ 共用 C 程式，額外成本主要是 headless 執行與實驗腳本。
- **影響：** 新增 `experiments/`、`results/`（gitignore）、`docs/report/`、`rvcoh/miss_classifier.py`；matplotlib 為實驗依賴（模擬器本體仍不依賴）。時序模型維持簡化，研究結論以相對比較為主。

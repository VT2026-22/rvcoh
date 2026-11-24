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

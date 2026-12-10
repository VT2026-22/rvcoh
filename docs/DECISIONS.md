# 設計決策紀錄

> 只追加，不修改舊條目。要推翻某條決定時，新增一條並寫「取代 D00X」。
> 格式：編號、日期、決定、理由、考慮過的替代方案；D012 起加「提出者」。
> 多人同時追加撞號時，後合併的人改用下一個編號。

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

## D012 — 2026-11-24 — 多人協作流程：feature branch + PR + squash merge；計劃內建進度追蹤表
- **提出者：** JacksonYang
- **決定：** `main` 只透過 PR 合併，需至少一位其他協作者 review，以 squash merge 合併。分支命名 `<類型>/<項目編號>-<簡述>`。工作拆成 PROJECT_PLAN §6.1 的追蹤表項目（含狀態、負責人、協作者、預計/實際完成日、PR），開工時認領、完成時在同一個 PR 內填表。`.gitattributes` 統一 LF、`.elf` 視為二進位；`.github/pull_request_template.md` 的檢查清單包含「已填追蹤表」。
- **理由：** 專案將多人協作。squash merge 讓 `main` 一個 PR 一個 commit，歷史好讀、好回溯；追蹤表放在計劃裡，所有人（含 AI）讀同一份，不需另開工具；在完成的 PR 內填表，讓「完成」與「有紀錄」綁在一起。
- **替代方案：** GitHub Projects / Issues 追蹤（功能多，但 AI 讀不到、資訊分散兩處）；merge commit（保留細節但歷史雜亂）；直接推 `main`（人少時快，但多人時容易互相覆蓋）。

## D013 — 2026-11-24 — 修正 PLAN §2.2：protocol 介面改為 INVALID + on_cpu / on_fill / on_snoop / on_evict
- **提出者：** JacksonYang
- **決定：** 每個 protocol class 提供常數 `INVALID` 與四個方法：`on_cpu(state, op)` 回傳 hit 後的新狀態或需要的 bus 交易；`on_fill(bus_tx, shared)` 在自己的交易完成時決定 line 的新狀態；`on_snoop(state, bus_tx)` 回傳 (新狀態, 是否供應資料, 是否寫回)；`on_evict(state)` 回傳被 evict 時是否要寫回。匯流排交易新增 `WriteBack`（佔用匯流排、不被 snoop）。`shared` 由匯流排依 snoop 前其他 cache 的狀態是否為 `INVALID` 算出。
- **理由：** 原本兩個方法的介面寫不出 MESI/MOESI：(1) MESI 讀 miss 後是 E 還是 S，要等 snoop 結果才知道，`on_cpu` 發出請求當下無法決定；(2) evict 時要不要寫回取決於狀態（M、O 要，E 不用），而 `cache.py` 不得寫死狀態名稱，必須由 protocol 回答；(3) 原交易清單沒有 evict 寫回。
- **影響：** `docs/protocols/<p>.md` 的表格分四段（CPU 事件、fill、snoop、evict）；`cache.py` 只用 `INVALID` 判斷有效與否與挑選空 way。
- **替代方案：** `on_cpu` 回傳「暫定狀態」再由 bus 修正（狀態被兩處修改，難讀）；`cache.py` 用 `state in ("M", "O")` 判斷 dirty（違反「cache 不寫死狀態名稱」規則）；另設 `is_dirty(state)`（與 `on_evict` 等價，但名稱不像事件，四個方法的對稱性較差）。

## D014 — 2026-11-24 — 計劃一致性修正：核心數、seed、golden model 適用範圍、padding
- **提出者：** JacksonYang
- **決定：** (1) ~~核心數統一為 1–8，UI 最多顯示 4 核。~~ **此項由 D021 取代。** (2) 刪除「固定 seed」：模擬器無亂數；workload 需要亂數資料時在 C 內用固定種子的 LCG。(3) Golden model 比對只適用於最終結果與執行交錯無關的程式，其餘只靠 invariant checker。(4) RQ1/S2 的 padding 一律補到 64 bytes，同一支 ELF 適用 16/32/64 bytes 的 line size。
- **理由：** (1)(2) 是 PLAN 前後矛盾或指涉不存在的東西；(3) 關掉 cache 後時序改變、交錯不同，有 lock 競爭的程式最終結果本來就可能不同，硬比會誤報；(4) padding 大小在編譯時決定，補到最大 line size 可避免為每種 line size 重編，代價只是小 line size 時浪費一點空間。
- **替代方案：** (4) 每種 line size 各編一支 ELF（padding 剛好等於 line size，較精準，但 build 與實驗腳本變複雜）。

## D015 — 2026-11-24 — `main` 暫不設分支保護，靠協作者自律
- **提出者：** 楊凱鈞
- **決定：** repo 維持 private，`main` 不設 GitHub 分支保護。D012 的流程（只透過 PR 合併、至少一位其他協作者 review、squash merge、禁止 force-push `main`）照常適用，但由大家自律遵守，GitHub 不會強制。
- **理由：** private repo 的分支保護需要 GitHub Pro，目前暫時無法申請。
- **風險與對策：** 有人不小心直接 push 到 `main`，或自己合併自己的 PR。對策：開工前一律先 `git status` 確認分支（CLAUDE.md 已規定）；發現誤推 → 不要 force-push 回復，改開 PR 補 review。之後取得 Pro 或 repo 改為 public 時，新增一條取代本條並開啟分支保護。
- **替代方案：** 改成 public repo（免費即可使用分支保護，但專案內容公開）；改用 organization（免費方案的 private repo 同樣不能用分支保護，無法解決問題）。

## D016 — 2026-11-24 — Python ≥ 3.10；ruff 規則與行寬
- **提出者：** 楊凱鈞
- **決定：** `requires-python = ">=3.10"`。ruff 啟用 `E`、`W`、`F`、`I`、`B`、`UP`，行寬 100；formatter 不處理 `*.md`（文件中的程式片段是手動對齊的示意碼）。套件採扁平結構（`rvcoh/`、`ui/` 在 repo 根目錄），開發時用 `pip install -e ".[dev]"`。
- **理由：** 3.10 起才有 `match`，CLAUDE.md 允許解碼/protocol 用 `match`；3.10 已夠舊，協作者電腦上的 Python 都能滿足。行寬 100 讓 `if/elif` 解碼分支與表格式註解不必硬折行，仍在一般螢幕可並排兩欄。
- **替代方案：** ≥ 3.12（新語法較多，但可能有人電腦上的 Python 較舊）；`src/` 結構（避免本機資料夾遮蔽已安裝套件，但對學生多一層目錄、不直覺）。

## D017 — 2026-11-26 — ecall 採 Linux RISC-V 慣例（platform.md PF-1）
- **提出者：** 楊凱鈞
- **決定：** `a7=93` `exit(code)`、`a7=64` `write(fd, buf, len)`，參數放 `a0`～`a2`、結果放回 `a0`。C 程式透過 `rvcoh.h` 的 `hart_exit()`、`sys_write()`、`putchar()` 使用。Linux 沒有的標記呼叫（lock 延遲用）另訂編號（PF-1b，M5.2 前）。
- **理由：** 與其他 RISC-V 模擬器、教材（spike/pk、newlib 的 syscall 編號）一致，學生在別處看過的知識可以直接套用；`write` 一次輸出整段字串，`print_str` 不必逐字元 ecall。
- **代價：** (1) `write` 要傳 buffer 位址，模擬器必須從記憶體讀 buffer，而最新值可能在某個 L1 的 dirty line 裡——讀法另開 PF-8 決定。(2) 標記呼叫沒有 Linux 編號，需自訂（PF-1b）。(3) `putchar` 要先把字元存進記憶體再 `write`，反組譯比單一暫存器參數多幾行。
- **替代方案：** 自訂小編號（`a7` = 0 exit、1 putchar、2/3 mark，platform.md 原建議）：`putchar` 只用暫存器傳字元、沒有讀 buffer 的問題，但與外界慣例不同。

## D018 — 2026-11-26 — 結束條件、stack 擺放、資料擺放定案（platform.md PF-2、PF-5、PF-7）
- **提出者：** 楊凱鈞
- **決定：** 採 platform.md 原建議。(PF-2) 每核各自 exit，全部 exit 才結束；exit 後的 L1 仍回應 snoop；結束碼非 0 → headless 回報失敗；超過 `max_cycles` 視為 deadlock。(PF-5) hart *i* 的 stack 頂端 = DMEM 結尾 − *i* × `stack_size`，`sp` 由模擬器在 reset 時設定，stack 存取照常經 L1、計入統計。(PF-7) `rvcoh.h` 提供 `RVCOH_PAD`（64）與 `RVCOH_ALIGNED`；同一條 line 的變數包進 `struct`，要分開的各自對齊。另外：`.bss` 由 ELF loader 清零，`crt0` 不清。
- **理由：** (PF-2) 任一核 exit 就全停，會截斷還在工作的核心，RQ4 的總 cycle 數也失真。(PF-5) `sp` 由模擬器設定，stack 大小只存在 config 一處，`crt0` 維持幾行、不必用 hartid 做乘法。(PF-7) 不依賴 linker 的擺放順序，情境現象穩定。(`.bss`) 所有 hart 同時執行 `crt0`，由 `crt0` 清零會互相覆蓋。
- **替代方案：** (PF-2) 任一核 exit 就全停（簡單，但會截斷工作）。(PF-5) `crt0` 用 hartid 與 linker 符號自己算 `sp`（模擬器不必知道 `stack_size`，但與 reset 設 `sp` 的既定規格衝突）。(PF-7) 用自訂 section 由 `link.ld` 控制位置（較精確，但學生要多讀 linker script）。(`.bss`) 只讓 hart 0 清零、其他核等它清完（需要 barrier，`crt0` 變複雜）。

## D019 — 2026-11-26 — Config 大小只接受二進位單位或 2 的冪寫法（config.md CFG-1）
- **提出者：** wdfw
- **決定：** YAML 的大小欄位不接受裸整數，只接受大小寫固定、無空白的 `KiB` / `MiB` 字串，或以 bytes 為結果的 `"2^x"` 字串（`x` 為非負十進位整數）。例如 `"16KiB"`、`"1MiB"`、`"2^4"`；拒絕 `"16B"`、`"16KB"`、`"16k"`、`16` 與其他算式。解析後仍套用欄位本身的範圍、2 的冪與容量驗證。
- **理由：** `KiB` / `MiB` 明確表示 1024 進位，避免 `KB` / `MB` 的 1000 與 1024 歧義；`"2^x"` 讓 line size 等小型 2 的冪數值不必引入 `B` 單位，且能直接表達硬體容量的設計限制。
- **替代方案：** 接受裸整數 bytes（簡短但看不出單位）；接受 `B` / `KB` / `MB`（寫法較多但容易混淆）；只接受 `KiB` / `MiB`（無法自然表達 16-byte line size）。

## D020 — 2026-11-26 — Config 採 dataclass 預設值與情境逐欄覆寫（config.md CFG-2）
- **提出者：** wdfw
- **決定：** Config 預設值集中在 `config.py` 的 dataclass；情境 `config.yaml` 可只提供要修改的欄位，載入時依 section 逐欄覆蓋，未提供的欄位保留預設值。未知 section 或欄位一律報錯，合併後再驗證。實驗腳本使用 `dataclasses.replace()` 修改已載入的 config，不另做命令列覆寫語法。
- **理由：** 情境檔只呈現該情境的重要差異，較適合教學，也避免多份完整 config 重複相同預設值；嚴格拒絕未知欄位可及早抓到拼字錯誤。
- **替代方案：** 每份情境 config 寫完整欄位（內容明確但重複且容易不同步）；加入命令列覆寫（操作彈性較高，但增加解析與優先順序規則）。

## D021 — 2026-11-26 — Emulator 核心數上限改為 256，取代 D014 第 1 項
- **提出者：** wdfw
- **否決提案：** ~~核心數限制為 1–8，UI 最多顯示 4 核。~~
- **新提案／決定：** `system.num_cores` 允許 1–256。UI 仍最多顯示 4 核；5–256 核只支援 headless。RQ4 既有的 1/2/4/8 掃描範圍不因本決定自動擴大。
- **理由：** Emulator 核心模型不應被目前的研究參數綁住；提高上限可支援更大規模的 headless coherence 實驗，同時不增加 UI 版面複雜度。
- **影響：** 使用大量核心時，config 必須提供足夠的 DMEM 與 stack 空間；相關跨欄位驗證仍依 CFG-4 定案後實作。

## D022 — 2026-11-26 — Hart 未對齊存取停止並報錯（isa.md ISA-1）
- **提出者：** wdfw（確認採原建議 A）
- **決定：** load / store 採自然對齊；位址不是存取寬度的倍數時停止並報錯，包含 Hart、PC、address，不做部分寫入或 register 寫回。檢查放在 Hart，Memory 保留原始 byte block 存取供 loader 使用。
- **指令位址：** 目前無 C extension，依 RV32I 採 4-byte 對齊；已採用的 branch / jump 在更新 PC 與 link register 前檢查目標，未成立的 branch 不檢查目標。
- **理由：** 維持直接、可預期的 memory 存取流程，不增加跨位址或跨 cache line 的拆分交易。
- **未採用：** 支援未對齊存取並在跨 line 時拆分交易。

## D023 — 2026-11-26 — Hart 分離 memory access 與 register write-back
- **提出者：** wdfw（要求接續完成記憶體存取與寫回）
- **決定：** `step()` 依序呼叫 `fetch()`、`decode()`、`execute()`、`memory_access()`、`write_back()`。execute 只計算結果與有效位址；memory access 處理 load / store；write-back 才更新 rd 與 PC。
- **傳值方式：** 使用單條指令的 `ExecutionResult` 保存中間結果，store 的位址與資料在 execute 階段取得，避免 memory access 重新讀取 register。memory access 報錯就不進入 write-back。
- **範圍：** 只分離功能，不引入 pipeline、cycle、cache 或 event queue。`write_back()` 是 register 寫回，不是 cache dirty line 的 write-back。
- **理由：** 各階段的責任與狀態更新時機明確，方便逐階段測試與後續接入 System。

## D024 — 2026-11-26 — ELF 解析、載入與 CLI 啟動分離
- **提出者：** wdfw（要求 ELF loader 解析資訊與 binary，並串接 main）；以下為本次實作方式。
- **決定：** `ELFLoader` 只解析靜態 ELF32，回傳含 entry point、PT_LOAD segments / binary 與 symbols 的 `ELFImage`；`load_into()` 驗證目的區域後載入並清零 BSS。main 建立 memory、載入一次，再 reset 各 Hart。
- **位址：** 使用 segment 的 `p_vaddr` 作為絕對位址；code（PF_X）進 IMEM，其餘資料進 DMEM，不另加 base、不輸出中間 `.bin`，也不做 relocation。
- **暫時 CLI：** `--config` 明確指定設定，未指定就用預設；`--steps N` 是每個 Hart 的指令步數，不是 cycle，預設 0 僅載入。ECALL 未實作前不提供假 exit，步數用完只回報暫停。
- **理由：** 分離檔案格式、memory 初始化與指令執行，後續 System 可以重用 loader，不必依賴 CLI。
- **未決：** CFG-4 的 stack 重疊檢查與 platform §4 狀態不一致，已提出確認，未在本次自行定案；CFG-3 / CFG-5 與 cycle / headless 行為維持待辦。

## D025 — 2026-11-26 — ELF 載入前拒絕資料與 stack 重疊
- **提出者：** wdfw（確認「載入時發現重疊就報錯」）。
- **決定：** 採用 CFG-4 的 stack / ELF 空間檢查，解決 D024 記錄的未決事項；其餘 CFG-4 規則仍待決定。
- **規則：** `stack_bytes = num_cores × stack_size` 不得超過 DMEM 容量；每個非空 DMEM segment 的結尾 `p_vaddr + p_memsz` 必須 ≤ `dmem.end_address − stack_bytes`，相等允許。使用完整記憶體範圍，計入 BSS、唯讀資料與位址空洞。
- **時機與錯誤：** `load_into()` 在任何 memory 寫入前檢查，失敗報 `ValueError`；重疊錯誤包含資料結尾與 stack 邊界。main 傳入全部 Hart 的 stack 總量，通過後才載入並建立 Hart。
- **範圍：** 僅檢查載入配置，不增加執行時 stack overflow 偵測，不改 line size 或 latency 規則。

## D026 — 2026-11-26 — ECALL exit 接入 Hart 與 CLI
- **提出者：** wdfw（要求接續實作 ECALL）；依既有 PF-1 / PF-2（D017 / D018）先支援 exit。
- **決定：** decode 接受精確的 `0x00000073`；execute 檢查 a7=93，擷取 a0 完整 32-bit 值至 `ExecutionResult.exit_code`。memory access 不做事，write-back 才設定 `exited` 與 `exit_code`。PC 保留在 ECALL，之後不再 fetch；reset 可重新啟動。
- **錯誤：** 其他 a7（含未實作的 write=64）報含 Hart / PC / a7 的 `ValueError`，不改狀態。不加入 CSR 或 trap handler；write 的輸出方式仍依 PF-6 決定。
- **CLI：** 保留 D024 的顯式步數上限與預設 0 步；所有 Hart exit 即提前結束，否則上限到達只回報暫停。任一已退出 Hart 的 code 非 0，CLI 回傳 1；全部為 0 正常完成。這不是 cycle / deadlock 判定。
- **影響：** D024 中 ECALL 未實作的暫時限制已解除；正常 exit 與步數暫停會分別顯示，原始結束碼不截成 host 的 8-bit process code。

## D027 — 2026-11-26 — System 接管元件整合與執行
- **提出者：** wdfw（要求 main 載入 config / ELF 後交給 System run，不再整合元件）。
- **決定：** main 只負責 CLI、檔案讀取與結果顯示；`System(config, image)` 持有 memory 與 Harts，負責 ELF 載入、stack 檢查的呼叫與 Hart reset。System 不讀檔、不輸出文字。
- **執行：** `System.step()` 依 ID 執行各 active Hart 的一條指令；`run(steps)` 有限輪執行、全部 exit 即停止，回傳本次完成輪數；重複呼叫接續現有狀態。`finished` / `failed` 提供結束與非零 exit code 判斷，取代 main 內的整合邏輯。
- **範圍：** 延續現有功能模型，尚未加入 cycle / events / cache / bus；不把一輪當成一個 cycle，不變更待決時序規則。
- **影響：** D024 中 main 建立 memory / Hart 的分工移交 System；ELFLoader 與 Hart 的內部責任不變。當前介面見 architecture.md。

## D028 — 2026-11-27 — 每條指令獨立設定執行 cycles，暫用 1-cycle stub config
- **提出者：** wdfw
- **否決的原提案：** ~~所有指令（含 MUL / DIV）固定都是 1 cycle（ISA-5 原建議）。~~
- **決定：** 每條指令各自有基本執行 cycle 設定；正式 config 格式尚未定義，目前暫以 stub config 將每條指令設為 1 cycle。不以 opcode 類別或 R / I / S / B / U / J 格式取代逐指令設定。
- **理由：** 保留不同指令耗時的設定空間，同時以一致的暫定值推進後續時序設計，避免現在先定死 config 格式。
- **範圍：** memory / bus 額外 stall 另計；不加入 pipeline，不改動 CB-1～CB-4 的待決規則。本次只更新文件，未實作 stub config 或 cycle 模型。

## D029 — 2026-11-27 — 實作 System / Hart / 直接 DMEM 時序，暫不加入 cache / bus
- **提出者：** wdfw（要求先不管 cache / bus，製作剩餘時間模型）；直接 DMEM 的完成與重疊語意為本次簡化實作假設。
- **決定：** System 維護唯一全域 cycle，每次 step 加 1，先完成到期 DMEM request，再依 Hart ID 呼叫 `tick(cycle)`。`run(N)` 與 CLI `--steps N` 改以 cycles 計，取代 D027 的功能輪數；0 不執行、全部 exit 提前停止、可續跑。
- **Hart：** 接入 D028 的逐指令 stub config，目前 38 條支援指令各為 1 cycle，正式 YAML 格式未定。每核同時一條指令，保存結果與剩餘 cycles，完成才寫回；IMEM fetch / decode 不額外計時。保留 `Hart.step()` 無時序功能測試路徑，禁止在 timed instruction 中途混用。
- **Memory：** 基本指令耗時結束後送出 Load / Store，於送出 cycle + `dmem.latency` 完成並在同 cycle 寫回，下一 cycle 才啟動下一條指令。Read 在完成時取值，Store 在完成時生效；驗證在入列前進行，Hart reset 取消自己的未完成 request。
- **暫用模型：** 多筆直接 DMEM 交易可重疊等待，同時到期按送出順序完成；不建模 port / bandwidth / 仲裁。DMEM 延遲由 Memory 單獨管理，不重複計時；不據此推論真實記憶體效能。
- **範圍：** 不加入 cache、bus、通用 Event、checker 或 System reset / replay；CB-1～CB-4 仍待決定，日後 cache / bus 接入時另行調整交易語意。最小 ELF 預設由 18 條指令加上 4 × 20 DMEM cycles，共 98 cycles 正常 exit。

## D030 — 2026-11-27 — Hart 用 generator 等待，保留外部可觀察狀態
- **提出者：** wdfw（要求以 `yield` 簡化 Hart 控制流程，等待以 `while ...: yield` 表達，並保留狀態變數供外部查看）。
- **決定：** 每條 timed instruction 使用一個 `_run_instruction(cycle)` generator；`tick()` 每次只恢復一次，以 while / yield 等待基本執行 cycles 與 DMEM 完成，最後寫回並回傳指令。等待基本 cycles 時以 `send(cycle)` 取得最新全域時間，不新增 Hart 時鐘。
- **可觀察性：** 保留並同步更新 `pending_result`、`pending_request`、`remaining_cycles`、`stalled`；外部不依賴 generator frame。Reset 取消未完成交易、關閉並丟棄 generator；錯誤照常向外拋出並清除已失效的 generator。
- **影響：** 改變 D029 的 Hart 內部控制方式，不改變 cycle 邊界、request 順序、完成回傳值或無時序 `step()`；1-cycle 指令當次完成，最小 ELF 仍為 98 cycles。不加入 cache / bus 或通用 scheduler。

## D031 — 2026-11-27 — DMEM 時序等待也統一使用 yield
- **提出者：** wdfw（要求時序等待都改用 yield）。
- **決定：** 在 D030 的 Hart generator 之外，每筆直接 DMEM request 也建立 generator，以 `while cycle < ready_cycle: cycle = yield` 等待。Request 入列時停在第一次 yield，System 每 cycle 先推進 Memory 中每筆 request，再推進 Hart，無額外啟動／結束 cycle。
- **狀態與取消：** 保留 request 的完成時間、資料、done / cancelled 供外部觀察；完成後清除 generator，取消後於下一個 Memory tick 關閉並移除，不執行讀寫。
- **影響：** 所有目前已建模的時序等待都由 generator 暫停／恢復；IMEM / Decode 仍無額外延遲，不加入不必要的 yield。D029 的延遲、完成順序、資料可見性與 98-cycle 最小 ELF 結果不變；仍無 cache / bus。

## D032 — 2026-11-27 — 加入暫時性 Bus，保留一次一筆＋round-robin 目標
- **提出者：** wdfw（要求 Hart 經 Bus 存取 DMEM，先採可同時等待多筆的模型，原一次一筆＋round-robin 文件保留）。
- **決定：** 目前資料路徑為 Hart → 共享 Bus → DMEM。Bus 立即轉送、不設 outstanding 上限、不仲裁、不增加延遲；同 cycle 到期依送出順序完成。IMEM fetch 仍不經 Bus。
- **時序：** System 每 cycle 依序更新 DMEM、Bus、Harts。Bus 用 while / yield 等待共用的 MemoryRequest；公開來源 Hart 與 request 狀態，取消跟隨同一 request，不重複計算 DMEM 延遲。每個 Hart 仍一次只執行一條指令。
- **範圍：** 這是 cache 接入前的暫時性方法；原「一次一筆＋round-robin」保留為後續目標，尚未實作，不推翻 D002，也不替 CB 待決規則定案。無 cache / snoop，最小 ELF 仍為 98 cycles。

## D033 — 2026-11-27 — 實作 ECALL write，PF-6 採逐 Hart 逐行輸出
- **提出者：** wdfw（要求完成輸出，並確認採文件建議，加 Hart 標籤、各核獨立緩衝至換行）。
- **決定：** 支援 a7=64、fd=1，a1 / a2 為 DMEM buffer / byte 數；execute 驗證並保存 bytes 快照，write-back 發布資料、將長度寫回 a0、PC 前進 4。長度 0 不存取指標；非法 fd / 未知 syscall / 越界均報錯且不產生部分輸出。
- **時序：** 目前無 cache，buffer 使用同步 debug read，不送 Bus 交易、不增加 memory stall，只計 ECALL 基本 cycles；普通 load / store 與 runtime 的 stack 存取仍照既有時序。PF-8 的 cache-aware 路徑仍待決定。
- **輸出：** 共享 Console 保存 raw bytes，按 Hart 緩衝至換行並保留行完成順序；exit 發布尾段，暫停保留半行、reset 丟棄本核半行。CLI 在 run 返回／錯誤後 drain 完成行，以 UTF-8（無效編碼替換）加 `[hart N]` 顯示；核心不做 host I/O。UI 可使用同介面，UI 實作仍待 M2。
- **範圍：** 不加入 OS / trap / CSR / 標準 printf，不擴充 M 指令或 print_int；新增 hello_harts ELF 驗證 print_str / putchar / sys_write、回傳值與雙核輸出。

## D034 — 2026-11-30 — 匯流排交易在被選中時生效；同 cycle 內 hart 固定編號順序（CB-1、CB-2）
- **提出者：** 楊凱鈞
- **決定：** CB-1：交易被選中的 cycle 一次完成 snoop、狀態改變與資料搬移，請求方再 stall 延遲 cycles，期間匯流排保持忙碌。CB-2：每 cycle 依「匯流排完成 → hart 0…N−1 → 匯流排選中 → checker → events」執行。規格見 cache_and_bus.md §3。
- **理由：** 真實 snooping bus 在請求廣播時就 snoop / invalidate，資料才晚到；對 L1 coherence 而言被選中時生效較擬真，畫面上交易與 invalidate 同時出現，因果清楚。atomic bus 下 DMEM 在延遲期間不會被寫，讀取時點不影響結果，因此不推翻 D029～D032 的 DMEM 時序實作。固定 hart 順序確定性、好講解；公平性由 round-robin 負責。
- **替代方案：** CB-1 延遲結束才生效（其他核多 hit L 個 cycle，coherence miss 與 cycle 數偏離真實行為，畫面因果延後）；CB-2 每 cycle 輪替起始 hart（較公平但難講解，且 hit 不競爭資源，效益小）。
- **影響：** 匯流排「選中」要從目前 `DMEM → Bus → Hart` 的順序移到 hart 之後，接 cache（M3.1 / M4.1）時調整 `System.step()`；單核下一次 miss 仍為 C + L cycles，與 D029 一致。

## D035 — 2026-11-30 — Miss 完成時只重新存取 L1，重新存取不計入統計（CB-3）
- **提出者：** 楊凱鈞
- **決定：** 交易完成的同一個 cycle，hart 用 `pending_result` 的位址與值重新存取一次 L1（必定 hit）後寫回；不重新 fetch / decode / execute，基本 cycles 不重算。hit / miss 只在第一次存取時計數，重新存取不計入統計。規格見 cache_and_bus.md §3.3。
- **理由：** 現有 Hart generator（D030）本來就只做一次 execute、之後只處理記憶體存取，接 cache 時結構不變；所有資料搬移只走 hit 一條路徑，Bus 不碰暫存器。atomic bus 下交易完成前沒有其他交易能動到該 line，保證 hit、不會 livelock。不計入統計才不會讓每次 miss 多算一次 hit。
- **替代方案：** 整條指令重跑（需特別處理才不會重算基本 cycles，與 generator 結構不合）；匯流排完成時直接寫暫存器（Bus 要碰 hart 狀態，store 需另一條寫入 cache 的路徑）。

## D036 — 2026-11-30 — 交易延遲規則與 `bus` config section（CB-4、CFG-3 部分）
- **提出者：** 楊凱鈞
- **決定：** 依 cache_and_bus.md §3.4 計時：資料來自 DMEM 用 `dmem.latency`、來自其他 cache 用 `bus.c2c_latency`、`BusUpgr` 用新欄位 `bus.upgrade_latency`（預設 1），三者皆 ≥ 1。需要 evict dirty victim 的 miss，`WriteBack` 與 fill 在同一次選中內依序進行，匯流排連續佔用兩段延遲；`WriteBack` 仍單獨計為一筆交易。新增 `bus` config section，`l1d.c2c_latency` 移為 `bus.c2c_latency`；`config.py` 另開 PR 實作。
- **理由：** `BusUpgr` 不帶資料，應比 DMEM 便宜；設成可調整，RQ2 比較 MESI 省下的 `BusUpgr` 時才能做延遲敏感度測試。延遲 ≥ 1 才符合 §3.1 的 cycle 順序，也才量得出匯流排忙碌比例。一次選中完成寫回與 fill，不會出現被其他請求插入的中間狀態，與 CB-1 一致。c2c 與 upgrade 描述的是匯流排傳輸，放在 `bus` 比放在 `l1d` 直觀；目前沒有任何情境 YAML 或測試用到 `l1d.c2c_latency`，改名成本低。
- **替代方案：** `BusUpgr` 寫死 1 cycle（較簡單但無法做敏感度測試）；`WriteBack` 與 fill 各自被選中（中間可能被插入，需處理 victim 已寫回但 fill 未開始的狀態）；`c2c_latency` 留在 `l1d`（不必改程式，但語意不對）。

## D037 — 2026-11-30 — 請求被選中時才決定交易種類；round-robin 細節與兩層統計（CB-5）
- **提出者：** 楊凱鈞
- **決定：** 佇列每個 hart 一格，只記 `(hart, address, op)`；被選中時才用 line 當下的狀態呼叫 `on_cpu` 決定交易種類並挑 victim。被選中時若 `on_cpu` 回傳 hit 即報錯（不設取消路徑）。仲裁從上次被選中的 hart + 1 開始依編號找，初始為 hart 0。統計分兩層：cache 層依第一次存取判定，匯流排層依實際送出的交易。規格見 cache_and_bus.md §3.5。
- **理由：** 從結構上消除「過期請求」：`BusUpgr` 在等待中被 invalidate 時自然變成 `BusRdX`，兩核同時 miss 同一條 line 也不需特別處理。排隊中的 line 只會被 snoop 降級、不會升級，「已有權限」不可能發生，改成報錯可抓出 protocol bug。§3.1 的順序保證先被選中者先完成存取，不會 livelock。明確的 round-robin 起點讓不同人的實作結果一致（確定性）。
- **替代方案：** 請求在被 invalidate 時移出佇列、hart 下一 cycle 重新執行（多一條重試路徑，且需在 snoop 時檢查佇列）；排隊時就決定交易種類（會送出過期的 `BusUpgr`）；被升級的請求在 cache 層改記為 miss（違反 §3.3「只在第一次存取時判定」）。

## D038 — 2026-11-30 — 只有 dirty 的 M、O 供應資料；匯流排當場檢查 snoop 回應（CB-6）
- **提出者：** 楊凱鈞
- **決定：** 只有 M、O 可以在 `on_snoop` 回傳 `supply_data = true`；E、S 不供應，資料來自 DMEM。fill 的資料取自供應者 line 當下的內容；`write_back = true` 時同 cycle 寫回 DMEM。匯流排在被選中時檢查 snoop 回應，「超過一個供應者」、「對 `BusUpgr` 供應」、「`write_back` 但未供應」立即報錯。規格見 cache_and_bus.md §3.6。取代 cache_and_bus.md 原建議的「M / O / E 供應」。
- **理由：** RQ2 要把 MSI → MESI → MOESI 的差異各自歸因到一個狀態：E 的效果只剩「不上匯流排就變 M」，O 的效果是「供應資料、免寫回」；E 也供應會讓 MESI 的優勢混入供應政策。只有 dirty line 供應也是課本最常見的講法。匯流排收齊回應時就能判斷，當場報錯比等第 4 步 checker 直接，也能指出是哪一筆交易。
- **替代方案：** M / O / E 供應（Illinois 式，c2c 較多，但混淆 RQ2 的歸因；可作為 M8 選做變體）；交給 checker 在第 4 步檢查（較晚發現，錯誤訊息較難對到交易）。

## D039 — 2026-11-30 — Miss 處理流程：line 在否與交易帶資料分開判斷、victim 規則、選中內的順序（CB-7）
- **提出者：** 楊凱鈞
- **決定：** 是否挑 victim 只看 line 在不在（tag 相同且非 `INVALID`），是否填資料只看交易種類（`BusRd` / `BusRdX` 帶資料，`BusUpgr` 不帶）。victim 先挑編號最小的 `INVALID` way，否則 LRU；`on_evict` 為 false 的乾淨 line 直接丟掉、不上匯流排，但產生 evict Event。一次選中內固定為：`on_cpu` → victim → `shared` → 依 hart 編號 `on_snoop` → 檢查回應與寫回 → 填資料 → `on_fill` → 匯流排忙碌。規格見 cache_and_bus.md §3.7。
- **理由：** `cache.py` 不寫死任何 coherence 狀態名稱（CLAUDE.md），也就不應假設 protocol 寫到 S 時回傳 `BusUpgr` 還是 `BusRdX`；兩個判斷分開後兩種寫法都能正確處理。固定的 victim 與內部順序讓模擬確定、程式能逐行對照文件。乾淨 victim 的 evict 不影響其他 cache，但教學上要看得到。
- **替代方案：** 「line 在 → 一定是 `BusUpgr`」（cache 需要知道 protocol 細節）；`INVALID` way 任選或優先挑原本同 tag 的 way（後者對 UI 較直觀，但多一條規則）；乾淨 victim 不產生 Event（UI 看不到 line 為何消失）。

## D040 — 2026-11-30 — 採真正的 LRU；debug read 沒有副作用；PLRU 列為選做（CB-8）
- **提出者：** 楊凱鈞
- **決定：** 每個 set 存一份 LRU → MRU 的 way 清單。本核 hit、本核交易被選中（含 `BusUpgr`）、交易完成後的重新存取都把該 line 設為 MRU；snoop 與 debug read 不更新。debug read 不改 LRU、狀態、統計，也不上匯流排。PLRU 列為 M8.3 選做（`l1d.replacement`）。規格見 cache_and_bus.md §3.8。
- **理由：** 真正的 LRU 在硬體上昂貴，但在模擬器中只是一個 list，比 PLRU 的 bit tree 好讀，也是課本講 cache 時的預設假設；替換策略不是本專案的教學重點。RQ5 的 1 / 2-way 下兩者結果相同，只有 4-way 可能不同，於報告限制中註明（PLAN §1.4）。miss 分類的影子 cache 是全關聯 LRU（PLAN §2.6），主 cache 也用 LRU，conflict miss 才只反映關聯度、不混入替換策略的差異。debug read 若有副作用，檢視畫面就會改變模擬結果並破壞確定性重跑。
- **替代方案：** tree PLRU（4-way 以上較擬真，但要另外解釋 bit tree）；主線提供 `l1d.replacement` 選項（多一組要測試與畫在 UI 的東西）。

## D041 — 2026-11-30 — Upgrade 的通則定義、影子 cache 不跟著 invalidate、coherence 優先（CB-9、MET-1）
- **提出者：** 楊凱鈞
- **決定：** 第一次存取 L1 恰好是 hit / miss / upgrade 其中一種；upgrade = line 在但 `on_cpu` 要求上匯流排，不算 miss。miss 依 coherence → cold → capacity → conflict 判斷；「被 invalidate 集合」在 snoop 使 line 變 `INVALID` 時加入、重新 fill 時才移除。影子 cache（全關聯、LRU）只在本核第一次存取時更新，不跟著 invalidate。規格見 cache_and_bus.md §3.9；MET-1 同時定案。
- **理由：** 用「line 在不在」定義 upgrade，cache 層不必知道 protocol 回傳哪種交易（與 §3.7 一致），三者互斥也提供自我檢查。影子 cache 只回答「容量夠不夠」，跟著 invalidate 會讓 capacity 混入 coherence。coherence 優先好懂，與 PLAN §2.6 的表一致。
- **替代方案：** 只有「被 invalidate 且影子 cache 會 hit」才算 coherence（較精確，排除反正會被擠掉的情況，但兩種分類綁在一起、較難講解；小容量時兩者差距較大，寫入 RQ5 限制）；upgrade 算成 coherence miss（部分課本的算法，但資料其實還在 cache）。

## D042 — 2026-11-30 — Checker：byte 影子記憶體在 hit 路徑上比對；狀態 invariant 由 protocol 介面推導；checker 不是硬體（CB-10）
- **提出者：** 楊凱鈞
- **決定：** 值的檢查用與 DMEM 同大小的 byte 影子記憶體（初始值 = ELF 載入後的 DMEM），在 hit 路徑上 store 時更新、load 時比對，不一致當場報錯。狀態的檢查在第 4 步每 cycle 全掃：可寫 = `on_cpu(state, "write")` 直接 hit，dirty = `on_evict(state)` 為 true；檢查 Single-Writer 與「只有一個 owner」。protocol 方法須為純函式。checker 與 miss classifier 不影響模擬（開關 `check_invariants` 結果相同）、檔頭標明不是硬體、UI 分開顯示。規格見 cache_and_bus.md §3.10。
- **理由：** byte 為單位不必處理部分寫入的合併；在 load 當下比對，錯誤能直接對到指令。直接寫「最多一個 M/E/O」會讓 `checker.py` 寫死狀態名稱，違反「protocol 邏輯只在 `rvcoh/protocols/`」；用既有介面推導，三個 protocol 下等價。影子記憶體對應硬體驗證的參考模型與 scoreboard，真實 cache 沒有，要明確區隔以免學生誤會。
- **替代方案：** 以 word 為單位（需合併 byte / half store）；值的檢查也延到第 4 步（要先記下本 cycle 所有 load，錯誤較難對到指令）；checker 寫死各 protocol 的狀態名稱，或在 D013 介面新增 `is_writable()` / `is_dirty()`（多兩個方法，且與 `on_cpu` / `on_evict` 重複）。

## D043 — 2026-12-01 — 匯流排延遲抖動：以 seed 控制交錯（取代 D014 第 2 項）
- **提出者：** 楊凱鈞
- **決定：** 新增 `bus.latency_jitter`（cycles，預設 0 = 關閉）與 `system.seed`（預設 0）。抖動開啟時，每筆匯流排交易額外等待 `0..latency_jitter` cycles，由 Bus 內以 seed 建立的私有 `random.Random` 依交易送出順序抽取；抖動為 0 時完全不抽亂數，時序與先前一致。目前（暫時性 Bus，D032）加在 DMEM 交易的完成 cycle 上；接 cache 後改為每次**被選中**抽一次，加在該次匯流排忙碌 cycles 上（`WriteBack` + fill 也只抽一次）。不提供命令列覆寫，照 D020 由 YAML 或 `dataclasses.replace()` 修改 seed。
- **理由：** 相同程式、相同延遲下，各 Hart 會完全同步（lockstep），沒有鎖的 `counter++` 每次都得到同一個結果，看不出 race「每次執行結果可能不同」的特性。加入可重現的抖動後，換 seed 就能看到不同交錯，同一個 seed 仍得到完全相同的結果，「後退一步」與實驗重現不受影響（「同一組參數」從此包含 seed）。抖動加在延遲而非 Hart 執行順序上，才能打破同步，且不動 D034 的 hart 固定編號順序。
- **替代方案：** 每 cycle 依 seed 打亂 Hart 執行順序（只影響同 cycle 平手，同步的 `lw` / `sw` 仍讀寫相同值，無法改變 race 結果；且會推翻 D034 的 CB-2）；各 Hart 隨機起始延遲（之後完全確定，交錯變化有限）；維持 D014 完全無亂數（race 結果只能靠改延遲等參數改變）。
- **影響：** 抖動開啟時絕對 cycle 數隨 seed 改變；研究實驗（RQ1–RQ5）預設不開，若開啟需固定 seed 並記入 metadata。

## D044 — 2026-12-01 — L1 line size 至少 4 bytes；Cache 先驗證存取參數再改狀態（CFG-4）
- **提出者：** chullukechul（PR #11 review）；修正由謝旻晏（BunanSia）提供
- **決定：** `l1d.line_size` 最小為 4 bytes，由 `CacheConfig.validate()` 檢查，`Cache` 建構時也呼叫一次。`Cache.access()` 在呼叫 protocol、改狀態或更新 LRU 前，先檢查 `op`、`size`（正整數）與寫入值（整數）；不合法即報錯，cache 不留下任何改動。`debug_read()` 同樣拒絕非正的 `size`。
- **理由：** 單次存取不得跨越 line，line 小於一個 word 時連對齊的 `LW` / `SW` 都會失敗，這種設定沒有教學或實驗價值。先驗證再改動，才能確保被拒絕的存取不改變 LRU 順序，維持確定性。
- **替代方案：** 允許 1、2 bytes 的 line，並把一次存取拆成多條 line（違反「單次存取不跨 line」，hit / miss 判定變複雜）；只在 Hart 端檢查參數（`Cache` 單獨使用或測試時仍可能留下半套狀態）。
- **影響：** CFG-4 的 line size 下限改為已定案；`line_size` > 64 的警告與 latency 警告仍待決定。

## D045 — 2026-12-01 — Invalidation 兩個方向都計數（MET-2）
- **提出者：** 楊凱鈞
- **決定：** 每核記 `invalidations_received`（本核 line 因 snoop 變 `INVALID`，evict 不算），匯流排記 `invalidations_caused`（每次選中被 invalidate 的 cache 數加總）；兩者總和必須相等。規格見 metrics.md MET-2。
- **理由：** 被打掉的一方看得出哪一核受害最多（S2 false sharing 兩核互打），總數是 RQ1 要的；只多一個計數器，且總和相等可抓出漏記。`invalidations_received` 與 `MissClassifier.record_invalidate()` 同一時點呼叫，接線時一起處理。
- **替代方案：** 只記 `invalidations_received`（RQ1 要自己加總）；只記 `invalidations_caused`（看不出各核差異）。

## D046 — 2026-12-01 — Write-back 分成 evict 與 snoop 兩項（MET-3）
- **提出者：** 楊凱鈞
- **決定：** 分開記 `writebacks_evict`（evict dirty victim，送出 `WriteBack`）與 `writebacks_snoop`（`on_snoop` 回傳 `write_back = true`）；只供應不寫回不算寫回，記在 `c2c_transfers`。規格見 metrics.md MET-3。
- **理由：** 前者由容量造成、後者由 coherence 造成。RQ2 的 S5（MESI → MOESI）要看的正是 `writebacks_snoop` 降低；合計會把這個效果與容量造成的寫回混在一起。
- **替代方案：** 合計一個 `writebacks`。

## D047 — 2026-12-01 — Stall cycles 拆成排隊與匯流排兩項（MET-4）
- **提出者：** 楊凱鈞
- **決定：** 每核記 `stall_queue_cycles`（被選中 − 排隊）與 `stall_bus_cycles`（完成 − 被選中，含 `WriteBack` 段與抖動），不另外輸出總數。規格見 metrics.md MET-4。
- **理由：** 總數只能說明「cycle 為什麼變多」；拆開後 `stall_queue_cycles` 反映競爭（RQ3 搶 lock、RQ4 核心數增加），`stall_bus_cycles` 反映延遲。只需在排隊、選中、完成三個時點記 cycle，成本很低，並得到 `exit_cycle` 與 `busy_cycles` 的兩條恆等式（metrics.md §3 交叉檢查 8、9），可用來測時序。
- **替代方案：** 不記（只看總 cycle 數）；只記總數 `stall_cycles`。

## D048 — 2026-12-01 — RQ4 每條指令交易數輸出兩種分子（MET-5）
- **提出者：** 楊凱鈞
- **決定：** 衍生欄位 `tx_per_instruction_all`（含 `WriteBack`）與 `tx_per_instruction_coherence`（只算 `BusRd` / `BusRdX` / `BusUpgr`）都輸出，分母為所有核的 `instructions`。規格見 metrics.md MET-5。
- **理由：** 前者反映匯流排實際負載，後者排除主要由容量決定的寫回、趨勢較乾淨；兩者都只是衍生欄位，不必另外計數，報告中說明差異即可。
- **替代方案：** 只用所有交易；只用 coherence 交易。

## D049 — 2026-12-01 — 實驗輸出採三個長表 CSV + meta.json（MET-6、CFG-5）
- **提出者：** 楊凱鈞
- **決定：** 一次 `run.py` 輸出到 `results/rqN/`：`runs.csv`（一次執行一列：`run_id` + 攤平的完整 config + system / bus / 衍生指標 + hart 指標總和）、`harts.csv`（一核一列）、`marks.csv`（一個標記一列），以 `run_id` 連結；另存 `meta.json`（git commit、有無未 commit 修改、執行時間、Python 版本、掃描參數）。`run_id` 依掃描參數順序從 0 編號。完整 config 在 `runs.csv` 欄位中，config.md CFG-5 一併定案。規格見 metrics.md MET-6。
- **理由：** hart 指標的欄位數隨核心數變化（最多 256 核，D021），`mark_cycles` 每核筆數不固定，放不進固定欄位的寬表。長表欄位固定、不論核心數，pandas `groupby` / `merge` 直接可用；大部分 RQ 只讀 `runs.csv`（總和已在其中），用起來與寬表相同。
- **替代方案：** 單一寬表（`hart0.hits`…，256 核時約 5,000 欄，`mark_cycles` 仍放不下）；另存每次執行的 config 檔（與 `runs.csv` 欄位重複）。

## D050 — 2026-12-01 — Stack 存取不另外統計（MET-7）
- **提出者：** 楊凱鈞
- **決定：** stack 存取照常計入所有指標，不另記 `stack_accesses`；RQ5 README 註明 stack 造成的 cold / capacity miss。規格見 metrics.md MET-7。
- **理由：** 簡單且與真實硬體一致；各核 stack 依 `line_size` 對齊、不共用 line，不會產生 coherence 流量，只影響 RQ5。若 RQ5 顯示影響顯著再加入，判斷只需比較位址與 stack 範圍，之後加入成本不高。
- **替代方案：** 另記 `stack_accesses`，讓 RQ 可以扣除。

## D051 — 2026-12-01 — 主線只量整次執行；ROI 於 M7.0 前再議（MET-8）
- **提出者：** 楊凱鈞
- **決定：** 統計涵蓋 reset 到模擬停止的全部過程；workload 讓主迴圈夠長以稀釋初始化。量測區段（ROI：以標記圈出區段、進出時拍快照相減、輸出 `roi.*`）保留為選項，M7.0 前再決定。規格見 metrics.md MET-8。
- **理由：** M3.2 先用最簡單的計數器；快照相減不影響既有計數器設計，之後加入只新增欄位、不改既有欄位，不必現在決定。
- **替代方案：** 現在就支援 ROI（需先定 PF-1b 的標記編號，且 M3 用不到）。

## D052 — 2026-12-01 — `cycles`、各核 exit 與未完成執行的記法（MET-9）
- **提出者：** 楊凱鈞
- **決定：** `cycles` = 停止時的 `System.cycle`；每核記 `exit_cycle`（ECALL exit write-back 的 cycle，cycle 編號從 1 開始）與 `exit_code`，未 exit 留空；`finished` = 所有核以 exit code 0 結束，分析預設只取 `finished = true`。達到上限時在途交易的 `busy_cycles` 只算到停止為止。規格見 metrics.md MET-9。
- **理由：** 各核結束時間不同，也可能卡住（PF-2）或出錯；把卡住的執行算進平均會扭曲結果。在途交易截斷後 `busy_cycles` ≤ `cycles` 恆成立；cycle 編號從 1 開始，使 `exit_cycle` 恰好等於各指令 cycles 總和，可直接當測試恆等式。
- **替代方案：** `cycles` 取最後一核 exit 的 cycle（卡住時無定義）；在途交易計入完整延遲（`bus_utilization` 可能大於 1）。

## D053 — 2026-12-01 — 開啟延遲抖動時每組參數至少 5 個 seed（MET-10）
- **提出者：** 楊凱鈞
- **決定：** 實驗預設不開抖動（D043）；開啟時每組參數至少 5 個 seed，CSV 保留每次原始列（含 `system.seed`），彙總只在 `plot.py` 做，圖上畫平均值與最小～最大範圍；README 寫明 seed 範圍與抖動大小。規格見 metrics.md MET-10。
- **理由：** 抖動開啟時一次執行只是一個樣本。保留原始列讓彙總方式可以事後改；最小～最大範圍比標準差好懂，也不必假設分布。
- **替代方案：** 單一 seed（結果可能是偶然）；在 `run.py` 先彙總只存平均（無法回頭檢查離群值）。
## D054 — 2026-12-01 — Protocol 實作慣例：不可能的組合報錯、`on_evict(INVALID)` 回傳 false、測試直接讀文件表格
- **提出者：** 楊凱鈞
- **決定：** (1) `docs/protocols/<p>.md` 的每張表都要涵蓋所有「狀態 × op / 交易」組合；依 invariant 不可能發生的組合（例：MSI 的 `M` 收到 `BusUpgr`）在表中標「報錯」，程式拋 `ValueError`。未知的狀態、op、交易名稱也拋 `ValueError`。(2) `on_evict(INVALID)` 回傳 false、不報錯，因為 checker 每 cycle 對所有 line（含 `INVALID`）呼叫 `on_evict`（cache_and_bus.md §3.10）。(3) `tests/unit/test_<p>.py` 讀取 `<p>.md` 的 Markdown 表格逐列比對程式，並檢查表格涵蓋所有組合，讓「改一邊就改另一邊」由測試保證。MSI 的 `S` 寫入送 `BusUpgr`，依 PLAN S4 與 D038 的既有說法。
- **理由：** 不可能的組合若默默回傳某個值，protocol 或匯流排的 bug 會變成錯誤的狀態一路傳下去，到 checker 才發現；當場報錯最容易定位。表格完整列出所有組合，學生不必猜「沒寫的情況會怎樣」。測試讀文件可避免文件與程式各自修改後不一致（CLAUDE.md 要求一一對應）。
- **替代方案：** 不可能的組合回傳不變的狀態（較寬鬆，但隱藏 bug）；測試手寫一份期望值（與文件會各自漂移）。

## D055 — 2026-12-04 — 可插拔替換策略與更新時機（部分取代 D040）
- **提出者：** 謝旻晏（PR #15）、楊凱鈞（review）。
- **決定：** 保留真正的 LRU 為預設，Cache 可注入各自的 `ReplacementPolicy`。Snoop invalidate 呼叫 `on_remove`。Grant 時確實裝入新 line 才呼叫 `on_insert`，並由 Cache 標記該 way，第一次 hit 消耗標記。若只升級原有 line，則在 Hart 重試成功時呼叫 `on_access`。
- **取捨：** 由 Cache 依 grant 時的實際狀態判斷插入，避免排隊期間的 invalidate 讓一次存取被重複記錄或漏記。只升級原有 line 時，UI 所見的替換順序會維持原樣直到 stall 結束並完成 hit，取代 D040 在 grant 時立即移到 MRU 的規則。這個介面讓實驗能注入策略，YAML 選項與 PLRU 留在 M8.3。

## D056 — 2026-12-05 — PF-8：ECALL write 以 debug read 讀 buffer
- **提出者：** 楊凱鈞
- **決定：** 採 platform.md PF-8 選項 A。接上 cache 後，ECALL write 逐 byte 讀 buffer：本核 L1 有該 line 就讀本核；否則讀任何一核中 dirty（`on_evict` 為 true）的副本；都沒有才讀 DMEM。不上匯流排、不改 cache 狀態與替換順序、不計統計、不花 cycle。無 cache 模式（D058）仍直接讀 DMEM。`System.debug_read()` 用同一規則（不指定核），給 UI、測試與 golden model 比對最終記憶體。
- **理由：** 輸出是觀察用的，不該擾動被觀察的系統；`putchar` 的字元放在 stack 上，最新值幾乎一定還在本核的 dirty line，直接讀 DMEM 會印出舊值。
- **替代方案：** B. 把 buffer 當成一般 load 逐 byte 執行（真實，但印一行字就改變 cache 狀態、統計與 cycle 數）。

## D057 — 2026-12-05 — `system.protocol` 預設暫改為 MSI
- **提出者：** 楊凱鈞
- **決定：** M4.1 接上 cache 後，`system.protocol` 預設由 `MESI` 暫改為 `MSI`；選 `MESI` / `MOESI` 時 `System` 報「尚未實作」。M5.3 完成 MESI 後改回 `MESI`（新增一條決定取代本條）。
- **理由：** 目前只有 MSI 實作完成；維持 MESI 預設會讓預設 config、CLI 與所有沒寫 `protocol` 的情境檔都無法執行。
- **替代方案：** 維持 MESI、未實作就報錯（每個情境檔與測試都得明寫 `protocol: MSI`）；先做完 M5.3 再接 M4.1（M4.1 延後）。

## D058 — 2026-12-05 — Cache 接入方式：新增 `SnoopBus`，保留直接 Bus 作為無 cache 模式
- **提出者：** 楊凱鈞
- **決定：** (1) 窺探匯流排寫成新元件 `rvcoh/snoop_bus.py` 的 `SnoopBus`（一次一筆、round-robin、選中時依 cache_and_bus.md §3.7 一次完成）；原 `bus.py` 的 `Bus`（D032）保留為「無 cache」模式，給 golden model（PLAN §7 第 5 點）與既有的直接 DMEM 時序測試使用。(2) 以 Python 參數 `System(config, image, use_cache=False)` 切換，不新增 YAML 欄位；預設 `use_cache=True`。(3) 有 L1 時 `Hart.step()`（無時序的功能執行）會繞過 L1，因此報錯，只能用 `tick()`。(4) `SnoopBus` 在選中時直接讀寫 DMEM，不使用 DMEM 的 request generator（§3.2：atomic bus 下 DMEM 讀取時點不影響結果）。
- **理由：** golden model 只有測試需要，不必進 config 與 `runs.csv`；保留舊路徑讓既有的 D029～D032 時序測試原樣有效，cache 模式另外用手算的 cycle 數測試。直接 Bus 與窺探匯流排是兩種不同的硬體，分成兩個檔案各自好讀，不必在一個 class 裡用旗標分兩套流程。
- **替代方案：** YAML 欄位 `l1d.enabled`（情境也能關 cache，但多一個實驗參數）；拿掉直接 Bus（golden model 需另找參考，既有時序測試全部改寫）；把 `bus.py` 改寫成窺探匯流排（PLAN §3 原本的檔名，但無 cache 模式就沒有元件可用）。

## D059 — 2026-12-06 — config.md 以 M1.1 的實作定案（M0.8）
- **提出者：** 楊凱鈞
- **決定：** (1) config.md 的欄位表、預設值與驗證規則以 `config.py`（M1.1）為準，去掉「暫定」，並補上實作已有的型別規則（整數不接受 bool / 小數 / 字串、`check_invariants` 必須是 bool、根與 section 必須是 mapping）。(2) 不提供 `system.max_cycles`；platform.md PF-2 的 deadlock 判定標為尚未實作，上限放 config 欄位或 `run_headless()` 參數待實作時再定。(3) CFG-4 不做警告（`line_size` > 64、`c2c_latency` > `dmem.latency`），限制改寫在 S2 GUIDE 與 RQ1 README。(4) 指令 cycle 的 YAML 格式（ISA-5）移出 config.md，歸 M0.7。
- **理由：** M1.1 已實作並 review，文件應描述實際行為；沒有人使用的欄位與警告先不加。`max_cycles` 在 PF-2、CFG-3、PLAN §2.6 三處說法不一，等真正需要 deadlock 判定（headless / 實驗）時再一次定清楚，避免先加一個沒人讀的欄位。實驗掃參數時警告只會造成雜訊；padding 失效是 S2 / RQ1 的實驗設計問題，寫在那裡比較會被看到。
- **替代方案：** 現在新增 `system.max_cycles`（預設 1,000,000，符合 PF-2 原文，但目前沒有程式會用）；用 Python `warnings` 實作兩個警告；指令 cycle 格式留在 M0.8（M0.8 要等 ISA-5 才能完成）。

## D060 — 2026-12-07 — EBREAK 一律停止並拋錯（ISA-6）
- **提出者：** 吳宗喬
- **決定：** 不分 UI / headless，Hart 執行 EBREAK 時立即拋出既有 `RuntimeError`，包含 Hart ID / PC。PC 保留在該指令、不修改 registers / memory、不設定正常 exit、不計 retire；System 讓例外向呼叫端傳遞，不回滾已發生的 cycle 與操作。
- **理由：** 本專案的一般測資不以 breakpoint 作為正常控制流程，遇到時直接指出位置並中止，保持 emulator 簡單。不宣稱所有 EBREAK 都是 C 程式錯誤；這是本執行環境的政策。
- **替代方案：** ISA-6 原建議「UI 暫停可續跑、headless 報錯」已否決，原文以刪除線保留；本次不加入 debugger 或 semihosting。

## D061 — 2026-12-07 — 執行上限放 config，達上限未完成就報 timeout
- **提出者：** 吳宗喬
- **決定：** 新增 `system.max_cycles`（預設 `null` / Python `None` 不設上限，指定正整數才啟用），取代 D059 不提供此欄位及 PF-2 將超限視為 deadlock 的部分。`System.step()` 統一檢查：最後允許的 cycle 全部 Hart exit 就正常結束，否則拋既有 `TimeoutError`，包含全域 cycle、上限與未結束的 Hart ID / PC；不執行下一 cycle、不回滾狀態或統計。`run(steps)` 只管本次步進預算，分段執行不重置全域上限。
- **理由：** 上限跟情境 config 一起保存、方便重現；timeout 不代表已證明 deadlock。保留既有分段步進供 UI / CLI 使用，也不新增自訂例外或額外控制狀態。
- **替代方案：** 僅放執行函式參數（依使用者後續指示改為 config）；把每次 steps 用完都視為失敗（會破壞分段步進）。
- **否決的預設提案：** ~~預設 1000000 cycles。~~ 使用者指定預設不設上限，採 `None`，不以浮點 `inf` 儲存。

## D062 — 2026-12-08 — Hart 時序改為顯式狀態機；golden model 改為功能式（取代 D030、D031，修改 D058）
- **提出者：** 楊凱鈞（issue #24 選項 C）；D030 / D031 的提出者 wdfw 在 issue 中表示 generator 只是為了方便記錄執行狀態，同意 C。
- **決定：** (1) `Hart` 新增 `state`，值為 `IDLE`、`EXECUTE`、`WAIT_BUS`、`EXITED`；`tick()` 依 architecture.md §3.1 的狀態轉換表以 `if` 分支前進，不再使用 generator（取代 D030）。`exited`、`stalled` 改為由 `state` 推得的唯讀 property；`pending_result`、`remaining_cycles`、`pending_request` 保留，與 `state` 一起構成外部可直接讀取的完整執行狀態。(2) 無 cache 的 golden model 改為功能式：`System(use_cache=False)` 每個 cycle 依 Hart ID 呼叫 `step()`，每核跑完一整條指令；`Bus` 只剩立即讀寫 DMEM 的 `read` / `write` / `debug_read_bytes`，刪除 `MemoryRequest`、`DataMemory.request()` / `tick()`、Bus 的佇列與抖動（取代 D031；D029、D032 的直接 DMEM 時序不再存在）。(3) 沒有 L1 時 `tick()` 遇到 load / store 報錯，與有 L1 時 `step()` 報錯對稱。D058 其餘各點（SnoopBus、`use_cache` 參數、`step()` 有 L1 時報錯）不變，只是保留 `Bus` 的理由改為「golden model 的直接存取」，不再是「既有直接 DMEM 時序測試」。
- **理由：** 「指令在哪個階段」原本藏在 generator 停在哪個 `yield`，讀者要從四個欄位反推；`next()` / `send()` / `yield from` / `StopIteration` 對大二學生比 decorator 還陌生；`hart.py` 已達 400 行，M5 的 AMO / LR/SC 要加在同一段。狀態機可以直接顯示在 UI（「Hart 1：WAIT_BUS」），對應數位邏輯課的 FSM，表格一列對應程式一個分支。golden model 只比對最終記憶體（PLAN §7），本來就不需要時序；去掉後 Hart 只剩一條 L1 時序路徑，整個 `rvcoh/` 不再有 generator。
- **影響：** cache 模式的所有 cycle 數不變（two_harts 293、hello_harts 313）。golden model 的 cycle 只代表輪數（two_harts 122、hello_harts 160），`bus.latency_jitter` 與 `dmem.latency` 對它沒有作用；無 cache 時 seed 不再改變 race 結果，seed 影響 race 的測試只在 cache 模式（`test_race_jitter.py`）。原 D029～D032 的直接 DMEM 時序測試刪除，`test_timing.py` 改用 cache 模式驗證同樣的時間邊界。
- **替代方案：** A. 維持 generator、只補註解（不用改，但上述問題都在）；B. 只把 Hart 改成狀態機、保留直接 DMEM 時序（Hart 要多一個 `WAIT_MEM` 狀態和第二條記憶體路徑）。

## D064 — 2026-12-08 — UI 版面：3～4 核一核詳細 + 其他核摘要；L1 表格只列有效 line
- **提出者：** 楊凱鈞
- **決定：** (1) 1～2 核照 PLAN §4 草圖，每核一個詳細 panel 並排；3～4 核時選中的一核顯示詳細 panel（暫存器、L1 表格），其他核各一列摘要（狀態、pc），`Tab` / `1`～`4` 切換；右側 BUS 欄與下方 DMEM 不變。(2) L1 表格只列狀態不是 `INVALID` 的 line，加上本 cycle 剛變成 `INVALID` 的 line（高亮），放不下時捲動。(3) UI 進入點為 `python -m ui`，版面計算獨立成 `ui/layout.py`。
- **理由：** 1280×720 放 4 個完整 panel，每格只剩約 480×280，暫存器與 L1 表格都要大幅刪減；一核詳細能保留完整內容、字夠大，讓投影後排看得清楚。預設 L1 有 64 條 line，教學情境只碰其中幾條，列出全部會滿是 `I`；只列有效 line 讓 coherence 變化一眼可見，剛被 invalidate 的 line 保留一個 cycle，才看得到 `S` → `I`。
- **替代方案：** 2×2 格子（四核同時可見，但每格內容縮減）；4 欄並排（每欄約 240px，L1 表格放不下資料）；L1 表格固定列出全部 set 並捲動（位置固定，但大多是空的 `I`）；只列 C 變數所在的 line（貼近 GUIDE，但看不到 stack）。
- **取捨：** 一核詳細時看不到其他核 L1 的同時變化；coherence 的跨核關係由 BUS 欄的事件句子（M4.4）與摘要列補足，必要時再考慮選做的雙畫面模式（M8.1）。

## D065 — 2026-12-08 — UI 顯示 C 原始碼行：自寫 DWARF 5 行號表解析，ELF 加 `-g`
- **提出者：** 楊凱鈞
- **決定：** (1) C 程式另加 `-g -fdebug-prefix-map=<專案根目錄>=.` 編譯。(2) 新增 `rvcoh/debug_line.py`，自己解析 `.debug_line` 的行號程式，ELF loader 存成 `ELFImage.line_table`；只支援 DWARF 5 與 32-bit DWARF，同位址多列時取最後一列（同 `addr2line`）。(3) UI 在每個詳細的 Hart panel 裡放一個原始碼窗格，顯示目前行的前後幾行並高亮目前行，摘要列只顯示「檔名:行號」（M2.2 實作）。(4) 既有情境 ELF 在 M0.3 改用 xPack 重編時加 `-g`；沒有 `-g` 的 ELF 照常執行，UI 不顯示原始碼。
- **理由：** 學生寫的是 C，只看 pc 與反組譯很難對回程式；看得到「兩核同時停在 `counter++` 那行」，coherence 現象才接得上程式。自寫解析器與 D007「自寫 ELF loader 本身就是教材」一致，不多依賴、不多檔案，也不會像外部對照檔一樣忘了重產而對不上。`-g` 不改機器碼（已比對 `.text`），cycle 數與既有測試不受影響。
- **替代方案：** 編譯時用 `addr2line` / `objdump -l` 產生行號對照檔與 ELF 一起 commit（Python 端最簡單，但多一個檔案與編譯步驟，可能過期）；用 pyelftools（程式最少，但等於推翻 D007 不用 pyelftools 的部分）。顯示方式另考慮過共用一個大原始碼欄（要重排 D064 的版面）與只顯示「檔名:行號」（看不到上下文）。
- **限制：** `-O1` 下行號會跳動（迴圈、inline 函式），這是最佳化的正常現象，GUIDE 要提醒學生。

## D066 — 2026-12-08 — 規則主檔改為 `AGENTS.md`，`CLAUDE.md` 只引入它
- **提出者：** 楊凱鈞
- **決定：** 協作規則從 `CLAUDE.md` 移到 `AGENTS.md`，並更新反組譯指令與 golden model 說明；`CLAUDE.md` 只保留一行 `@AGENTS.md`。`AGENTS.md` 開頭註明它是人與各種 AI 工具共用的唯一規則檔，各工具自己的說明檔只引入它、不另寫規則。repo 內現行文件對規則檔的引用改為 `AGENTS.md`；DECISIONS 舊條目維持原文（`CLAUDE.md` 仍會引入新檔）。
- **理由：** 協作者使用不同的 AI 工具。把規則集中在 `AGENTS.md`，可讓支援該檔的工具直接讀取，同時讓 Claude Code 透過既有的入口載入同一份內容。[Claude Code 的匯入語法](https://code.claude.com/docs/en/memory#import-additional-files)
- **替代方案：** 只改名並依賴各版本直接載入 `AGENTS.md`；兩個檔案各放一份完整規則，需同步維護；讓每位協作者自行設定規則檔路徑。

## D067 — 2026-12-08 — L1 表格列出全部 line（取代 D064 第 (2) 點）
- **提出者：** 楊凱鈞
- **決定：** L1 表格依 set、way 順序列出每一條 line（含 `INVALID`），用 `PgUp` / `PgDn` 捲動。`INVALID` 的 line 位址與資料顯示 `--------`（它的 tag 與資料已無意義）；本 cycle 剛變成 `INVALID` 的 line 仍顯示原本的位址並加黃框。有變化的列被捲到畫面外時，表格最後一行以黃字標出上下各有幾列剛變化。D064 其餘各點（版面、3～4 核一核詳細）不變。
- **理由：** 位置固定，學生可以對照「位址 → set」的切法（cache_and_bus.md §2），看到 conflict 時同一個 set 的 way 被擠掉，也看得出 cache 有多少空位。只列有效 line 時，列的位置會隨 fill / evict 跳動，不容易對照。
- **代價與補救：** 預設 64 條 line，2 核的 panel 一次只顯示約 7 列，常要捲動；為了不漏看變化，畫面外有變化的列會在最後一行提示。
- **替代方案：** 維持 D064（只列有效 line + 剛 invalidate 的 line）。

## D068 — 2026-12-08 — UI：16 / 10 進位切換、cache miss 標示、race 以 lost update 偵測
- **提出者：** 楊凱鈞
- **決定：**
  1. `H` 切換暫存器與 L1 資料的顯示。10 進位為有號數（同 C 的 `int`），右對齊 8 個字元；超過 8 個字元的值（多半是位址）維持 16 進位、加 `0x` 並以灰色顯示。pc 與 line 位址永遠是 16 進位。
  2. Hart 等匯流排的整段時間，狀態顯示 `MISS`（line 不在 L1）或 `UPGRADE`（line 在、權限不足）並附位址；交易被選中後以 `bus_tx` 判斷，選中前以 line 是否在 L1 判斷。L1 表格中該 line 整列紅底。
  3. **可能的 lost update**：同一個 32-bit word 上，Hart A 的 LW → 其他 Hart 的 SW → Hart A 的 SW，會提示可能蓋掉別人的更新。Hart 寫入同一個 word 後會消耗自己先前的讀取紀錄。偵測在 UI 端依每個 cycle 的退休順序比對，紅底直到下一次寫入，標題列顯示最新提示及累計次數。
- **理由：** 10 進位讓學生直接對照 C 程式裡的數字（例如 counter 的值）；位址用 10 進位反而難讀，且會撐爆欄寬。miss 標示整段等待時間，慢速執行時看得到「卡住多久」。lost update 正是沒有鎖的 `counter++` 出錯的方式，可用存取順序提示；「兩核都碰同一個 word」這種寬鬆規則會把正確使用 lock 的程式、或單純的共享讀取也標成 race。
- **替代方案：** 10 進位一律顯示（位址也轉）並把暫存器改成 3 欄；無號 10 進位；只在 miss 發生的那個 cycle 閃一下；race 用「同一 word 被兩核存取且至少一方寫入」判斷；偵測到 race 時自動暫停（這次不做）。
- **限制：** 提示只比對 LW / SW 的存取順序，無法判定資料相依性。byte 或 halfword 寫入會清除該 word 的提示與最近整字寫入紀錄。偵測在 UI 端以狀態比對完成，Event（M4.4）完成後可改用存取事件。

## D069 — 2026-12-08 — L1 表格可切換「全部 line / 只列有效 line」（修改 D067）
- **提出者：** 楊凱鈞
- **決定：** 保留 D067 的「列出全部 line」為預設，另外按 `V` 切換成 D064 原本的「只列有效 line，加上本 cycle 剛變成 `INVALID` 的 line」。切換時捲動位置回到最上面；表格標題顯示目前模式（`all` / `valid only`）。兩種模式的高亮（黃框、紅底、空心色塊、race 標紅）都相同。
- **理由：** 全部 line 方便對照位址與 set、看出 conflict；只列有效 line 時表格短、不必捲動，適合專心看幾條共享 line 的狀態變化。兩種用途在不同情境都需要，由使用者切換最簡單。
- **替代方案：** 只保留其中一種（D064 或 D067）；依核心數自動選擇（2 核窄欄只列有效 line）——規則不直觀，學生會不知道表格為何變了。

## D070 — 2026-12-08 — UI：每個 Hart 分成 Hart 格與 L1 格（修改 D064）
- **提出者：** 楊凱鈞
- **決定：** 每個詳細顯示的 Hart 由一個 panel 改成兩格：Hart 格（狀態、pc、暫存器、C 原始碼）與 L1 格（L1 表格）。欄寬小於 700px（2 核）時上下排，Hart 格在上（固定 330px）、L1 格在下；欄寬 ≥ 700px（1 核，或 3～4 核時選中的那一核）時左右各半，Hart 格在左。C 原始碼窗格依 Hart 格剩下的高度顯示更多行。3～4 核的摘要列、右側 BUS 欄、下方 DMEM 不變（D064）。
- **理由：** 使用者要求把 Hart 與 cache 分開成兩格。2 核上下排時兩核的 L1 表格同高並排，比對同一條 line 在兩核的狀態最直接。1 核與 3～4 核的詳細欄寬達 968px，但 3～4 核時高度只剩約 400px（下方有摘要列），上下排會讓 L1 格只剩約 70px、放不下表格，所以改左右排。
- **替代方案：** 所有核一律上下排（3～4 核的 L1 格太矮）；所有 Hart 一排、所有 L1 一排（3～4 核時每格只剩約 240px，等於取代 D064 的一核詳細）；同一核左右排（2 核時變成四欄，L1 表格只放得下 1～2 個 word）。

## D071 — 2026-12-09 — UI 入口用 tkinter，編譯單一 C 檔到 `build/`
- **提出者：** 楊凱鈞
- **決定：**
  1. `python -m ui` 不帶參數時開啟 tkinter 入口（`ui/launcher.py`）；帶 ELF 參數時照舊直接開 pygame。模擬時入口隱藏，關掉 pygame 視窗後回到入口。
  2. 使用者一次載入**一個** `.c` 檔，與 runtime 一起用 platform.md §1 的參數編譯；也可直接選現成 `.elf`。輸出到 `build/<名稱>.elf`。
  3. config 表單列出 config.md §1 的每個欄位，驗證一律交給 `rvcoh/config.py`；另存 YAML 時寫出**全部**欄位，單獨一份檔案就能重現設定。大小欄位顯示成 `16 B` / `1 KiB`，寫入 YAML 時轉成 CFG-1 的寫法。`num_cores` 只能選 1～4（UI 上限，D021）。
  4. GCC 路徑、上次的程式與表單的值記在 `build/launcher.json`（git 忽略），不放進專案設定。
- **理由：** tkinter 是 Python 內建，有現成的檔案對話框、下拉選單與可捲動文字框；用 pygame 自己畫輸入框與檔案選擇，程式碼多很多，也更難讓學生看懂。驗證只寫一份，表單、YAML 和 headless 實驗的錯誤訊息才會一致。只收一個 C 檔，與現有情境（一個 `main.c`）的做法相同，介面與錯誤訊息最簡單。
- **替代方案：** pygame 畫入口畫面；可選多個 `.c` 檔；表單只在記憶體中、不讀寫 YAML；ELF 輸出在 C 檔旁邊（會弄髒 `programs/`，且要決定是否 commit）。
- **限制：** tkinter 與 pygame 都沒有開 DPI 感知，高 DPI 螢幕上由 Windows 放大，看起來略糊，但兩個視窗的大小一致。

## D072 — 2026-12-10 — 研究問題改為模擬器驗證；A 擴充、lock / barrier、S3、RQ3、RQ4 移到選做
- **提出者：** 楊凱鈞
- **狀態：** 草稿，一位 reviewer 同意後即可合併（同一般 PR 的規則）。編號暫用 D072（D071 已由 #38 使用），撞號時後合併的人改用下一個編號。
- **決定：**
  1. PLAN §1.4 的研究問題改為「模擬器驗證」，分兩部分。**正確性驗證**（VAL-1～VAL-5）：golden model 一致、checker 零違規、轉移表逐列符合規格、miss 分類與手算一致、統計交叉檢查成立；彙整成一張通過表（M7.7）。D076 再加入 VAL-6、VAL-7，並把正確性驗證分成四層。**趨勢驗證**：保留 RQ1（false sharing）、RQ2（protocol 比較，只用 S4、S5 的程式）、RQ5（L1 容量與 miss 組成），每個 RQ 先寫下預測與出處，只判斷方向是否一致。
  2. RQ3（lock 寫法）與 RQ4（核心數擴展）移到 M8 選做。RQ1、RQ2、RQ5 沿用原編號，不重新編號，避免改動 cache_and_bus.md、metrics.md 與舊決策中的引用。
  3. A 擴充（LR/SC、AMO，M5.1）、`rvcoh.h` 的 lock / barrier（M5.2）與 S3（M6.3）移到 M8 選做，追蹤表狀態改為 `暫停`、保留原編號。M5 只剩 MOESI（M5.4）。主線 ISA 為 RV32IM（含已實作的 FENCE）。
  4. 編譯參數維持 `-march=rv32ima`，已 commit 的 ELF 不必重編；主線程式不使用 `__atomic` 與 A 指令，誤用時 decoder 會報不支援的指令。
  5. isa.md 的 ISA-2～ISA-4、ISA-7 與 platform.md 的 PF-1b、PF-3、PF-4 的規格維持定案（D073、D074），只是實作改為選做；之後要做 A 擴充時直接照規格實作，不必再討論。
- **理由：** 截至 2026-12-10，M7 完全沒開始，M5.1、M5.2 是最長的依賴鏈（A 擴充 → lock / barrier → S3 / RQ3）。正確性驗證大部分已經有測試，只差彙整；RQ1、RQ5 不需要 A 擴充，RQ2 只差 MOESI。縮減後主線剩 MOESI、`run_headless`、情境與驗證，可以平行分工。驗證也比「量化效能」更符合本專案的定位：模擬器時序是簡化的，本來就只能做相對比較（PLAN §1.4 限制）。
- **影響：**
  - 需要跨核同步的程式（例如 S5 的生產者 / 消費者）改用一般 load / store 的旗標同步。這在本模擬器是正確的：記憶體模型是 sequential consistency（D002：in-order、無 store buffer、atomic bus）。具體寫法在做 S5 時決定並寫進該情境的 GUIDE。
  - golden model（PLAN §7 第 5 點）在主線只適用於各核只寫自己區域、或以旗標同步的程式；「lock / AMO 保護的計數器」要等 A 擴充。
  - PLAN §1.2 的 RV32IMA、§1.5 的範圍、§6 的 M5～M8 內容與完成條件一併修改。
- **替代方案：** (a) 維持 RQ1～RQ5：工作量最大，M5.1 → M5.2 → RQ3 的依賴鏈難以在期限內完成。(b) 只砍 RQ3、RQ4，保留 A 擴充與 S3：S3 是很好的教學情境，但只為一個情境做 11 條指令、4 項 ISA 決定與 lock / barrier，成本太高；主線完成後仍可在 M8 補做。(c) 整個 M7 刪除、只做教學：失去「畫面上看到的現象可信」的證據，報告缺少驗證段落。

## D073 — 2026-12-10 — platform.md 全部定案：PF-1b、PF-3、PF-4 照原建議
- **提出者：** 楊凱鈞（照文件原建議定案，M0.6）
- **決定：** (1) PF-1b：`mark_begin` / `mark_end` 用 rvcoh 自訂的 `a7 = 0x1000` / `0x1001`，`a0` = 標記編號。(2) PF-3：`spin_lock_tas`、`spin_lock_ttas` 用 `__atomic_exchange_n`，`spin_lock_lrsc` 用 inline asm 的 `lr.w` / `sc.w`，`spin_unlock` 用 `__atomic_store_n`（表格見 platform.md）。(3) PF-4：sense-reversing centralized barrier，計數器與 sense 旗標各佔一個 64-byte 區塊。三項都在 M5.2 實作。PLAN §2.3、§2.5 縮成摘要，以 platform.md 為準。
- **理由：** 三項都有寫好的建議且沒有人提出異議；它們只影響尚未開始的 M5.2，先定案可以讓 M0 結案，實作時不必再討論。大編號不會和 Linux 呼叫衝突；LR/SC 用 inline asm 是因為 `__atomic_compare_exchange` 產生的序列依 GCC 版本而變。
- **替代方案：** 留到 M5.2 開工時再決定（M0 無法結案）；標記改用 CSR 讀 cycle（本專案不做 CSR）。

## D074 — 2026-12-10 — isa.md 全部定案：ISA-2～ISA-4、ISA-7 照原建議，ISA-5 照現有實作
- **提出者：** 楊凱鈞（M0.7）
- **決定：** (1) ISA-2：reservation 範圍是一條 cache line；本 hart 執行 SC、該 line 被其他核 invalidate 或被 evict、本 hart 對其他位址再做 LR 時失效；SC 時已失效就立即失敗、不上匯流排。(2) ISA-3：LR 當一般讀（`op="read"`）。(3) ISA-4：AMO 一律以 `op="write"` 存取，取得權限後在同一 cycle 完成讀–改–寫。(4) ISA-7：golden model 以 line 大小的位址範圍當 reservation，其他 hart 寫入該範圍即失效。(5) ISA-5：逐指令 cycle 表就是 `rvcoh/config.py` 的 `INSTRUCTION_CYCLES`（原名 `STUB_INSTRUCTION_CYCLES`，不再是暫用），每條 1 cycle；**不提供 YAML 欄位**。
- **理由：** (1)～(4) 有寫好的建議，只影響 M5.1，先定案讓 M0 結案。(5) 照現有實作：沒有任何情境或實驗需要改指令耗時；PLAN §8 的延遲敏感度測試改的是 `dmem.latency` 等 config 欄位。少一個 YAML 欄位，config 表單、驗證與文件都比較簡單；真的需要時在 Python 改 `hart.instruction_cycles`，或另開決策加欄位。
- **替代方案：** ISA-3 讓 LR 直接要求寫入權限（SC 必定 hit，較接近真實實作，但 protocol 要多一種 op）；ISA-5 開一個 `instructions:` YAML section（mnemonic → cycles），要多寫驗證與表單，目前沒有使用者。

## D075 — 2026-12-10 — M0 收尾：Event 欄位移到 M4.8；不做 `tools/build_programs.py`
- **提出者：** 楊凱鈞
- **決定：** (1) M0.5 原本包含「architecture.md 的 Event 欄位」。`events.py` 已拆為 M4.8（見追蹤表），Event 欄位改由 M4.8 實作時寫進 architecture.md；M0.5 以「architecture.md 與現有實作一致」結案。(2) README 與 PR 模板原本預告由 `tools/build_programs.py` 統一編譯所有程式，這支腳本不做；每支程式依自己的 `GUIDE.md` 重編（AGENTS.md 本來就這樣規定），PR 模板的檢查項目跟著改。
- **理由：** (1) 先寫欄位、之後才實作，欄位很可能要改；和 `events.py` 一起設計比較準。(2) 各測資的編譯參數不同（例如 rv32im 用 `-march=rv32im`、matmul 另編 `race.elf`），GUIDE 已經寫清楚；統一腳本要另外維護一份清單，好處不大。
- **替代方案：** 現在先猜 Event 欄位（之後很可能要改）；寫 `build_programs.py` 讀取各 GUIDE 的指令（要解析 Markdown，不直白）。

## D076 — 2026-12-10 — 正確性驗證分四層，新增 VAL-6 故障注入與 VAL-7 隨機壓力測試加涵蓋率
- **提出者：** 楊凱鈞；VAL-6 (b) 與 VAL-7 的方法來自張毓倫的 #40
- **狀態：** 草稿，隨 D072 一起，一位 reviewer 同意後即可合併。
- **決定：**
  1. PLAN §1.4 A 的正確性驗證分成四層：判斷依據可信（VAL-1、VAL-6）、實作符合規格（VAL-3～VAL-5）、測得夠深（VAL-7）、報告用的執行沒有出錯（VAL-2）。
  2. 新增 **VAL-6 checker 故障注入**：植入錯誤資料與 protocol bug（測試用的 protocol 類別），每一個都必須被 checker 抓到。
  3. 新增 **VAL-7 隨機壓力測試與轉移表涵蓋率**：4 核隨機、混合寬度的存取集中在少數共享 line，用很小的 L1 並開啟抖動，checker 零違規；`docs/protocols/<p>.md` 中每個可達且非「報錯」的列至少要跑到一次。涵蓋率表保留零次列，README 說明排除理由；可達的零次列列為覆蓋缺口。涵蓋率在測試裡記錄，不改 `rvcoh/`。
  4. VAL-2 的參數掃描加入 line size。litmus 測試只當補充，若採用須讓各核錯開起跑，並確認所有允許的結果都出現過。
  5. 追蹤表新增 M7.8（VAL-6、VAL-7），以 #40 為基礎；M7.7 輸出通過表與涵蓋率表。
- **理由：** D072 的 VAL-1～VAL-5 只用真正的 C 程式。這些程式的存取模式溫和、競爭少，checker 零違規的說服力有限，而且沒有證明 checker 本身會抓錯。#40 的隨機壓力測試與故障注入補上這兩點，但「跑了很多 cycle」不等於「跑到了各種情況」：檢查 #40 時發現，SB litmus 在 20 個 seed × 3 組 cache 參數下，16 組結果全部是 `(1, 1)`，只測到一種交錯。所以用轉移表涵蓋率來衡量「測得夠深」：它和 VAL-3 的規格表同一張，報告裡可以直接寫成「N 列中跑到 N 列，零違規」。
- **替代方案：** (a) 只用 D072 的 VAL-1～VAL-5：成本最低，但無法回應「checker 會不會根本沒在檢查」「測試是不是沒跑到少見的情況」。(b) 只用 #40 的手寫程式：抓 bug 的能力較強，但沒有驗證 demo 與 RQ 實際跑的 C 程式，也沒有經過編譯器與 ELF 流程。(c) 對轉移表每一列自動產生 bug 版本並計算 mutation score：最嚴謹，但工作量較大，列為 M8 選做。

## D077 — 2026-12-10 — MET-8：不加量測區段（ROI）
- **提出者：** 楊凱鈞
- **決定：** 驗證實驗只量整次執行（reset 到模擬停止），不加 ROI 標記與 `roi.*` 欄位。metrics.md 改為定稿。
- **理由：** D072 後的驗證只做相對比較與趨勢判斷；同一個 workload 在各組參數下的 `crt0` 與初始化成本相同，比較時會互相抵銷。workload 的主迴圈寫長一點，就能讓初始化的比例變小。ROI 需要新的 ecall、Hart 與 Stats 的快照邏輯，以及 platform.md 的編號，成本不小。
- **替代方案：** 加 ROI（數字較乾淨，但要改 hart、stats、platform.md）。若之後的 RQ 真的需要，只新增欄位，不改既有欄位。

## D078 — 2026-12-10 — 實驗的執行方式：`run_to_end()` 不拋錯、workload 參數用 ELF 中的具名全域變數
- **提出者：** 楊凱鈞
- **決定：**
  1. `System.run_to_end()` 執行到全部 exit；達到 `system.max_cycles` 時吞掉 TimeoutError，回傳未完成的結果（`finished = False`，MET-9）。`run_headless(config, image) -> System` 建立 System 並呼叫它。參數是 `ELFImage` 而不是路徑，回傳 System 而不是 Stats（PLAN §2.7 原寫 `run_headless(config, elf_path) -> Stats`），實驗才能先設定參數，也能用 `debug_read()` 檢查結果。
  2. workload 的參數（迭代次數、陣列大小…）寫成 `volatile int param_<名稱> = <非 0 初值>;`。`experiments/common.py` 的 `set_param()` 在建立 System 之前修改 ELF 映像中的初值，同一支 ELF 可以跑多組參數，不必重編、不必 commit 多支 ELF。
  3. `runs.csv` 在 MET-6 的欄位前加上 `workload`、實驗自訂的標籤欄與 `param.*`，最後加 `exit_codes` 與 `cross_check_errors`。
- **理由：** (1) 掃描時一個執行卡住不應中斷整批；MET-9 已定義未完成的列怎麼處理。(2) 改映像而不是改 DMEM，checker 的影子記憶體才會一致（STATUS「直接改 DMEM 不會同步 Checker」）。初值不可為 0，否則變數在 `.bss`、ELF 檔裡沒有它的 bytes。
- **替代方案：** (a) 每組參數用 `-D` 重編一支 ELF：簡單直白，但 RQ 掃描要 commit 很多 ELF。(b) 由 config 傳參數給程式（例如放在暫存器）：要改 platform.md 的啟動慣例與 crt0。(c) `run_headless()` 照原規格回傳 Stats：VAL-1 需要 System 才能讀記憶體。

## D079 — 2026-12-10 — M7.8 的做法：涵蓋率的目標列、mutant 取代所有地方的 protocol、以正確 protocol 判斷 bug 是否觸發
- **提出者：** 楊凱鈞；故障注入與隨機壓力測試的方法來自張毓倫的 #40
- **決定：**
  1. **涵蓋率的目標**是規格表中「可能發生的列」：不含標為「報錯」的列，也不含 snoop 與 evict 表中狀態為 `I` 的列（cache 沒有該 line 時不會詢問 protocol）。checker 自己的詢問與 debug read 不計入，它們不是 protocol 事件。
  2. **mutant 取代所有地方的 protocol，包括 checker 內部**，與真的寫錯 protocol 檔的情況相同；通過表記錄是哪一種檢查抓到的。
  3. **判斷 bug 是否觸發**：mutant 在被改的列第一次被用到前與正確 protocol 完全相同，所以用正確 protocol 跑同一組設定與 seed 的涵蓋率來判斷。通過表分開列出「沒觸發」與「觸發了卻沒抓到」。
  4. 壓力測試的 L1 配置包含 32 與 64-byte line（D076 要求的 line size 掃描）；三個 protocol 使用同一批隨機程式。
  5. **不納入 #40 的 litmus 測試**（理由見 D076）。
  6. 發現 checker 看不到「留在 cache 裡、從未被讀到的舊資料」（MOESI `O` 不供應的 mutant 有 1 次觸發後沒被抓到）。**本次不修改 checker**，改在 VAL-7 壓力測試中（`experiments/` 內）每個 cycle 檢查「每條有效 line 都等於影子記憶體」：它抓得到那一次，而正確的 protocol 在 600 次、約 155 萬個 cycle 中都是 0。是否把它升級為 checker 的正式檢查，另行決定。
- **理由：** (1) 不可能發生的列放進目標，涵蓋率永遠到不了 100%，數字會失去意義。(2) 只在 cache 與匯流排換掉 protocol、checker 保留正確的版本，會高估 checker 的能力，因為真實的 protocol bug 也會改變 checker 推導出的 invariant。(3) 若只看「抓到幾次」，沒觸發的執行會被誤當成 checker 漏看。(6) 加強 checker 會改變 cache_and_bus.md §3.10 的規格，屬於設計變更，需要另外討論。
- **替代方案：** (a) 涵蓋率以全部列為目標，在報告中解釋差額。(b) checker 保留正確的 protocol（較容易抓到 bug，但不代表真實情況）。(c) 每個 mutant 只跑到第一次被抓到為止（較快，但看不出偵測率與漏看）。

## D080 — 2026-12-10 — checker 每 cycle 檢查每條有效 cache line 的內容（取代 D079 第 6 點的待決定）
- **提出者：** 楊凱鈞
- **決定：** `Checker.check_states()` 在 Single-Writer 與「最多一個 owner」之外，加上第 3 條 invariant：每個 cache 中每條不是 `INVALID` 的 line，內容都必須等於影子記憶體中同一段位址的 bytes。違規時拋 `CoherenceViolation`，訊息列出 cycle、hart、line 位址、狀態與第一個不同的 byte。這條檢查與既有檢查一樣由 `system.check_invariants` 控制，不改任何 cache、匯流排或時序。M7.8 壓力測試中原本放在 `experiments/` 的嚴格檢查因此移除。
- **理由：** M7.8 的故障注入發現，load 的值檢查只看得到被讀到的 bytes：MOESI「`O` 不供應」的 mutant 有 1 次讓 cache 裡留下舊資料，但沒有 load 讀到，checker 沒有報錯（D079）。對教學模擬器而言，UI 會直接顯示 cache 內容，舊資料即使不影響程式結果也會誤導學生。這條檢查不依賴 protocol 介面，所以也不受「判斷依據與被檢查的程式同源」的影響。在加入 checker 之前，它在實驗端對 600 次壓力測試、約 155 萬個 cycle 檢查過，正確的 protocol 下一次都沒有違反。
- **影響：** 每 cycle 多比對一次所有有效 line 的內容，多核、大 L1 的 headless 實驗會變慢；需要時可關掉 `check_invariants`。`test_system_monitoring.py` 中「竄改 cache 資料」的測試，現在在同一個 cycle 就被抓到，不必等到 load；load 本身的值檢查另以測試覆蓋。
- **替代方案：** (a) 維持只在實驗端檢查：教學情境、UI 與 C 程式的掃描都不受保護。(b) 只在執行結束時比對一次：抓不到中途出現、之後被覆蓋的舊資料。

## D081 — 2026-12-10 — 等匯流排時不允許 `Hart.reset()`；#23 review 的其他兩點照規格修正
- **提出者：** 楊凱鈞（#23 review，2026-12-07）
- **背景：** 修正最早在 2026-12-08 寫好，當時暫定編號 D063，但沒有推上 GitHub；#25 改成狀態機後在新的 main 上重做，依「只追加」改用下一個空號（D080 已由 #50 使用）。D063 從未使用。
- **決定：**
  1. Hart 在 `WAIT_BUS` 時呼叫 `reset()`，拋 `RuntimeError`（含 Hart ID / PC），不改任何狀態；其他狀態照常 reset。D006 的「重設／後退一步」本來就是建立新的 `System`，不依賴單核 reset。`BusRequest.cancelled` 因此沒有用處，一併刪除（SnoopBus 與 UI 的 BUS 面板不再檢查它）。
  2. `Hart` 的 `stats` 與 `classifier` 必須一起給或都不給，否則建構時拋 `ValueError`。
  3. 達 `system.max_cycles` 後 `System.step()` 不再前進，全部 Hart 已 exit 時也一樣（照 D061、CFG-3 的文字）。
- **理由：** (1) 請求在入列時已計入 `misses` / `upgrades` 與 Stats 的排隊時間，被選中後也已改變 cache 狀態並佔住匯流排。中途取消會讓 Stats 的 `queued_at` / `selected_at` 殘留，交叉檢查 1 不成立（實測：被選中後 reset，`hits + misses + upgrades != loads + stores`）。目前沒有需要中途 reset 的使用者，報錯最簡單，也讓誤用當場現形。(2) 只給 classifier 時，第一次存取就 `AttributeError`；只給 stats 時，miss 沒有分類，交叉檢查 1、2 不成立。(3) 原本全部 exit 後直接呼叫 `step()` 仍會超過上限，與規格文字不符。
- **替代方案：** 新增 `SnoopBus.cancel()` 與 `Stats.record_cancelled()`，並在 metrics.md 加取消計數（支援中途 reset，但多一個欄位與交叉檢查要講解）。

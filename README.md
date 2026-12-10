# rvcoh：RISC-V 多核心 L1 Cache Coherence 教學模擬器

多顆 RV32IM 核心跑 C 程式（GCC → ELF），每核一個 private L1 D-cache，透過 snooping bus 維持 coherence（MSI / MESI / MOESI），用 pygame 逐 cycle 顯示 cache 狀態與匯流排訊息。同一個模擬器也以無畫面模式驗證自己的正確性，並確認量測趨勢與教科書的預測一致（PROJECT_PLAN §1.4）。

- 整體規劃：[docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md)
- 目前進度：[docs/STATUS.md](docs/STATUS.md)
- 協作規則（分支、PR、追蹤表）：[AGENTS.md](AGENTS.md)「Git 與協作規則」

---

## 1. 需要安裝什麼

| 工具 | 版本 | 用途 |
|---|---|---|
| Python | ≥ 3.10（D016） | 模擬器、測試、實驗 |
| Git | 任一近期版本 | 版本控制 |
| xPack GNU RISC-V Embedded GCC（`riscv-none-elf-gcc`） | 專案以 15.2.0-1 驗證過 | 把 `programs/` 的 C 程式編成 ELF（D007） |

只跑模擬器與測試的話**不需要** GCC：編好的 `.elf` 已經 commit 在 repo 裡。要修改或新增 `programs/` 的 C 程式時才需要。

以下指令以 Windows PowerShell 為準，在專案根目錄執行。

## 2. Python 環境

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

- 做研究實驗（`experiments/`）要畫圖時，改裝 `python -m pip install -e ".[dev,exp]"`（多裝 matplotlib）。
- `Activate.ps1` 被擋（「因為這個系統上已停用指令碼執行」）時，先執行一次
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`，再重新啟用。
- 之後每開一個新終端機，都要先 `.venv\Scripts\Activate.ps1`。

**確認：**
```powershell
python -m pytest -q
ruff check . ; ruff format --check .
```
測試全部通過、ruff 沒有錯誤即可。

## 3. 安裝 xPack RISC-V GCC

1. 到 [xpack-dev-tools/riscv-none-elf-gcc-xpack 的 Releases](https://github.com/xpack-dev-tools/riscv-none-elf-gcc-xpack/releases) 下載 `xpack-riscv-none-elf-gcc-<版本>-win32-x64.zip`。專案以 **15.2.0-1** 驗證過，建議用同一版。
2. 解壓縮到不含空白與中文的路徑，例如：
   ```
   C:\xpack\xpack-riscv-none-elf-gcc-15.2.0-1\
   ```
3. 把裡面的 `bin` 加進使用者的 PATH：
   ```powershell
   $bin = "C:\xpack\xpack-riscv-none-elf-gcc-15.2.0-1\bin"
   [Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$bin", "User")
   ```
   也可以從「設定 → 系統 → 系統資訊 → 進階系統設定 → 環境變數」手動加入。
4. **關掉所有終端機（含 VS Code）再重開**，PATH 才會生效。
5. 確認：
   ```powershell
   riscv-none-elf-gcc --version
   ```
   第一行應包含 `xPack GNU RISC-V Embedded GCC` 與版本號 `15.2.0`。

macOS / Linux：同一個 Releases 頁面有 `darwin-*` / `linux-*` 的壓縮檔，解壓後把 `bin` 加進 PATH 即可。

> 注意：其他發行版的 RISC-V GCC（例如 WSL 的 `riscv64-unknown-elf-gcc`）指令名稱與預設 multilib 都不同，產出的 ELF 也可能不一樣。專案統一用 xPack 的 `riscv-none-elf-gcc`。

### 試編一支程式
編譯參數見 PLAN §2.5。下面把 `two_harts` 編到**暫存路徑**，不要蓋掉 repo 裡的 `.elf`——整合測試檢查了這些 ELF 的 cycle 數，換編譯器重編可能讓測試失敗：

```powershell
riscv-none-elf-gcc -march=rv32ima -mabi=ilp32 -O1 -ffreestanding -nostdlib `
  -msmall-data-limit=0 -mno-relax -I programs/runtime -T programs/runtime/link.ld `
  programs/runtime/crt0.S programs/runtime/mini_lib.c programs/scenarios/two_harts/main.c `
  -o $env:TEMP/two_harts.elf
python -m rvcoh run $env:TEMP/two_harts.elf --config programs/scenarios/two_harts/config.yaml --steps 4096
```
最後一行應印出 `[hart 0] My Hart ID: 0`、`[hart 1] My Hart ID: 1` 與 `Program exited: all Harts finished.`。

每支程式的完整編譯指令寫在它的 `GUIDE.md`（D075）。

### 裝好之後
在 [PROJECT_PLAN.md](docs/PROJECT_PLAN.md) §6.1 追蹤表 M0.4 的「備註」登記你的名字與 `riscv-none-elf-gcc --version` 的版本，讓大家知道誰的環境可以重編 ELF。

## 4. 執行模擬器

```powershell
python -m rvcoh run <檔案.elf> --config <config.yaml> --steps <cycle 上限>
python -m rvcoh disasm <檔案.elf>
```

範例程式與說明在 `programs/scenarios/<情境>/` 與 `programs/isa_tests/`，每個資料夾的 `GUIDE.md` 有執行指令與預期輸出。

### UI 入口（建議從這裡開始）

```powershell
python -m ui
```

會開啟一個設定視窗：

1. **Scenario**：選一個情境，會自動帶入它的 `main.c` 與 `config.yaml`。也可以在 **Program** 選任何 `.c` 檔，或直接選已編好的 `.elf`（不編譯）。
2. **GCC**：留空就用 PATH 上的 `riscv-none-elf-gcc`；找不到時按 `Browse...` 選 `riscv-none-elf-gcc.exe`（例如 `C:\xpack\xpack-riscv-none-elf-gcc-15.2.0-1\bin\`）。
3. **config 表單**：每個欄位對應 `docs/config.md` 的一列。`Load YAML...` 載入、`Save YAML...` 另存（寫出全部欄位）、`Defaults` 回到預設值。
4. **Compile** 只編譯；**Compile and run** 編譯後開啟 pygame 畫面。GCC 的錯誤（紅）與警告（橙）顯示在下方訊息框，config 不合法時也會在這裡說明。關掉 pygame 視窗會回到入口，可以改設定再跑一次。

編譯結果放在 `build/<名稱>.elf`；GCC 路徑、上次的程式與表單的值記在 `build/launcher.json`（都不進 git）。

手動驗證入口：
- 選 `two_harts` → `Compile and run`，確認 pygame 畫面出現兩個 Hart；關掉後入口重新出現，表單的值不變。
- 把 `protocol` 改成 `MESI` 再跑一次，確認 L1 狀態出現 `E`。
- 在 `main.c` 故意刪掉一個分號（記得改回來）→ `Compile`，確認訊息框出現紅色的 `error:` 行與行號。
- 把 `l1d.size` 設為 `64 B`、`line_size` 設為 `64 B`（assoc 2）→ `Compile and run`，確認訊息框顯示 `l1d.size must hold at least one set`，不開 pygame。
- 各按一次 Program 與 GCC 的 `Browse...`、`Load YAML...`、`Save YAML...`（存到 `build/`），確認對話框能開啟、選的檔案會填入或載入。
- 關掉入口再執行 `python -m ui`，確認程式、GCC 路徑與表單的值都還在。

### 直接開 pygame 畫面

```powershell
python -m ui programs/scenarios/two_harts/main.elf --config programs/scenarios/two_harts/config.yaml
```

請在專案根目錄執行：ELF 裡的 C 原始碼路徑是相對於專案根目錄的（ELF 要用 `-g` 編譯才看得到 C 原始碼，見 `docs/platform.md`）。

要檢查原始碼窗格，可執行 `python -m ui tests/fixtures/debug_line/main.elf`，按 `Space` 單步到 PC `0x00000014`，確認窗格高亮 `main.c` 第 15 行。

按鍵：`Space` 單步、`Enter` 連續執行／暫停、`B` 後退一個 cycle、`R` 重設、`+` / `-` 調速度（0.0001～100 倍，1 倍 = 每秒 30 cycles）、`Tab` / `1`～`4` 選核、`PgUp` / `PgDn` 捲動 L1 表格、`H` 切換 16 / 10 進位、`V` 切換 L1 表格列出全部 / 只列有效 line、`Esc` 離開。

模擬器報錯時會停在出錯的 cycle。按 `B` 回到上一個 cycle，或按 `R` 重設。

用上面的 two_harts 指令啟動後，可按 `PgDn` 捲動 L1 表格，捲到底後再按 `PgUp` 確認能往回捲動。按 `Space` 單步執行記憶體存取，確認變化的列有黃框，畫面外的變化會列在表格底部。

按 `H` 確認暫存器與 L1 資料可切換進位，按 `V` 確認表格可切換列出全部或有效 line。單步遇到 L1 miss 時，Hart 標題會顯示 `MISS` 與等待的位址。

版面驗證：用 `two_harts` 的設定啟動，確認每核的 Hart 格在上方、L1 格在下方。用單核原始碼測資啟動時，兩格應左右排列，單步時目前的原始碼行仍會高亮。

### BUS 與 DMEM 面板

- **BUS**：顯示目前交易及其位址、發起 Hart、資料來源、預計完成 cycle、下一輪排隊順序與最近六筆「交易開始」。若只有權限升級（BusUpgr）則不搬資料；快取供應寫成 `Hn L1 (snoop)`。這是交易摘要，不是每個 Hart 的完整 snoop 歷史。
- 關閉 cache 的功能式參考模式直接存取 DMEM；BUS 不顯示虛構的 snoop 或等待。
- **DMEM**：`Stored` 是主記憶體存的值；`Latest` 是考慮 dirty L1 的最新值，右側以 `image.symbols` 標示 C 全域變數名稱。兩者不同時，最新值顯示黃色。兩欄都只讀，不會產生 bus 交易或改變 LRU。
- 啟動時自動跳到第一個 C 資料變數所在的頁；`[` / `]` 翻 DMEM 頁（每頁十二個 32-bit 字），`Home` 回到資料起始頁。原本的 `PgUp` / `PgDn` 仍只捲 L1；`H` 也會切換 DMEM 的數值進位，位址固定十六進位。
- 用 `two_harts` 單步可看由 DMEM 或其他 Hart 提供資料；按 `B` 回上一步時，BUS 歷史一起重建，按 `R` 清空 BUS 歷史。

## 5. 常見問題

| 狀況 | 解法 |
|---|---|
| `riscv-none-elf-gcc` 找不到 | PATH 沒加對，或加完沒有重開終端機；用 `$env:Path -split ";"` 檢查 |
| `Activate.ps1` 無法執行 | 見 §2 的 `Set-ExecutionPolicy` |
| `python -m rvcoh` 說找不到模組 | 沒有啟用 `.venv`，或沒有在專案根目錄執行 `pip install -e` |
| 換了 GCC 版本後測試的 cycle 數對不上 | 不同 GCC 產出的指令不同；不要 commit 自己重編的 `.elf`，除非該 PR 本來就要更新 ELF 與期望值 |

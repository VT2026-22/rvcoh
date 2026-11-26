# Emulator 架構：目前的功能模型

> **狀態：初版，待 review。** 本文件描述已實作的 System 整合（D027），不是 PROJECT_PLAN §2.1 的未來 cycle / cache / bus 模型；Event 欄位與事件收集尚未定義。

## 1. 責任與資料流

```text
main：讀取 config 與 ELF
  ├─ Config / load_config() → Config
  ├─ ELFLoader.parse()      → ELFImage
  └─ System(config, image)
       ├─ IMEM（所有 Hart 共用）
       ├─ DMEM（所有 Hart 共用）
       └─ Hart 0 … N-1（各自 registers、PC、exit / stall 狀態）
            ↑
       System.run(steps) → System.step() → Hart.step()
```

- **main：** 解析 CLI、讀取檔案、建立 System 並呼叫 `run()`；只讀取狀態顯示結果與轉換 process exit code，不建立 memory / Hart、不安排指令執行。
- **ELFLoader / ELFImage：** 解析 entry、segments、binary、symbols；`load_into()` 檢查目的位址、容量與 stack 預留空間，再載入與清零 BSS。詳見 [platform.md §6.1](platform.md#61-elf-loader-與目前-cli)。
- **System：** 持有 `config`、`image`、`imem`、`dmem`、`harts`；不讀檔、不 print、不依賴 CLI / UI。建構時載入 ELF 一次，再依平台規格 reset 各 Hart。
- **Hart：** 一次 `step()` 依序執行 fetch / decode / execute / memory_access / write_back；直接接 memory。詳見 [isa.md §1.2](isa.md#12-hart-目前實作範圍)。
- **反組譯：** CLI `disasm` 直接使用 ELFImage 與 `decoder.disassemble()`，不建立 System。

## 2. System 公開介面

| 介面 | 目前行為 |
|---|---|
| `System(config, image)` | 接收已建立的 Config 與 ELFImage，建立共享 memory、檢查 stack、載入，再 reset 所有 Hart。 |
| `step() -> None` | 依 Hart ID 順序，每個非 exited / stalled Hart 最多執行一條指令。這是一輪功能步進，不是一個 cycle。 |
| `run(steps: int) -> int` | 最多執行指定輪數，所有 Hart exit 即提前停止，回傳本次實際完成輪數。0 不執行，負值報 ValueError。 |
| `finished` | 所有 Hart 都 exit 時為 True。 |
| `failed` | 任一已 exit Hart 的 code 非 0 時為 True，不要求全部已結束。 |

再次呼叫 `run()` 會接續現有狀態，不清 memory、不 reset；已全部結束時回傳 0。
非零結束碼不會阻止其他 Hart 繼續執行。一般執行錯誤會直接向呼叫端拋出，停止本輪後續 Hart；本輪先前 Hart 已完成的指令不回滾。
所有 Hart 都 stalled 時仍受輪數上限約束，不在此推定 deadlock。

```python
config = load_config(config_path)
image = ELFLoader.from_file(elf_path).parse()
system = System(config, image)
rounds = system.run(64)
```

## 3. 後續範圍

- 本次不加入 cycle counter、Event / event queue、cache、bus、latency、checker 或 System reset / replay。
- PROJECT_PLAN §2.1 描述的 cycle 時序仍是未來目標，相關待決規則不因本次整合自動定案。
- 測試：`tests/unit/test_system.py`、`tests/integration/test_elf_program.py`、`tests/unit/test_cli.py`。

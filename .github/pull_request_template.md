## 對應項目
追蹤表編號：<!-- 例：M1.4 -->

## 做了什麼
<!-- 簡述變更內容；有取捨的設計決定請連到 DECISIONS.md 的條目 -->

## 怎麼驗證
<!-- 測試指令與結果；UI 功能寫手動驗證步驟（按哪些鍵、應該看到什麼） -->

## 檢查清單
- [ ] 已 rebase 到最新 `main`
- [ ] `python -m pytest -q` 全過
- [ ] `ruff check . && ruff format --check .` 全過
- [ ] 改了 `programs/` → 已重跑 `python tools/build_programs.py` 並 commit 新的 `.elf`
- [ ] 新檔案 ≤ 400 行、函式 ≤ 40 行，檔頭有 docstring
- [ ] **已填 `docs/PROJECT_PLAN.md` §6.1 追蹤表**（狀態、實際完成日、PR 編號、協作者）
- [ ] 已更新 `docs/STATUS.md`
- [ ] 有設計取捨 → 已在 `docs/DECISIONS.md` 追加條目

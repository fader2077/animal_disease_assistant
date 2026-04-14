# GitHub 推送教學

目標儲存庫：[fader2077/animal_disease_assistant](https://github.com/fader2077/animal_disease_assistant)

---

## 前置需求

| 工具 | 確認方式 |
|------|---------|
| Git | `git --version` |
| GitHub 帳號 | 已存在 fader2077 帳號 |
| 認證 | Personal Access Token (PAT) 或 SSH 金鑰 |

---

## 第一次推送（全新初始化）

```powershell
# 1. 進入專案根目錄
cd d:\topicflask22

# 2. 初始化 Git
git init

# 3. 設定使用者資訊（只需設定一次）
git config user.name "fader2077"
git config user.email "your-email@example.com"

# 4. 新增遠端倉庫
git remote add origin https://github.com/fader2077/animal_disease_assistant.git

# 5. 暫存所有檔案
git add .

# 6. 建立第一次 commit
git commit -m "Initial commit"

# 7. 推送到 GitHub（首次需加 -u）
git push -u origin master
```

---

## 日常推送流程（往後每次更新）

```powershell
# 1. 確認目前在正確目錄
cd d:\topicflask22

# 2. 查看哪些檔案有變動
git status

# 3. 暫存變動（全部）
git add .
# 或只暫存特定檔案
git add rag_animal_medication/app.py

# 4. 建立 commit（填寫有意義的訊息）
git commit -m "feat: 新增功能描述"

# 5. 推送
git push
```

---

## Commit 訊息慣例

| 前綴 | 使用時機 |
|------|---------|
| `feat:` | 新增功能 |
| `fix:` | 修復 bug |
| `docs:` | 更新文件 |
| `chore:` | 清理、重構、無功能影響的修改 |
| `refactor:` | 重構程式碼 |

範例：
```
feat: 新增動物疾病查詢 API
fix: 修正 FAISS 索引載入錯誤
docs: 更新 README 安裝步驟
chore: 移除舊版測試腳本
```

---

## GitHub Personal Access Token (PAT) 認證

如果推送時要求輸入密碼，GitHub 已不再接受帳號密碼，需使用 PAT：

### 建立 PAT
1. 登入 GitHub → 右上角頭像 → **Settings**
2. 左側選單最底部 → **Developer settings**
3. **Personal access tokens** → **Tokens (classic)**
4. **Generate new token** → 勾選 `repo` 權限 → 複製 token

### 使用 PAT 推送
```powershell
# 推送時，Username 填 fader2077，Password 填 PAT token
git push -u origin master
```

### 儲存認證（避免每次輸入）
```powershell
git config --global credential.helper store
# 下次推送輸入一次後即自動儲存
```

---

## SSH 金鑰認證（更安全的方式）

```powershell
# 1. 產生 SSH 金鑰
ssh-keygen -t ed25519 -C "your-email@example.com"

# 2. 複製公鑰內容
Get-Content ~/.ssh/id_ed25519.pub | Set-Clipboard

# 3. 到 GitHub Settings → SSH and GPG keys → New SSH key → 貼上公鑰

# 4. 切換遠端 URL 為 SSH
git remote set-url origin git@github.com:fader2077/animal_disease_assistant.git

# 5. 測試連線
ssh -T git@github.com
```

---

## 常用 Git 指令速查

```powershell
# 查看 commit 歷史
git log --oneline

# 查看遠端設定
git remote -v

# 拉取遠端最新變更
git pull

# 查看特定檔案的變更內容
git diff rag_animal_medication/app.py

# 還原未暫存的修改
git checkout -- rag_animal_medication/app.py

# 建立並切換新分支
git checkout -b feature/new-feature

# 合併分支到 master
git checkout master
git merge feature/new-feature
```

---

## 本次清理摘要（已推送的內容）

本次推送前進行了以下整理，只保留核心程式碼：

**已刪除（開發過程產生的垃圾檔）：**
- 28 個 `fix_*.py` / `rebuild_*.py` 修補腳本
- `rag_animal_medication v3/` 整個舊版資料夾
- 22 個冗餘 MD 文件（過程報告、舊版升級指南等）
- 21 個 `test_*.py` 測試檔案
- `backend/main.py`, `backend/main_v3.py`（舊版後端）
- `frontend/index.html`, `frontend/index_v3.html`（舊版前端）
- `requirements_v3.txt`, `requirements_v4.txt`, `requirements_fastapi.txt`（重複）

**保留的核心檔案：**
```
rag_animal_medication/
├── app.py                    # Streamlit 前端入口
├── chain.py                  # RAG 核心邏輯
├── config.py                 # 設定檔
├── ingest.py                 # 知識庫建立
├── evaluate.py               # 效能評估
├── reranker.py               # 重新排序器
├── knowledge_manager.py      # 知識庫管理
├── agent_tools.py            # Agent 工具集
├── requirements.txt          # 套件清單
├── setup.bat / setup.sh      # 安裝腳本
├── start_v4.bat              # 啟動腳本
├── backend/main_v4.py        # FastAPI 後端
├── frontend/index_v4.html    # 前端 UI
├── knowledge_base/           # 知識庫資料
└── faiss_index/              # 向量索引
```

---

## 儲存庫連結

🔗 https://github.com/fader2077/animal_disease_assistant

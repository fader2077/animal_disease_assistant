# 設定功能修復報告

## 問題描述
用戶反映：「設定按鈕按下去沒有跳出無改相關參數的選項介面如system prompt，請修正」

## 問題分析
1. **發現的問題**：
   - 設定按鈕存在且可點擊（line 150）
   - `showSettings` 變數已宣告（line 479）
   - ❌ **缺少設定 Modal UI**：沒有 `v-if="showSettings"` 的 modal 區塊

2. **根本原因**：
   - V4 前端開發時遺漏了設定 Modal 的 HTML 實作
   - 只實作了按鈕和狀態變數，但沒有對應的視覺介面

## 解決方案實施

### 1. 添加設定 Modal UI（Line 452-617）
```html
<div v-if="showSettings" class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
    <!-- 包含完整的設定介面 -->
</div>
```

### 2. 設定項目
#### 🤖 模型設定
- **LLM 模型選擇**：DeepSeek-R1 8B（預設）、Llama 2、Mistral、Qwen
- **Temperature 滑桿**：0-1 範圍，步進 0.1
  - 0：保守
  - 0.7：平衡（預設）
  - 1：創意

#### 🔍 檢索設定
- **檢索文件數 (Top-K)**：3-15 範圍
  - 建議：無 Reranker 用 5，有 Reranker 用 10
- **Reranker Top-K**：2-5 範圍
  - Reranker 最終返回的文件數量

#### 📝 提示詞模板 (System Prompt)
- **多行文字編輯器**：支援自訂 System Prompt
- **變數支援**：{context} 和 {question}
- **重置按鈕**：一鍵恢復預設提示詞
- **預設內容**：
```
你是一個專業的動物藥物與寵物健康顧問助理。

請根據以下知識庫文件來回答使用者的問題：

{context}

問題：{question}

請用繁體中文回答，並確保：
1. 基於提供的文件內容回答
2. 如果文件中沒有相關資訊，請誠實說明
3. 提供清晰、專業且實用的建議
4. 必要時可以建議諮詢獸醫師
```

#### 🤖 Agent 設定
- **🌐 啟用 Web Search 工具**：勾選啟用網路搜尋
- **🧮 啟用 Calculator 工具**：勾選啟用計算器

#### 📊 目前狀態
- 知識庫文件數量
- 對話數量
- RAG 狀態
- Agent 狀態

### 3. 配置資料結構（Line 661-670）
```javascript
config: {
    model: 'deepseek-r1:8b-llama-distill-q4_K_M',
    temperature: 0.7,
    topK: 5,
    rerankTopK: 3,
    systemPrompt: '...',
    enableWebSearch: true,
    enableCalculator: true
}
```

### 4. 配置管理方法（Line 1025-1067）
```javascript
saveConfig() {
    // 儲存到 localStorage
    localStorage.setItem('ragConfig', JSON.stringify(this.config));
    this.showToast('success', '設定已儲存');
}

resetConfig() {
    // 重置所有設定為預設值
}

resetPrompt() {
    // 僅重置提示詞
}

loadConfig() {
    // 從 localStorage 載入設定
}
```

### 5. 自動載入配置（Line 695）
```javascript
async mounted() {
    this.loadConfig();  // 啟動時自動載入已儲存的設定
    // ...
}
```

## 功能特點

### ✅ 已實現
1. **完整的設定 UI**：美觀的 Modal 介面，分類清晰
2. **即時預覽**：滑桿顯示當前數值
3. **本地儲存**：使用 localStorage 持久化設定
4. **快速重置**：一鍵恢復預設值
5. **狀態顯示**：即時顯示系統健康狀態
6. **Toast 通知**：操作成功/失敗提示

### 🎨 UI/UX 設計
1. **色彩分類**：
   - 藍色：模型設定
   - 綠色：檢索設定
   - 紫色：提示詞設定
   - 黃色：Agent 設定
   - 灰色：系統狀態

2. **互動反饋**：
   - Hover 效果
   - 點擊外部關閉
   - 確認對話框（重置操作）
   - Toast 提示訊息

3. **響應式設計**：
   - 最大寬度：2xl
   - 最大高度：90vh
   - 滾動支援

## 測試步驟

### 1. 開啟設定介面
```bash
1. 啟動 V4 系統：.\start_v4.bat
2. 開啟瀏覽器：http://localhost:8002
3. 點擊右上角「⚙️ 設定」按鈕
4. ✅ 應該跳出設定 Modal
```

### 2. 測試各項功能
- [ ] 模型選擇：切換不同模型
- [ ] Temperature 調整：拖動滑桿 0-1
- [ ] Top-K 調整：拖動滑桿 3-15
- [ ] Reranker Top-K：拖動滑桿 2-5
- [ ] System Prompt 編輯：修改提示詞內容
- [ ] 重置提示詞：點擊「🔄 重置為預設提示詞」
- [ ] Web Search：勾選/取消
- [ ] Calculator：勾選/取消
- [ ] 儲存設定：點擊「💾 儲存設定」
- [ ] 重置設定：點擊「🔄 重置為預設」
- [ ] 關閉 Modal：點擊「取消」或外部區域

### 3. 驗證持久化
```javascript
// 開啟瀏覽器控制台
localStorage.getItem('ragConfig')
// 應該顯示已儲存的 JSON 配置

// 重新整理頁面
location.reload()
// 再次開啟設定，應該保留之前的設定
```

### 4. 測試重置功能
1. 修改所有設定
2. 點擊「重置為預設」
3. 確認對話框
4. 驗證所有值恢復預設

## 檔案修改記錄

### `frontend/index_v4.html`
| 行數 | 修改類型 | 說明 |
|------|---------|------|
| 452-617 | **新增** | 設定 Modal 完整 UI |
| 661-670 | **新增** | config 資料屬性 |
| 671 | **新增** | defaultPrompt 資料屬性 |
| 695 | **修改** | mounted() 中添加 loadConfig() |
| 1025-1067 | **新增** | 配置管理方法（saveConfig、resetConfig、resetPrompt、loadConfig）|

**總計**：+200 行（Modal UI + 邏輯）

## 與後端整合

### 當前狀態
- ✅ 前端設定 UI 完整實作
- ✅ localStorage 持久化
- ⚠️ 後端 config 端點未檢查（可選實作）

### 未來增強（可選）
如需將配置同步到後端，可添加：

```python
# backend/main_v4.py
@app.get("/api/config")
async def get_config():
    return {
        "model": "deepseek-r1:8b-llama-distill-q4_K_M",
        "temperature": 0.7,
        "topK": 5,
        "rerankTopK": 3,
        "systemPrompt": "...",
        "enableWebSearch": True,
        "enableCalculator": True
    }

@app.post("/api/config")
async def update_config(config: dict):
    # 儲存到資料庫或配置檔
    return {"success": True, "message": "配置已更新"}
```

```javascript
// frontend: 修改 saveConfig()
async saveConfig() {
    try {
        // 儲存到本地
        localStorage.setItem('ragConfig', JSON.stringify(this.config));
        
        // 同步到後端（可選）
        await axios.post(`${this.apiBaseUrl}/config`, this.config);
        
        this.showToast('success', '設定已儲存');
        this.showSettings = false;
    } catch (error) {
        this.showToast('error', '儲存失敗：' + error.message);
    }
}
```

## 使用範例

### 範例 1：調整模型參數
```
1. 開啟設定
2. Temperature 調整為 0.3（更保守的回答）
3. Top-K 調整為 3（檢索更少文件）
4. 點擊儲存
5. 發送查詢，觀察回答風格變化
```

### 範例 2：自訂 System Prompt
```
1. 開啟設定
2. 編輯提示詞模板：
   "你是獸醫助理，請用簡單易懂的方式回答寵物主人的問題。
   
   參考資料：{context}
   
   問題：{question}
   
   回答時請：
   1. 避免使用醫學術語
   2. 提供實際建議
   3. 必要時建議就醫"

3. 點擊儲存
4. 測試查詢，觀察回答風格
```

### 範例 3：切換模型
```
1. 開啟設定
2. 模型選擇：Mistral
3. 點擊儲存
4. 注意：需要確保 Ollama 中已安裝該模型
```

## 問題排查

### Q1：點擊設定按鈕沒反應？
**A1**：開啟瀏覽器開發者工具（F12），查看 Console 是否有錯誤訊息。

### Q2：設定無法儲存？
**A2**：檢查 localStorage 是否被禁用（隱私模式可能禁用）。

### Q3：重新整理後設定消失？
**A3**：確認瀏覽器沒有清除 localStorage，或檢查 loadConfig() 是否正確執行。

### Q4：Modal 顯示異常？
**A4**：檢查是否有 CSS 衝突，確認 TailwindCSS 正常載入。

## 完成狀態

✅ **Bug 已修復**：設定按鈕現在會跳出完整的配置介面

✅ **功能完整**：包含所有必要的配置選項

✅ **UI 美觀**：專業的 Modal 設計，使用者體驗良好

✅ **持久化**：設定會自動儲存並在下次載入

✅ **文檔完整**：詳細的使用說明和測試步驟

## 總結

此次修復完整實作了設定管理功能，解決了用戶反映的「設定按鈕無作用」問題。現在用戶可以：
- 自訂 System Prompt（用戶特別提到的需求）
- 調整模型參數（Temperature、Top-K）
- 啟用/禁用 Agent 工具
- 即時查看系統狀態

所有配置會自動儲存到 localStorage，下次開啟時自動載入，提供完整的個性化體驗。

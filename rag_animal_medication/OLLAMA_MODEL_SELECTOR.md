# Ollama 動態模型選擇器 ✅

## 📌 功能說明

現在設定頁面的模型下拉選單會從 **Ollama 本地端動態載入**已安裝的模型，不再使用硬編碼的模型列表。

---

## 🔧 實現內容

### 1. 新增資料屬性
```javascript
// Available Models from Ollama
availableModels: [],      // 存儲從 Ollama 獲取的模型列表
loadingModels: false,     // 載入狀態
```

### 2. 新增 loadAvailableModels() 方法
```javascript
async loadAvailableModels() {
    this.loadingModels = true;
    try {
        // 調用 Ollama API 獲取模型列表
        const response = await fetch('http://localhost:11434/api/tags');
        const data = await response.json();
        
        if (data.models && Array.isArray(data.models)) {
            this.availableModels = data.models.map(model => ({
                name: model.name,          // 模型名稱
                size: model.size,          // 模型大小
                modified_at: model.modified_at
            }));
            
            // 如果當前模型不在列表中，添加到開頭
            if (!this.availableModels.find(m => m.name === this.config.model)) {
                this.availableModels.unshift({
                    name: this.config.model,
                    size: 0,
                    modified_at: null
                });
            }
        }
    } catch (error) {
        console.error('Failed to load Ollama models:', error);
        // 如果 Ollama 無法連接，使用當前模型作為備用
        this.availableModels = [{
            name: this.config.model,
            size: 0,
            modified_at: null
        }];
        this.showToast('warning', '無法連接 Ollama，使用預設模型');
    } finally {
        this.loadingModels = false;
    }
}
```

### 3. 新增 formatSize() 工具方法
```javascript
formatSize(bytes) {
    if (!bytes || bytes === 0) return '';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    const k = 1024;
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return (bytes / Math.pow(k, i)).toFixed(1) + ' ' + units[i];
}
```

### 4. 更新 mounted() 生命週期
```javascript
async mounted() {
    this.loadConfig();
    await this.loadChatSessions();
    await this.checkSystemHealth();
    await this.loadKnowledgeStats();
    await this.loadAvailableModels();  // 新增：載入 Ollama 模型
    // ...
}
```

### 5. 更新下拉選單 UI
```html
<select v-model="config.model"
    :disabled="loadingModels"
    class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-100 disabled:cursor-not-allowed">
    <option v-if="loadingModels" value="">載入中...</option>
    <option v-else-if="availableModels.length === 0" value="">無可用模型</option>
    <option v-for="model in availableModels" :key="model.name" :value="model.name">
        {{ model.name }} {{ model.size ? `(${formatSize(model.size)})` : '' }}
    </option>
</select>
<div class="flex items-center justify-between mt-1">
    <p class="text-xs text-gray-500">從 Ollama 本地載入的模型</p>
    <button @click="loadAvailableModels" 
        :disabled="loadingModels"
        class="text-xs text-blue-600 hover:text-blue-800 font-semibold disabled:text-gray-400">
        🔄 {{ loadingModels ? '載入中...' : '重新載入' }}
    </button>
</div>
```

---

## ✨ 功能特點

### 🔄 自動載入
- ✅ 頁面啟動時自動從 Ollama 載入模型列表
- ✅ 顯示模型名稱和大小（例如：`llama2 (3.8 GB)`）
- ✅ 手動重新載入按鈕

### 🛡️ 錯誤處理
- ✅ Ollama 無法連接時顯示警告 Toast
- ✅ 備用方案：使用當前配置的模型
- ✅ 載入狀態顯示（禁用下拉選單）

### 📊 顯示資訊
- ✅ 模型名稱
- ✅ 模型大小（自動格式化：B/KB/MB/GB/TB）
- ✅ 載入狀態提示

### 🔧 實用功能
- ✅ 重新載入按鈕：隨時手動刷新模型列表
- ✅ 載入中禁用：防止操作衝突
- ✅ 當前模型保留：即使不在列表中也會顯示

---

## 🧪 測試步驟

### Step 1：確認 Ollama 運行
```powershell
# 檢查 Ollama 是否運行
curl http://localhost:11434/api/tags

# 應該返回類似：
# {
#   "models": [
#     {
#       "name": "deepseek-r1:8b-llama-distill-q4_K_M",
#       "modified_at": "2024-01-15T10:30:00Z",
#       "size": 4876279808,
#       ...
#     }
#   ]
# }
```

### Step 2：啟動 V4 系統
```powershell
cd c:\Users\kbllm\Desktop\module\topicflask22\rag_animal_medication
.\start_v4.bat
```

### Step 3：開啟設定頁面
```
1. 瀏覽器開啟：http://localhost:8002
2. 點擊右上角「⚙️ 設定」
3. 查看「LLM 模型」下拉選單
```

### Step 4：驗證功能
- [ ] 下拉選單顯示所有 Ollama 中的模型
- [ ] 每個模型顯示名稱和大小
- [ ] 可以選擇任何已安裝的模型
- [ ] 點擊「🔄 重新載入」會刷新模型列表
- [ ] 選擇模型後儲存設定

---

## 📸 預期畫面

### 成功載入模型
```
┌─────────────────────────────────────────────┐
│ LLM 模型                                    │
│ ┌─────────────────────────────────────────┐ │
│ │ deepseek-r1:8b-llama-distill... (4.5 GB)│ │
│ │ llama2:latest (3.8 GB)                  │ │
│ │ mistral:7b (4.1 GB)                     │ │
│ │ qwen:14b (8.2 GB)                       │ │
│ └─────────────────────────────────────────┘ │
│ 從 Ollama 本地載入的模型   🔄 重新載入      │
└─────────────────────────────────────────────┘
```

### 載入中狀態
```
┌─────────────────────────────────────────────┐
│ LLM 模型                                    │
│ ┌─────────────────────────────────────────┐ │
│ │ 載入中...                              │ │
│ └─────────────────────────────────────────┘ │
│ 從 Ollama 本地載入的模型   🔄 載入中...     │
└─────────────────────────────────────────────┘
```

### Ollama 無法連接
```
┌─────────────────────────────────────────────┐
│ LLM 模型                                    │
│ ┌─────────────────────────────────────────┐ │
│ │ deepseek-r1:8b-llama-distill-q4_K_M     │ │
│ └─────────────────────────────────────────┘ │
│ 從 Ollama 本地載入的模型   🔄 重新載入      │
└─────────────────────────────────────────────┘

⚠️ Toast 通知：無法連接 Ollama，使用預設模型
```

---

## 🔍 Ollama API 說明

### 端點：GET /api/tags
**URL**：`http://localhost:11434/api/tags`

**回應範例**：
```json
{
  "models": [
    {
      "name": "deepseek-r1:8b-llama-distill-q4_K_M",
      "modified_at": "2024-01-15T10:30:00.123456789Z",
      "size": 4876279808,
      "digest": "sha256:abc123...",
      "details": {
        "format": "gguf",
        "family": "llama",
        "parameter_size": "8B",
        "quantization_level": "Q4_K_M"
      }
    },
    {
      "name": "llama2:latest",
      "modified_at": "2024-01-10T08:20:00.987654321Z",
      "size": 3826735104,
      ...
    }
  ]
}
```

### 使用的欄位
- `name`：模型名稱（必需）
- `size`：模型大小（bytes）
- `modified_at`：最後修改時間

---

## 🛠️ 使用範例

### 範例 1：查看可用模型
```
1. 開啟設定
2. 查看「LLM 模型」下拉選單
3. 看到所有 Ollama 中已安裝的模型
4. 每個模型顯示大小（例如：4.5 GB）
```

### 範例 2：切換模型
```
1. 開啟設定
2. 點擊模型下拉選單
3. 選擇「llama2:latest (3.8 GB)」
4. 點擊「💾 儲存設定」
5. ✅ 後續查詢將使用 llama2 模型
```

### 範例 3：安裝新模型後刷新
```powershell
# 1. 在終端機安裝新模型
ollama pull mistral:7b

# 2. 回到瀏覽器設定頁面
# 3. 點擊「🔄 重新載入」按鈕
# 4. ✅ 新模型出現在列表中
```

### 範例 4：Ollama 未運行的情況
```
1. 停止 Ollama 服務
2. 開啟設定頁面
3. ✅ 顯示警告 Toast：「無法連接 Ollama，使用預設模型」
4. ✅ 下拉選單顯示當前配置的模型
5. 啟動 Ollama 後點擊「🔄 重新載入」
6. ✅ 載入完整模型列表
```

---

## ❌ 問題排查

### Q1：下拉選單顯示「無可用模型」
**原因**：Ollama 未運行或沒有安裝任何模型

**解決**：
```powershell
# 確認 Ollama 運行
ollama list

# 如果沒有模型，安裝一個
ollama pull llama2
```

### Q2：顯示「載入中...」一直不消失
**原因**：Ollama API 無回應

**解決**：
```powershell
# 檢查 Ollama 服務
Get-Process | Where-Object {$_.ProcessName -like "*ollama*"}

# 重啟 Ollama
ollama serve
```

### Q3：模型大小不顯示
**原因**：Ollama API 返回的 size 為 0 或 null

**解決**：
- 這是正常的，formatSize() 會返回空字串
- 只顯示模型名稱，不影響功能

### Q4：無法連接 Ollama (localhost:11434)
**原因**：Ollama 未運行或監聽不同端口

**解決**：
```powershell
# 確認 Ollama 端口
netstat -ano | findstr :11434

# 如果沒有，檢查 Ollama 設定
# 或手動啟動：ollama serve
```

### Q5：Console 錯誤：CORS 問題
**原因**：瀏覽器跨域限制

**解決**：
- Ollama 預設允許所有 CORS
- 如果還有問題，檢查 Ollama 環境變數
- 或使用代理端點（後端轉發）

---

## 🚀 進階優化（可選）

### 1. 後端代理端點
如果遇到 CORS 問題，可以在後端添加代理：

```python
# backend/main_v4.py
@app.get("/api/ollama/models")
async def get_ollama_models():
    """Proxy endpoint to get Ollama models (避免 CORS)"""
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:11434/api/tags")
            return response.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

前端修改：
```javascript
// 使用後端代理端點
const response = await fetch(`${this.apiBaseUrl}/ollama/models`);
```

### 2. 模型快取
```javascript
// 快取模型列表 5 分鐘
const CACHE_DURATION = 5 * 60 * 1000;
let modelsCache = null;
let cacheTime = null;

async loadAvailableModels(forceRefresh = false) {
    if (!forceRefresh && modelsCache && 
        (Date.now() - cacheTime < CACHE_DURATION)) {
        this.availableModels = modelsCache;
        return;
    }
    
    // ... 正常載入邏輯
    modelsCache = this.availableModels;
    cacheTime = Date.now();
}
```

### 3. 模型分類
```javascript
// 按大小或類型分組
computed: {
    modelsBySize() {
        return {
            small: this.availableModels.filter(m => m.size < 5e9),
            medium: this.availableModels.filter(m => m.size >= 5e9 && m.size < 10e9),
            large: this.availableModels.filter(m => m.size >= 10e9)
        };
    }
}
```

### 4. 模型搜尋
```html
<input v-model="modelSearch" 
    type="text" 
    placeholder="搜尋模型..."
    class="w-full px-3 py-2 mb-2 border rounded-lg">
<select v-model="config.model">
    <option v-for="model in filteredModels" 
        :key="model.name" 
        :value="model.name">
        {{ model.name }}
    </option>
</select>
```

```javascript
computed: {
    filteredModels() {
        if (!this.modelSearch) return this.availableModels;
        return this.availableModels.filter(m => 
            m.name.toLowerCase().includes(this.modelSearch.toLowerCase())
        );
    }
}
```

---

## 📊 修改統計

| 項目 | 內容 |
|------|------|
| **新增資料屬性** | 2 個 (availableModels, loadingModels) |
| **新增方法** | 2 個 (loadAvailableModels, formatSize) |
| **修改方法** | 1 個 (mounted) |
| **修改 UI** | 1 個 (模型下拉選單) |
| **新增行數** | ~50 行 |
| **API 調用** | Ollama API (localhost:11434/api/tags) |

---

## ✅ 完成檢查清單

- [x] 新增 availableModels 資料屬性
- [x] 新增 loadingModels 資料屬性
- [x] 實作 loadAvailableModels() 方法
- [x] 實作 formatSize() 工具方法
- [x] 更新 mounted() 生命週期
- [x] 更新下拉選單 UI
- [x] 添加重新載入按鈕
- [x] 錯誤處理（Ollama 無法連接）
- [x] 載入狀態處理
- [x] 模型大小格式化
- [x] Toast 通知整合
- [x] 測試文檔

---

## 🎉 功能完成

✅ **模型選擇器已升級為動態載入**

現在設定頁面會自動從 Ollama 本地端讀取所有已安裝的模型，並顯示模型名稱和大小，提供更好的使用者體驗。

**主要優勢**：
- 🔄 自動偵測已安裝模型
- 📊 顯示模型大小資訊
- 🛡️ 完整錯誤處理
- ♻️ 手動重新載入功能
- 💾 保留原有儲存功能

**立即測試**：
```powershell
.\start_v4.bat
# 開啟 http://localhost:8002
# 點擊「⚙️ 設定」查看動態模型列表
```

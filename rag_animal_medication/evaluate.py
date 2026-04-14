"""
效能評估 (Evaluation)
此檔案負責：
1. 使用 cosine similarity 評估 RAG 系統回答品質
2. 比較系統答案與標準答案的語意相似度
3. 生成評估報告
"""

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from langchain_community.embeddings import OllamaEmbeddings
from chain import load_rag_chain

# 標準答案 (Ground Truth)
# 您可以根據實際需求編寫更多測試問題和標準答案
GROUND_TRUTH = {
    "效美素-100 的適應症是什麼？": 
        "效美素-100 用於肉雞，可促進生長，改進飼料利用效率。",
    
    "安止可乾粉注射劑的主要成分是什麼？":
        "安止可乾粉注射劑的主要成分是 CEFTIOFUR SODIUM，有不同規格：1GM、4GM、5GM、10GM、12.5GM、50GM。",
    
    "富利可散-2 的適應症？":
        "富利可散-2 用於豬，治療由放線桿菌所引起之豬胸膜肺炎。",
    
    "林可散-40 可以治療什麼？":
        "林可散-40 用於豬，治療對本劑具有感受性豬赤痢螺旋體引起之感染。也可用於鱸形目（海鱺除外），治療對本劑具有感受性鏈球菌之感染。"
}

def calculate_similarity(text1: str, text2: str, embeddings) -> float:
    """
    計算兩段文字的餘弦相似度
    
    Args:
        text1: 第一段文字
        text2: 第二段文字
        embeddings: 嵌入模型
    
    Returns:
        相似度分數 (0-1)
    """
    # 將文字轉換為向量
    vec1 = np.array(embeddings.embed_query(text1)).reshape(1, -1)
    vec2 = np.array(embeddings.embed_query(text2)).reshape(1, -1)
    
    # 計算餘弦相似度
    similarity = cosine_similarity(vec1, vec2)[0][0]
    return similarity

def evaluate_rag_system():
    """評估 RAG 系統"""
    
    print("="*70)
    print("🎯 動物用藥專家系統 - 效能評估")
    print("="*70 + "\n")
    
    # 載入 RAG Chain
    print("🔄 載入 RAG Chain...")
    qa_chain = load_rag_chain()
    
    # 初始化嵌入模型
    print("🔢 初始化嵌入模型...")
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    
    print("\n" + "="*70)
    print("開始評估...")
    print("="*70 + "\n")
    
    # 儲存結果
    results = []
    
    # 對每個問題進行評估
    for i, (question, ground_truth) in enumerate(GROUND_TRUTH.items(), 1):
        print(f"📝 測試 {i}/{len(GROUND_TRUTH)}")
        print(f"問題：{question}")
        print(f"-" * 70)
        
        # 獲取系統回答
        try:
            response = qa_chain.invoke({"query": question})
            system_answer = response['result']
            
            print(f"標準答案：{ground_truth}")
            print(f"系統答案：{system_answer}")
            
            # 計算相似度
            similarity = calculate_similarity(
                ground_truth,
                system_answer,
                embeddings
            )
            
            print(f"\n📊 相似度分數：{similarity:.4f} ({similarity*100:.2f}%)")
            
            # 評級
            if similarity >= 0.8:
                grade = "優秀 ⭐⭐⭐⭐⭐"
            elif similarity >= 0.6:
                grade = "良好 ⭐⭐⭐⭐"
            elif similarity >= 0.4:
                grade = "普通 ⭐⭐⭐"
            elif similarity >= 0.2:
                grade = "待改進 ⭐⭐"
            else:
                grade = "需改進 ⭐"
            
            print(f"評級：{grade}\n")
            
            results.append({
                "question": question,
                "ground_truth": ground_truth,
                "system_answer": system_answer,
                "similarity": similarity,
                "grade": grade
            })
            
        except Exception as e:
            print(f"❌ 錯誤：{str(e)}\n")
            results.append({
                "question": question,
                "ground_truth": ground_truth,
                "system_answer": "ERROR",
                "similarity": 0.0,
                "grade": "錯誤"
            })
        
        print("="*70 + "\n")
    
    # 生成總結報告
    print("\n" + "="*70)
    print("📊 評估總結報告")
    print("="*70 + "\n")
    
    avg_similarity = np.mean([r["similarity"] for r in results])
    print(f"✅ 測試總數：{len(results)}")
    print(f"📈 平均相似度：{avg_similarity:.4f} ({avg_similarity*100:.2f}%)")
    
    # 統計各評級數量
    grade_counts = {}
    for r in results:
        grade = r["grade"].split()[0]  # 取評級名稱
        grade_counts[grade] = grade_counts.get(grade, 0) + 1
    
    print(f"\n📋 評級分布：")
    for grade, count in grade_counts.items():
        print(f"   {grade}：{count} 個")
    
    # 推薦
    print(f"\n💡 建議：")
    if avg_similarity >= 0.7:
        print("   系統表現優異！答案品質良好。")
    elif avg_similarity >= 0.5:
        print("   系統表現良好，但仍有改進空間。")
        print("   建議：")
        print("   - 調整 chunk_size 和 chunk_overlap 參數")
        print("   - 增加更多相關知識資料")
        print("   - 優化提示詞模板")
    else:
        print("   系統需要改進。")
        print("   建議：")
        print("   - 檢查知識庫資料是否完整")
        print("   - 調整檢索參數 (k值)")
        print("   - 優化提示詞和 LLM 溫度參數")
    
    print("\n" + "="*70)
    
    return results, avg_similarity

if __name__ == "__main__":
    try:
        results, avg_score = evaluate_rag_system()
        
        # 可選：儲存結果到檔案
        print("\n💾 是否要將評估結果儲存到檔案？(y/n)")
        # 這裡可以加入儲存邏輯
        
    except Exception as e:
        print(f"\n❌ 評估過程發生錯誤：{str(e)}")
        print("\n💡 請確認：")
        print("   1. 是否已執行 ingest.py 建立索引？")
        print("   2. Ollama 服務是否正在運行？")
        print("   3. 所需模型是否已安裝？")

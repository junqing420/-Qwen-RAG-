import pandas as pd
import faiss
import numpy as np
import pickle
import os
import torch
import re
import random
from sentence_transformers import SentenceTransformer
from functools import lru_cache

#路径配置
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
data_dir = os.path.join(root_dir, "data")
index_path = os.path.join(current_dir, "faiss_bge_large.index")
texts_path = os.path.join(current_dir, "texts_bge_large.pkl")
depts_path = os.path.join(current_dir, "depts_bge_large.pkl")

#本地模型
model_local_path = os.path.join(root_dir, "bge_model")


#随机种子固定（保证每次运行代码的结果一致，比如向量生成、检索结果不随机变化）
def set_random_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


#初始化随机种子
set_random_seed(42)

if torch.cuda.is_available():
    device = "cuda"
else:
    device = "cpu"

print(f"✅ 运行设备: {device}")
model = SentenceTransformer(model_local_path, device=device)

# 科室映射（把中文科室名（如 “内科”）对应到 CSV 文件名（如 “IM.csv”），方便后续筛选）
DEPT_MAP = {
    "内科": "IM",
    "男科": "Andrology",
    "妇产科": "Obstetrics",
    "肿瘤科": "Oncology",
    "儿科": "Pediatrics",
    "外科": "Surgery",
    "全部科室": None
}

#清洗文本（处理乱码、过滤无用字符、合并空格），保证文本格式统一
def clean_text(text):
    if pd.isna(text) or text == "" or text is None:
        return ""
    text = str(text).encode('utf-8', errors='ignore').decode('utf-8')
    text = re.sub(r'[^\u4e00-\u9fa5\w\s，。！？；：、（）《》""''·%℃mgml]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


# 核心功能：把文本转换成 1024 维的向量（AI 能理解的 “语义数字”）；
# 缓存装饰器：相同文本只计算一次向量，大幅提升检索速度；
# 前缀作用：BGE模型要求加这个前缀，能让生成的向量更适合检索场景。
@lru_cache(maxsize=10000)  # 最多缓存10000个查询的向量
def get_bge_embedding_cached(text: str):
    # 排除仅含前缀的无效内容
    prefix = "为这个句子生成表示以用于检索相关文章："
    clean_input = clean_text(text).replace(prefix, "").strip()
    if not clean_input:
        return np.zeros(1024, dtype=np.float32) + 1e-6

    # 原始向量计算逻辑
    emb = model.encode(
        f"{prefix}{text}",
        convert_to_numpy=True,
        normalize_embeddings=True,
        device=device
    )
    return emb.astype(np.float32)


# 兼容旧调用
get_bge_embedding = get_bge_embedding_cached


def load_medical_csv_utf8():
    all_texts = []
    all_depts = []
    csv_files = [f for f in os.listdir(data_dir) if f.endswith(".csv")]
    print(f"✅ 发现 {len(csv_files)} 个科室CSV\n")

    # 每个CSV最多加载1000条
    max_per_csv = 1000

    for file in csv_files:
        file_path = os.path.join(data_dir, file)
        dept_code = file.replace(".csv", "")

        try:
            df = pd.read_csv(file_path, encoding="utf-8")
        except:
            df = pd.read_csv(file_path, encoding="gbk")

        #打印示例
        print(f"--- {dept_code} 示例 ---")
        for idx, row in df.head(2).iterrows():
            q = clean_text(row.get("ask", ""))
            a = clean_text(row.get("answer", ""))
            print(f"问：{q[:30]}...")
            print(f"答：{a[:40]}...\n")

        #每个CSV仅加载前1000条有效数据
        csv_count = 0
        for _, row in df.iterrows():
            if csv_count >= max_per_csv:
                break
            q = clean_text(row.get("ask", ""))
            a = clean_text(row.get("answer", ""))
            if q and a:
                txt = f"【科室】{dept_code} | 问题：{q} | 答案：{a}"
                all_texts.append(txt)
                all_depts.append(dept_code)
                csv_count += 1

    print(f"\n✅ 加载完成：共 {len(all_texts)} 条数据（每个CSV最多1000条）")
    return all_texts, all_depts


#构建向量库
def build_vector_store_bge():
    print("\n📌 开始构建向量库...")
    texts, depts = load_medical_csv_utf8()
    if not texts:
        return

    embeddings = []
    batch_size = 8 if device == "cpu" else 32
    total = len(texts)
    prefix = "为这个句子生成表示以用于检索相关文章："

    with torch.no_grad():
        for i in range(0, total, batch_size):
            batch_texts = texts[i:i + batch_size]
            embs = model.encode(
                [f"{prefix}{t}" for t in batch_texts],
                convert_to_numpy=True,
                normalize_embeddings=True,
                batch_size=batch_size,
                show_progress_bar=False
            )
            embeddings.extend(embs)
            print(f"⏳ 已生成 {min(i + batch_size, total)}/{total}")

    emb_arr = np.array(embeddings, dtype=np.float32)
    index = faiss.IndexFlatIP(1024)
    index.add(emb_arr)

    faiss.write_index(index, index_path)
    with open(texts_path, "wb") as f:
        pickle.dump(texts, f)
    with open(depts_path, "wb") as f:
        pickle.dump(depts, f)

    print(f"\n🎉 向量库构建完成！共 {len(texts)} 条数据")


#加载
def load_vector_store_bge():
    if not os.path.exists(index_path):
        build_vector_store_bge()
    index = faiss.read_index(index_path)
    with open(texts_path, "rb") as f:
        texts = pickle.load(f)
    with open(depts_path, "rb") as f:
        depts = pickle.load(f)
    return index, texts, depts


#检索（按阈值输出）
#把用户提问转换成向量；
#用faiss检索所有相似向量，得到 “相似度 + 文本索引”；
#筛选：相似度≥0.6 + 匹配指定科室（如果有）；
#返回前 top_k 条相似文本（默认3条）。
def search_similar(query: str, top_k=3, threshold=0.6, target_dept=None):
    index, texts, depts = load_vector_store_bge()

    #使用缓存的向量计算
    q_emb = get_bge_embedding_cached(query)
    similarities, idx = index.search(np.array([q_emb]), len(texts))  # 检索所有结果

    target_dept_code = DEPT_MAP.get(target_dept, None)
    res = []

    #遍历所有相似度结果，筛选超过阈值的文档
    for i, sim in zip(idx[0], similarities[0]):
        if sim < threshold:
            continue  #低于阈值直接跳过
        if target_dept_code and depts[i] != target_dept_code:
            continue
        res.append({
            "text": texts[i],
            "similarity": round(float(sim), 4)  #保留相似度值
        })
        if len(res) >= top_k:
            break

    #仅返回文本内容（保持原有返回格式兼容）
    return [item["text"] for item in res]


#测试
if __name__ == "__main__":
    build_vector_store_bge()
    print("\n" + "=" * 50)
    res = search_similar("高血压可以吃党参吗", target_dept="内科", threshold=0.6)
    for item in res:
        print(item)
        print("-" * 50)
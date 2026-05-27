import faiss
import numpy as np
import pickle
import os
import torch
import re
import random
from sentence_transformers import SentenceTransformer
from functools import lru_cache
from openai import OpenAI

#路径配置
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)

#向量库文件
index_path = os.path.join(current_dir, "faiss_bge_large.index")
texts_path = os.path.join(current_dir, "texts_bge_large.pkl")
depts_path = os.path.join(current_dir, "depts_bge_large.pkl")

#BGE模型路径
model_local_path = os.path.join(root_dir, "bge_model")

#CSV数据目录
data_dir = os.path.join(root_dir, "data")

#千问API配置
client = OpenAI(
    api_key="sk-e3976cbc86e04d6e8686b5a5d415b9ec",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)

#随机种子固定
def set_random_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

set_random_seed(42)

#GPU/CPU自动检测
device = "cuda" if torch.cuda.is_available() else "cpu"
model = SentenceTransformer(model_local_path, device=device)

#科室映射
DEPT_MAP = {
    "内科": "【科室】IM",
    "男科": "【科室】Andrology",
    "妇产科": "【科室】Obstetrics",
    "肿瘤科": "【科室】Oncology",
    "儿科": "【科室】Pediatrics",
    "外科": "【科室】Surgery",
    "全部科室": None
}
REVERSE_DEPT_MAP = {v: k for k, v in DEPT_MAP.items() if v is not None}

#工具函数
def clean_text(text):
    if text is None or text == "":
        return ""
    text = str(text).encode('utf-8', errors='ignore').decode('utf-8')
    text = re.sub(r'[^\u4e00-\u9fa50-9，。！？；：、（）《》""''·%℃mg ml ]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

@lru_cache(maxsize=10000)
def get_bge_embedding_cached(text: str):
    prefix = "为这个句子生成表示以用于检索相关文章："
    clean_input = clean_text(text).replace(prefix, "").strip()
    if not clean_input:
        return np.zeros(1024, dtype=np.float32) + 1e-6
    emb = model.encode(
        f"{prefix}{text}",
        convert_to_numpy=True,
        normalize_embeddings=True,
        device=device
    )
    return emb.astype(np.float32)

get_bge_embedding = get_bge_embedding_cached

#向量库加载
def load_vector_store_bge():
    index = faiss.read_index(index_path)
    with open(texts_path, "rb") as f:
        texts = pickle.load(f)
    with open(depts_path, "rb") as f:
        depts = pickle.load(f)
    print(f"✅ 成功加载向量库：共 {len(texts)} 条数据")
    return index, texts, depts


def search_similar(query: str, target_dept=None):
    index, texts, depts = load_vector_store_bge()
    q_emb = get_bge_embedding_cached(query)
    similarities, idx = index.search(np.array([q_emb]), len(texts))

    target_dept_code = DEPT_MAP.get(target_dept, None)
    is_exact_ask = False
    exact_answer = ""
    similar_texts = []
    matched_dept_codes = []

    query_clean = clean_text(query)
    redundant_words = ["您好", "请问", "麻烦", "这两天", "拿了", "泡水", "女婿", "女儿", "儿子", "时候", "给我"]
    for word in redundant_words:
        query_clean = query_clean.replace(word, "")
    query_clean = query_clean.strip()

#强制优先文本匹配，再看相似度
    #1.精准匹配ask：先直接对比文本，再看相似度,先清洗用户提问和库中问题（去掉 “您好” 等冗余词），文本完全一致且相似度≥0.6 则直接返回答案；
    for i, sim in zip(idx[0], similarities[0]):
        if i >= len(texts):
            continue
        text = texts[i]
        parts = [p.strip() for p in text.split("|")]
        if len(parts) < 3:
            continue
        dept_part = parts[0]
        ask_part = parts[1].replace("问题：", "").strip()
        answer_part = parts[2].replace("答案：", "").strip()

        #双向清洗ask_part，和用户输入完全一致
        ask_part_clean = clean_text(ask_part)
        for word in redundant_words:
            ask_part_clean = ask_part_clean.replace(word, "")
        ask_part_clean = ask_part_clean.strip()

        # 先判断文本是否完全匹配，再看相似度
        if ask_part_clean == query_clean and sim >= 0.6:
            if target_dept_code is None or dept_part == target_dept_code:
                is_exact_ask = True
                exact_answer = answer_part
                matched_dept_codes = [dept_part]
                break

    # 2. 关键词匹配
    if not is_exact_ask:
        for i, sim in zip(idx[0], similarities[0]):
            if i >= len(texts) or sim < 0.5:
                continue
            text = texts[i]
            parts = [p.strip() for p in text.split("|")]
            if len(parts) < 3:
                continue
            dept_part = parts[0]
            if target_dept_code and dept_part != target_dept_code:
                continue
            similar_texts.append(text)
            matched_dept_codes.append(dept_part)
            if len(similar_texts) >= 3:
                break

    print(f"\n📝 检索日志：")
    print(f"   精准匹配ask：{is_exact_ask}")
    print(f"   目标科室：{target_dept} → 编码：{target_dept_code}")
    print(f"   匹配科室编码：{list(set(matched_dept_codes))}")
    print(f"   相关文本数：{len(similar_texts)}")

    return is_exact_ask, exact_answer, similar_texts, matched_dept_codes

#千问AI联网搜索
def qwen_ai_search(question: str, dept: str = None):
    dept_str = dept if dept else "通用"
    prompt = f"""
你是专业的{dept_str}科室医疗咨询助手，请回答以下问题：
1. 语言通俗易懂，符合医疗规范；
2. 结尾必须提醒“本回答联网搜索，仅供参考，具体请遵医嘱”。

问题：{question}
"""
    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3
    )
    return response.choices[0].message.content.strip()

#整合向量库回答
def generate_summary(related_texts, query: str, dept: str = None):
    answers = []
    for text in related_texts:
        parts = [p.strip() for p in text.split("|")]
        if len(parts) < 3:
            continue
        answer_part = parts[2].replace("答案：", "").strip()
        answers.append(answer_part)

    dept_str = dept if dept else "通用"
    prompt = f"""
以{dept_str}科室医生的口吻，整合以下医疗信息回答用户问题，要求：
1. 语言口语化，不要机械罗列；
2. 逻辑清晰，200字左右；
3. 结尾提醒“本回答整合搜索，仅供参考，具体请遵医嘱”。

用户问题：{query}
参考信息：{chr(10).join(answers)}
"""
    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )
    return response.choices[0].message.content.strip()

#主问答函数
def rag_medical_answer(question: str, dept: str | None = None):
    question_clean = clean_text(question)
    redundant_words = ["您好", "请问", "麻烦问一下", "这两天", "拿了", "泡水", "女婿", "女儿", "儿子", "时候", "给我"]
    for word in redundant_words:
        question_clean = question_clean.replace(word, "")
    question_clean = question_clean.strip()

    if not question_clean:
        return "😯 请输入有效的健康问题！"

    is_exact_ask, exact_answer, similar_texts, matched_dept_codes = search_similar(question_clean, dept)

    cross_dept_tips = ""

    if dept and dept != "全部科室":
        # 情况1：有匹配数据，但匹配科室和用户选的不一样
        if len(matched_dept_codes) > 0:
            real_dept_names = []
            for d in matched_dept_codes:
                if d in REVERSE_DEPT_MAP:
                    real_dept_names.append(REVERSE_DEPT_MAP[d])
            real_dept_names = list(set(real_dept_names))

            if real_dept_names and dept not in real_dept_names:
                if len(real_dept_names) == 1:
                    cross_dept_tips = f"\n⚠️ 温馨提示：您当前选择的是【{dept}】，但该问题属于【{real_dept_names[0]}】范畴，建议您切换到【{real_dept_names[0]}】或【全部科室】重新查询，以便获得更准确的解答。\n\n"
                else:
                    cross_dept_tips = f"\n⚠️ 温馨提示：您当前选择的是【{dept}】，但该问题更适合【{','.join(real_dept_names)}】科室范畴，建议您切换到对应科室或【全部科室】重新查询。\n\n"

        # 情况2：无匹配数据，说明问题不属于当前科室，强制给引导
        else:
            cross_dept_tips = f"\n⚠️ 温馨提示：您当前选择的是【{dept}】，但未在该科室找到相关数据，建议您切换到【全部科室】或相关科室重新查询。\n\n"

    # 回答
    final_answer = ""
    if is_exact_ask:
        final_answer = exact_answer + "\n\n本回答仅供参考，具体请遵医嘱。"
    elif len(similar_texts) > 0:
        final_answer = generate_summary(similar_texts, question_clean, dept)
    else:
        final_answer = qwen_ai_search(question_clean, dept)

    final_answer = cross_dept_tips + final_answer
    return final_answer
#测试
if __name__ == "__main__":
    # 测试1：精准匹配ask（直接返回answer）
    print("=== 测试1：精准匹配ask ===")
    print(rag_medical_answer("现在18岁了，最近半年，发觉，性生活总是提不起劲，同时，每", dept="男科"))
    print("-" * 80)

    # 测试2：关键词匹配（整合输出）
    print("=== 测试2：关键词匹配 ===")
    print(rag_medical_answer("早泄 原因", dept="男科"))
    print("-" * 80)

    # 测试3：科室选错（引导切换）
    print("=== 测试3：科室选错 ===")
    print(rag_medical_answer("早泄 原因", dept="内科"))
    print("-" * 80)

    # 测试4：无匹配，千问AI联网
    print("=== 测试4：千问AI联网 ===")
    print(rag_medical_answer("高血压可以吃党参吗？", dept="内科"))
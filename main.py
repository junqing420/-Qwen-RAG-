from fastapi import FastAPI
from pydantic import BaseModel
from rag.qa_chain import rag_medical_answer
from auth import check_credentials, get_user_info

app = FastAPI(
    title="🏥 全科室智能医疗问答系统",
    description="基于Qwen+FAISS+RAG，覆盖男科/内科/妇产科/肿瘤科/儿科/外科全科室医疗问答",
    version="2.0"
)

#问答接口
class QueryRequest(BaseModel):
    question: str
    dept: str | None = None

@app.post("/api/chat")
def chat_endpoint(req: QueryRequest):
    try:
        answer = rag_medical_answer(req.question, req.dept)
        return {
            "code": 200,
            "question": req.question,
            "answer": answer
        }
    except Exception as e:
        return {
            "code": 500,
            "question": req.question,
            "answer": f"后端处理失败：{str(e)}",
            "error": str(e)
        }
@app.get("/")
def root():
    return {
        "status": "success",
        "message": "全科室医疗问答系统运行正常",
        "departments": ["男科", "内科", "妇产科", "肿瘤科", "儿科", "外科"]
    }
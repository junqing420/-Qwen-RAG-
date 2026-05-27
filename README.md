# 🏥 基于Qwen+RAG的全科室智能医疗问答系统

## 项目简介

本系统是一个基于Qwen大模型和RAG技术构建的全科室智能医疗问答系统，覆盖男科、内科、妇产科、肿瘤科、儿科、外科六大科室，提供精准的医疗知识问答服务。

## 核心特性

- **全科室覆盖**：支持男科、内科、妇产科、肿瘤科、儿科、外科六大科室
- **精准检索**：基于FAISS向量检索引擎，实现百万级医疗知识库的快速检索
- **智能问答**：整合向量库知识与大模型生成，提供专业医疗建议
- **多用户管理**：基于MySQL的用户登录系统，支持管理员权限管理
- **对话历史**：支持对话记录保存、导出功能
- **参数配置**：灵活的检索参数和大模型参数配置

## 项目结构

Qwen_RAG_Medical/
├── main.py              # FastAPI后端服务入口
├── streamlit_app.py     # Streamlit前端应用
├── auth.py              # 用户认证模块
├── user_manage.py       # 用户管理模块
├── db_config.py         # 数据库配置
├── rag/                 # RAG核心模块
│   ├── __init__.py
│   ├── qa_chain.py      # 问答链逻辑
│   └── vector_store.py  # 向量库构建与检索
├── data/                # 医疗数据CSV目录（需自行添加）
├── bge_model/           # BGE向量模型（需自行下载）
└── .venv/               # Python虚拟环境

### 环境要求

- Python 3.8+
- MySQL 5.7+
- 阿里云DashScope API Key（用于调用Qwen模型）


### 数据库配置

1. 创建MySQL数据库：
CREATE DATABASE medical_qa_system CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

2. 创建用户表：
CREATE TABLE sys_user (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    real_name VARCHAR(50),
    role VARCHAR(20) DEFAULT '医生',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
INSERT INTO sys_user (username, password, real_name, role) VALUES 
('admin', 'admin123', '系统管理员', '管理员');

3. 修改 `db_config.py` 中的数据库连接配置。

### 配置大模型API

在 `rag/qa_chain.py` 中配置阿里云DashScope API Key：
```python
client = OpenAI(
    api_key="your-api-key",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)
```
### 启动服务

**启动后端服务：**
uvicorn main:app --reload

**启动前端应用：**
streamlit run streamlit_app.py

访问地址：`http://localhost:8501`

## 功能模块

### 1. 智能问答
- 支持六大科室的医疗问题咨询
- 精准匹配知识库，提供专业回答
- 智能科室引导，当选择科室与问题不匹配时给出提示

### 2. 用户管理（管理员专属）
- 用户列表展示
- 添加新用户（支持自定义角色）
- 编辑用户信息
- 删除用户（保护管理员账号）

### 3. 知识库统计
- 各科室数据量统计展示
- 总数据量概览

### 4. 对话历史
- 当前会话历史查看
- 会话保存与加载
- 导出为JSON/TXT格式

### 5. 参数配置
- 检索条数（1-10）
- 大模型温度（0-1）
- Top P参数（0-1）
- 请求超时时间（5-60秒）

### 6. 系统设置
- 后端服务状态检测
- 大模型配置信息
- 当前用户信息
- 数据库连接状态

## 知识库数据

系统包含六大科室的医疗问答数据，总计约**79万+**条：

| 科室 | 数据量 |
|------|--------|
| 内科 | 220,606 |
| 妇产科 | 183,751 |
| 外科 | 115,991 |
| 儿科 | 101,602 |
| 男科 | 94,596 |
| 肿瘤科 | 75,553 |
| **总计** | **792,099** |

## 🔐 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| admin | admin123 | 管理员 |

## ⚠️ 重要提示

1. **医疗免责声明**：本系统提供的医疗建议仅供参考，不能替代专业医生诊断。
2. **数据安全**：确保数据库密码和API Key的安全保管。
3. **网络依赖**：大模型调用需要网络连接，确保服务器能访问阿里云API。

## 📝 API接口

### POST /api/chat

医疗问答接口

**请求体：**
```json
{
    "question": "高血压怎么调理？",
    "dept": "内科"
}
```

**响应：**
```json
{
    "code": 200,
    "question": "高血压怎么调理？",
    "answer": "高血压患者应注意低盐饮食..."
}
```

### GET /

健康检查接口

**响应：**
```json
{
    "status": "success",
    "message": "全科室医疗问答系统运行正常",
    "departments": ["男科", "内科", "妇产科", "肿瘤科", "儿科", "外科"]
}
```

import streamlit as st
import requests
import os
import json
from datetime import datetime
from auth import login_page
from user_manage import get_all_users, add_new_user, update_user, delete_user

#登录状态校验
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

#未登录时显示登录页
if not st.session_state["logged_in"]:
    login_page()
else:
    #页面全局配置
    st.set_page_config(
        page_title="智能医疗问答系统",
        layout="wide",
        page_icon="🏥",
        initial_sidebar_state="expanded"
    )

    #初始化会话
    if "history" not in st.session_state:
        st.session_state.history = [
            {"role": "assistant",
             "content": "您好！我是智能医疗问答小助手，请输入你的健康问题~"}
        ]

    #初始化系统配置
    if "system_config" not in st.session_state:
        st.session_state["system_config"] = {
            "top_k": 3,  # 检索条数
            "temperature": 0.7,  # 大模型温度
            "top_p": 0.8,  # 大模型top_p
            "enable_search": False,  # 是否联网搜索
            "timeout": 30  # 请求超时时间
        }

    #初始化用户管理状态
    if "edit_user_id" not in st.session_state:
        st.session_state.edit_user_id = None
    if "show_add_user" not in st.session_state:
        st.session_state.show_add_user = False

    #自定义医疗风CSS
    st.markdown("""
    <style>
    .stApp { background-color: #f7fbff; }
    .main-title { font-size: 34px; color: #0d47a1; font-weight: 700; text-align: center; }
    .sub-title { font-size: 18px; color: #546e7a; text-align: center; margin-bottom: 20px; }
    .stChatMessage { border-radius: 16px; padding: 12px; margin: 8px 0; box-shadow: 0 2px 8px rgba(13,71,161,0.1); }
    .user-card { border: 1px solid #e3f2fd; border-radius: 8px; padding: 12px; margin: 8px 0; background-color: #ffffff; }
    </style>
    """, unsafe_allow_html=True)

    #获取当前用户信息
    current_user = st.session_state.get("user_info", {})
    is_admin = current_user.get("role") == "管理员"

    #侧边栏
    with st.sidebar:
        st.title("📋 系统功能菜单")
        #构建菜单列表
        menu_list = [
            "🏠 系统首页",
            "💬 智能问答",
            "📊 知识库统计",
            "📜 对话历史",
            "⚙️ 参数配置",
            "🔧 系统设置"
        ]
        if is_admin:
            menu_list.insert(6, "👥 用户管理")  # 管理员专属菜单

        page = st.radio("功能导航", menu_list)
        st.divider()

        #科室筛选
        if page != "👥 用户管理":
            st.subheader("🏥 科室筛选")
            dept_list = ["全部科室", "男科", "内科", "妇产科", "肿瘤科", "儿科", "外科"]
            selected_dept = st.selectbox("选择咨询科室", dept_list)
            st.divider()

        #对话操作
        if page != "👥 用户管理":
            if st.button("🗑 清空全部对话"):
                st.session_state.history = [{"role": "assistant", "content": "对话已清空，请重新提问！"}]
                st.rerun()
            if st.button("💾 导出对话记录"):
                content = "\n\n".join([f"{m['role']}：{m['content']}" for m in st.session_state.history])
                st.download_button("下载TXT文件", content, file_name="医疗问答对话记录.txt")
            st.divider()

        #退出登录 + 显示用户信息
        st.write(f"👤 当前用户：{current_user.get('real_name', st.session_state['username'])}")
        st.write(f"🔑 角色：{current_user.get('role', '普通用户')}")
        #退出登录
        if st.button("🚪 退出登录"):
            #强制清空所有session状态
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

    #用户管理页面（仅管理员可见）
    if page == "👥 用户管理":
        #非管理员访问拦截
        if not is_admin:
            st.error("❌ 权限不足！仅系统管理员可访问用户管理页面")
            st.stop()

        st.markdown("<h1 class='main-title'>👥 系统用户管理</h1>", unsafe_allow_html=True)
        st.divider()


        #重置编辑状态
        def reset_edit_state():
            st.session_state.edit_user_id = None
            st.session_state.show_add_user = False


        #添加用户按钮
        col1, col2 = st.columns([8, 2])
        with col1:
            st.subheader("用户列表")
        with col2:
            if st.button("➕ 添加新用户", use_container_width=True):
                st.session_state.show_add_user = True
                st.session_state.edit_user_id = None

        #添加用户表单
        if st.session_state.show_add_user:
            st.markdown("### 🆕 添加新用户")
            with st.form("add_user_form", clear_on_submit=True):
                new_username = st.text_input("用户名", placeholder="请输入登录用户名", max_chars=50)
                new_password = st.text_input("初始密码", type="password", placeholder="请输入初始密码")
                new_real_name = st.text_input("真实姓名", placeholder="请输入用户真实姓名")
                #支持自定义角色的文本输入框
                new_role = st.text_input(
                    "用户角色",
                    value="医生",
                    placeholder="可自定义任意角色，如：护士、内科医生、管理员、药师"
                )

                col_submit, col_cancel = st.columns(2)
                with col_submit:
                    submit_add = st.form_submit_button("✅ 保存用户")
                with col_cancel:
                    cancel_add = st.form_submit_button("❌ 取消")

                if cancel_add:
                    reset_edit_state()
                    st.rerun()

                if submit_add:
                    if add_new_user(new_username, new_password, new_real_name, new_role):
                        st.success(f"✅ 用户 {new_username} 添加成功！初始密码：{new_password}")
                        reset_edit_state()
                        # 刷新页面
                        st.rerun()
                    else:
                        st.error("❌ 用户添加失败！用户名可能已存在或参数为空")

            st.divider()

        #编辑用户表单
        if st.session_state.edit_user_id:
            #获取待编辑用户信息
            users = get_all_users()
            edit_user = next((u for u in users if u["id"] == st.session_state.edit_user_id), None)
            if not edit_user:
                st.error("❌ 待编辑用户不存在！")
                st.session_state.edit_user_id = None
                st.rerun()

            st.markdown(f"### ✏️ 编辑用户：{edit_user['username']}")
            with st.form("edit_user_form", clear_on_submit=True):
                edit_real_name = st.text_input("真实姓名", value=edit_user["real_name"])
                #自定义文本输入框
                edit_role = st.text_input(
                    "用户角色",
                    value=edit_user["role"],
                    placeholder="可自定义任意角色，如：护士、内科医生、管理员、药师"
                )
                edit_new_password = st.text_input("重置密码（留空则不修改）", type="password")

                col_submit, col_cancel = st.columns(2)
                with col_submit:
                    submit_edit = st.form_submit_button("✅ 更新用户")
                with col_cancel:
                    cancel_edit = st.form_submit_button("❌ 取消")

                if cancel_edit:
                    reset_edit_state()
                    st.rerun()

                if submit_edit:
                    if update_user(st.session_state.edit_user_id, edit_real_name, edit_role, edit_new_password):
                        st.success("✅ 用户信息更新成功！")
                        reset_edit_state()
                        st.rerun()
                    else:
                        st.error("❌ 用户信息更新失败！")

            st.divider()

        #显示用户列表
        users = get_all_users()
        if not users:
            st.info("📭 暂无用户数据，请添加新用户")
        else:
            for idx, user in enumerate(users):
                with st.container():
                    st.markdown(f"""
                    <div class='user-card'>
                        <div style='display: flex; justify-content: space-between; align-items: center;'>
                            <div>
                                <strong>用户名：</strong>{user['username']} | 
                                <strong>真实姓名：</strong>{user['real_name']} | 
                                <strong>角色：</strong>{user['role']}
                            </div>
                            <div>
                                <small style='color: #757575;'>创建时间：{user['create_time'].strftime('%Y-%m-%d %H:%M')}</small>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    #操作按钮
                    col_edit, col_delete = st.columns([1, 1])
                    with col_edit:
                        #admin账号禁止编辑自身角色
                        if user["id"] == 1 and st.session_state.edit_user_id != 1:
                            st.button(
                                "✏️ 编辑",
                                key=f"edit_{user['id']}",
                                use_container_width=True,
                                disabled=True,
                                help="管理员账号禁止编辑"
                            )
                        else:
                            if st.button(
                                    "✏️ 编辑",
                                    key=f"edit_{user['id']}",
                                    use_container_width=True
                            ):
                                st.session_state.edit_user_id = user["id"]
                                st.session_state.show_add_user = False
                                st.rerun()

                    with col_delete:
                        #保护admin账号不被删除
                        if user["id"] == 1:
                            st.button(
                                "🗑 删除",
                                key=f"delete_{user['id']}",
                                use_container_width=True,
                                disabled=True,
                                help="管理员账号禁止删除"
                            )
                        else:
                            if st.button(
                                    "🗑 删除",
                                    key=f"delete_{user['id']}",
                                    use_container_width=True,
                                    type="primary"
                            ):
                                if delete_user(user["id"]):
                                    st.success(f"✅ 用户 {user['username']} 已删除！")
                                    st.rerun()
                                else:
                                    st.error("❌ 用户删除失败！")

                    if idx < len(users) - 1:
                        st.divider()

    #1.系统首页
    elif page == "🏠 系统首页":
        st.markdown("<h1 class='main-title'>🏥 基于Qwen+RAG的全科室智能医疗问答系统</h1>", unsafe_allow_html=True)
        st.markdown(
            "<p class='sub-title'>覆盖男科｜内科｜妇产科｜肿瘤科｜儿科｜外科 6大科室｜百万级医疗知识库｜精准检索问答</p>",
            unsafe_allow_html=True)
        st.divider()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.info("📚 知识库规模：全科室海量医疗问答数据")
        with col2:
            st.success("🤖 大模型：通义千问 Qwen-Turbo")
        with col3:
            st.warning("🔍 检索：FAISS向量相似度检索")

        st.subheader("✅ 系统核心功能")
        st.write("1. 全科室精准医疗问答，严格基于私有知识库，不编造信息")
        st.write("2. 支持科室筛选，定向咨询对应科室健康问题")
        st.write("3. 对话历史保存、一键导出")
        st.write("4. 知识库可视化统计、系统状态实时检测")
        st.write("5. 系统参数自定义配置，适配不同使用场景")
        st.write("6. 基于MySQL的多用户登录管理，权限隔离")
        if is_admin:
            st.write("7. 管理员专属：用户账号添加/修改/删除")

    #2.智能问答
    elif page == "💬 智能问答":
        st.markdown("<h1 class='main-title'>💬 智能医疗问答</h1>", unsafe_allow_html=True)
        st.markdown(f"<p class='sub-title'>当前咨询科室：{selected_dept}</p>", unsafe_allow_html=True)
        st.divider()

        #显示对话历史
        for msg in st.session_state.history:
            avatar = "👤" if msg["role"] == "user" else "🏥"
            with st.chat_message(msg["role"], avatar=avatar):
                st.write(msg["content"])

        #用户输入
        question = st.chat_input("请输入你的健康问题（如：高血压怎么调理、儿童发烧怎么办）...")
        #找到智能问答页面的接口调用部分（streamlit_app.py的「💬 智能问答」模块）
        if question:
            #拼接科室信息
            original_question = question  #保存原始问题
            if selected_dept != "全部科室":
                question = f"【{selected_dept}】{question}"

            st.session_state.history.append({"role": "user", "content": question})
            with st.chat_message("user", avatar="👤"):
                st.write(question)

            #调用后端
            with st.chat_message("assistant", avatar="🏥"):
                with st.spinner("🔍 正在检索全科室医疗知识库，生成专业回答..."):
                    try:
                        #递正确的参数名，确保JSON格式合法
                        req_data = {
                            "question": original_question,  #字段名必须和后端QueryRequest一致
                            "dept": selected_dept if selected_dept != "全部科室" else None
                        }
                        #打印请求参数（调试用）
                        print(f"📤 前端请求参数：{req_data}")

                        res = requests.post(
                            "http://127.0.0.1:8000/api/chat",
                            json=req_data,  # 确保用json参数传递，而非data
                            timeout=st.session_state["system_config"]["timeout"]
                        )
                        # 打印响应（调试用）
                        print(f"📥 后端响应状态码：{res.status_code}")
                        print(f"📥 后端响应内容：{res.text}")

                        #解析响应（兼容不同返回格式）
                        res_json = res.json()
                        answer = res_json.get("answer", "未获取到回答")
                        st.write(answer)
                        st.session_state.history.append({"role": "assistant", "content": answer})
                    except Exception as e:
                        error_msg = f"❌ 系统异常：{str(e)}，请确认后端已启动！"
                        st.error(error_msg)
                        # 打印详细异常（调试用）
                        print(f"❌ 前端调用异常：{e}")

    #3.知识库统计
    elif page == "📊 知识库统计":
        st.markdown("<h1 class='main-title'>📊 全科室知识库统计</h1>", unsafe_allow_html=True)
        st.divider()

        dept_data = {
            "男科": 94596,
            "内科": 220606,
            "妇产科": 183751,
            "肿瘤科": 75553,
            "儿科": 101602,
            "外科": 115991
        }
        total_data = 792099

        for dept_name, count in dept_data.items():
            st.metric(label=f"{dept_name} 科室数据量", value=f"{count} 条")

        st.divider()
        st.metric(label="📈 全科室总数据量", value=f"{total_data} 条")

    #4.对话历史记录
    elif page == "📜 对话历史":
        st.markdown("<h1 class='main-title'>📜 对话历史记录</h1>", unsafe_allow_html=True)
        st.divider()


        def save_history_to_file():
            history_data = {
                "username": st.session_state["username"],
                "datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "history": st.session_state["history"]
            }
            history_file = f"history_{st.session_state['username']}.json"
            with open(history_file, "w", encoding="utf-8") as f:
                json.dump(history_data, f, ensure_ascii=False, indent=2)


        def load_history_from_file():
            history_file = f"history_{st.session_state['username']}.json"
            if os.path.exists(history_file):
                with open(history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            return None


        saved_history = load_history_from_file()

        col1, col2 = st.columns([3, 1])
        with col1:
            st.subheader("当前会话历史")
            for i, msg in enumerate(st.session_state["history"]):
                role = "用户" if msg["role"] == "user" else "AI助手"
                st.markdown(f"**{role}：** {msg['content']}")
                if i < len(st.session_state["history"]) - 1:
                    st.divider()

            if st.button("💾 保存当前会话"):
                save_history_to_file()
                st.success("会话历史已保存到本地！")

        with col2:
            st.subheader("历史会话管理")
            if saved_history:
                st.write(f"📅 最后保存：{saved_history['datetime']}")
                if st.button("📤 加载保存的会话"):
                    st.session_state["history"] = saved_history["history"]
                    st.rerun()
            else:
                st.info("暂无保存的历史会话")

            if st.button("📥 导出为JSON"):
                history_json = json.dumps(st.session_state["history"], ensure_ascii=False, indent=2)
                st.download_button(
                    label="下载JSON文件",
                    data=history_json,
                    file_name=f"医疗问答历史_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )

            if st.button("🗑 清空历史", type="primary"):
                if st.checkbox("确认清空所有对话历史"):
                    st.session_state["history"] = [
                        {"role": "assistant",
                         "content": "您好！我是智能医疗问答小助手，请输入你的健康问题~"}
                    ]
                    st.rerun()

    #5.参数配置页面
    elif page == "⚙️ 参数配置":
        st.markdown("<h1 class='main-title'>⚙️ 系统参数配置</h1>", unsafe_allow_html=True)
        st.divider()

        with st.form("config_form"):
            col1, col2 = st.columns(2)
            with col1:
                st.subheader("检索配置")
                top_k = st.number_input("本地检索条数", min_value=1, max_value=10,
                                        value=st.session_state["system_config"]["top_k"])

                st.subheader("网络配置")
                timeout = st.number_input("请求超时时间(秒)", min_value=5, max_value=60,
                                          value=st.session_state["system_config"]["timeout"])

            with col2:
                st.subheader("大模型配置")
                temperature = st.slider("生成温度（0-1）", 0.0, 1.0,
                                        st.session_state["system_config"]["temperature"], 0.1)
                top_p = st.slider("Top P（0-1）", 0.0, 1.0,
                                  st.session_state["system_config"]["top_p"], 0.1)
                enable_search = st.checkbox("默认开启联网搜索",
                                            value=st.session_state["system_config"]["enable_search"])

            if st.form_submit_button("💾 保存配置"):
                st.session_state["system_config"].update({
                    "top_k": top_k,
                    "temperature": temperature,
                    "top_p": top_p,
                    "enable_search": enable_search,
                    "timeout": timeout
                })
                st.success("配置保存成功！")

        if st.button("🔄 重置默认配置"):
            st.session_state["system_config"] = {
                "top_k": 3, "temperature": 0.7, "top_p": 0.8,
                "enable_search": False, "timeout": 60
            }
            st.rerun()

        with st.expander("📖 配置参数说明"):
            st.write("1. 检索条数：本地向量库返回的相关知识数量")
            st.write("2. 生成温度：值越高回答越随机，越低越精准")
            st.write("3. Top P：控制回答的多样性，0.8为推荐值")
            st.write("4. 联网搜索：开启后可补充最新医疗知识")
            st.write("5. 超时时间：大模型请求最长等待时间")

    #6.系统设置
    elif page == "🔧 系统设置":
        st.markdown("<h1 class='main-title'>🔧 系统状态与配置</h1>", unsafe_allow_html=True)
        st.divider()

        st.subheader("🔌 后端服务状态")
        try:
            res = requests.get("http://127.0.0.1:8000", timeout=3)
            st.success("✅ 后端服务运行正常")
        except:
            st.error("❌ 后端服务未启动，请先运行 main.py")

        st.subheader("🔐 大模型配置")
        st.info("✅ 已接入通义千问Qwen-Turbo大模型")
        st.info("✅ 向量模型：TF-IDF（本地部署）")
        st.info("✅ 检索引擎：FAISS")

        st.subheader("📱 当前用户信息")
        st.write(f"用户名：{st.session_state['username']}")
        st.write(f"真实姓名：{current_user.get('real_name', '未设置')}")
        st.write(f"角色：{current_user.get('role', '普通用户')}")
        st.write(f"登录时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        st.subheader("🗄 数据库状态")
        try:
            from db_config import get_db_connection

            conn = get_db_connection()
            st.success("✅ MySQL数据库连接正常")
            conn.close()
        except Exception as e:
            st.error(f"❌ MySQL数据库连接失败：{str(e)}")
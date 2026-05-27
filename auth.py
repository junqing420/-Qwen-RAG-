import streamlit as st
from db_config import get_db_connection

def check_credentials(username: str, password: str) -> bool:
    # 去掉前后空格，解决看不见的空格问题
    username = username.strip()
    password = password.strip()

    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT password FROM sys_user WHERE username=%s", (username,))
            row = cursor.fetchone()
            if not row:
                return False
            return row["password"].strip() == password
    except Exception as e:
        st.error(f"数据库错误：{e}")
        return False
    finally:
        if conn:
            conn.close()

def get_user_info(username: str) -> dict:
    username = username.strip()
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT username, real_name, role FROM sys_user WHERE username=%s", (username,))
            return cursor.fetchone() or {}
    except:
        return {}
    finally:
        if conn:
            conn.close()

def login_page():
    #强制清空所有session缓存
    for k in list(st.session_state.keys()):
        if k != "_is_running":
            del st.session_state[k]

    st.markdown("""
    <style>
    .main-title {
        font-size:34px; color:#0d47a1; font-weight:700; text-align:center !important;
    }
    </style>""", unsafe_allow_html=True)

    st.markdown("<h1 class='main-title'>基于Qwen+RAG检索的智能医疗问答系统</h1>", unsafe_allow_html=True)
    st.divider()

    col1,col2,col3 = st.columns([1,2,1])
    with col2:
        un = st.text_input("用户名")
        pw = st.text_input("密码", type="password")
        if st.button("登录", use_container_width=True):
            if check_credentials(un, pw):
                st.session_state["logged_in"] = True
                st.session_state["username"] = un.strip()
                st.session_state["user_info"] = get_user_info(un.strip())
                st.success("登录成功")
                st.rerun()
            else:
                st.error("用户名或密码错误，请重试！")

def require_login():
    if "logged_in" not in st.session_state or not st.session_state["logged_in"]:
        login_page()
        st.stop()
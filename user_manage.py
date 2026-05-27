from db_config import get_db_connection
from datetime import datetime

def get_all_users():
    """获取所有用户列表"""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as c:
            c.execute(
                "SELECT id,username,real_name,role,create_time,update_time FROM sys_user ORDER BY create_time DESC")
            return c.fetchall() or []
    except Exception as e:
        print(f"查询用户列表失败：{str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def add_new_user(username, password, real_name, role="医生"):
    #去除首尾空格，避免空字符问题
    username = username.strip() if username else ""
    password = password.strip() if password else ""
    real_name = real_name.strip() if real_name else ""
    role = role.strip() if role else "doctor"  # 自定义角色，默认医生

    if not username or not password:
        return False

    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as c:
            #检查用户名唯一性
            c.execute("SELECT id FROM sys_user WHERE username=%s", (username,))
            if c.fetchone():
                return False  # 用户名已存在

            #插入用户
            c.execute(
                "INSERT INTO sys_user(username,password,real_name,role) VALUES(%s,%s,%s,%s)",
                (username, password, real_name, role)
            )
        conn.commit()
        return True
    except Exception as e:
        print(f"添加用户失败：{str(e)}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()


def update_user(user_id, real_name, role, new_password=None):
    """修改用户信息"""
    #处理空值，保留原数据
    real_name = real_name.strip() if real_name else None
    role = role.strip() if role else None
    new_password = new_password.strip() if new_password else None

    conn = None
    try:
        conn = get_db_connection()
        fields = []
        params = []

        if real_name:
            fields.append("real_name=%s")
            params.append(real_name)
        if role:  # 支持修改为任意自定义角色
            fields.append("role=%s")
            params.append(role)
        if new_password:
            fields.append("password=%s")
            params.append(new_password)

        if not fields:
            return False

        #拼接更新SQL
        sql = f"UPDATE sys_user SET {','.join(fields)},update_time=%s WHERE id=%s"
        params += [datetime.now(), user_id]

        with conn.cursor() as c:
            c.execute(sql, params)
        conn.commit()
        return c.rowcount > 0
    except Exception as e:
        print(f"修改用户失败：{str(e)}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()


def delete_user(user_id):
    """删除用户（保护admin账号不被删除）"""
    if user_id <= 1:  # 保护id=1的管理员账号
        return False

    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as c:
            c.execute("DELETE FROM sys_user WHERE id=%s", (user_id,))
        conn.commit()
        return c.rowcount > 0
    except Exception as e:
        print(f"删除用户失败：{str(e)}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()
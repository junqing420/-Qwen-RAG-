#MySQL数据库配置
import pymysql
from pymysql.cursors import DictCursor

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "linwei..",
    "database": "medical_qa_system",
    "charset": "utf8mb4"
}

#获取数据库连接
def get_db_connection():
    try:
        conn = pymysql.connect(
            **DB_CONFIG,
            cursorclass=DictCursor  # 返回字典格式的结果
        )
        return conn
    except Exception as e:
        print(f"数据库连接失败：{str(e)}")
        raise e
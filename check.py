from db_helper import DBHelper


def check_database():
    db = DBHelper()
    conn = db.get_connection()
    cursor = conn.cursor()

    print("🔍 正在检查补考表 (makeup_exam) 的真实数据...")
    cursor.execute("SELECT * FROM makeup_exam")
    makeups = cursor.fetchall()

    if not makeups:
        print("🚨 结果：表是空的！你刚才在界面上根本没有成功发布补考！")
    else:
        print("✅ 结果：表里有数据！具体内容如下：")
        for row in makeups:
            print(f"-> 补考ID: {row[0]}, 课程ID: {row[1]}, 状态(status): '{row[4]}'")

    cursor.close()
    conn.close()


if __name__ == '__main__':
    check_database()


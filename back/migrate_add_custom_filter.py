"""
数据库迁移：为 user_preferences 表添加 custom_filter_settings 字段
"""
import sqlite3
import logging
import sys

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

def migrate_database():
    """迁移数据库，添加 custom_filter_settings 字段"""
    db_path = 'instance/jobseek.db'
    
    try:
        # 连接数据库
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查字段是否已存在
        cursor.execute("PRAGMA table_info(user_preferences)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'custom_filter_settings' in columns:
            logging.info("✅ custom_filter_settings 字段已存在，无需迁移")
            return True
        
        # 添加新字段
        logging.info("🔧 正在添加 custom_filter_settings 字段...")
        cursor.execute("""
            ALTER TABLE user_preferences 
            ADD COLUMN custom_filter_settings TEXT
        """)
        
        conn.commit()
        logging.info("✅ 数据库迁移成功！custom_filter_settings 字段已添加")
        
        return True
        
    except sqlite3.Error as e:
        logging.error(f"❌ 数据库迁移失败: {e}")
        return False
        
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    logging.info("=" * 70)
    logging.info("开始数据库迁移...")
    logging.info("=" * 70)
    
    if migrate_database():
        logging.info("=" * 70)
        logging.info("迁移完成！")
        logging.info("=" * 70)
    else:
        logging.error("迁移失败！")
        sys.exit(1)


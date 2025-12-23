import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

class Config:
    """应用配置类"""
    
    # 基础配置
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-change-in-production'
    
    # 数据库配置
    DATABASE_TYPE = os.environ.get('DATABASE_TYPE', 'sqlite').lower()
    
    # MySQL 配置
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_USERNAME = os.environ.get('MYSQL_USERNAME', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'jobseek_db')
    
    # PostgreSQL 配置
    POSTGRES_HOST = os.environ.get('POSTGRES_HOST', 'localhost')
    POSTGRES_PORT = int(os.environ.get('POSTGRES_PORT', 5432))
    POSTGRES_USERNAME = os.environ.get('POSTGRES_USERNAME', 'postgres')
    POSTGRES_PASSWORD = os.environ.get('POSTGRES_PASSWORD', '')
    POSTGRES_DATABASE = os.environ.get('POSTGRES_DATABASE', 'jobseek_db')
    
    # MongoDB 配置
    MONGODB_HOST = os.environ.get('MONGODB_HOST', 'localhost')
    MONGODB_PORT = int(os.environ.get('MONGODB_PORT', 27017))
    MONGODB_USERNAME = os.environ.get('MONGODB_USERNAME', '')
    MONGODB_PASSWORD = os.environ.get('MONGODB_PASSWORD', '')
    MONGODB_DATABASE = os.environ.get('MONGODB_DATABASE', 'jobseek_db')
    
    # SQLite 配置
    SQLITE_DATABASE = os.environ.get('SQLITE_DATABASE', 'jobseek.db')
    
    # 飞书配置
    FEISHU_APP_ID = os.environ.get('FEISHU_APP_ID', 'cli_a8eb5acd74fa100b')
    FEISHU_APP_SECRET = os.environ.get('FEISHU_APP_SECRET', 'XfU6l48DiguMhjrH0JCUSbIL1AyieFcc')
    FEISHU_APP_TOKEN = os.environ.get('FEISHU_APP_TOKEN', 'KYb2bEXgPaSMI3sXktccKF6Un6b')
    FEISHU_TABLE_ID = os.environ.get('FEISHU_TABLE_ID', 'tbleX5LOVOpzjS6A')
    
    @staticmethod
    def get_database_uri():
        """根据配置返回数据库连接URI"""
        if Config.DATABASE_TYPE == 'mysql':
            return f"mysql+pymysql://{Config.MYSQL_USERNAME}:{Config.MYSQL_PASSWORD}@{Config.MYSQL_HOST}:{Config.MYSQL_PORT}/{Config.MYSQL_DATABASE}"
        elif Config.DATABASE_TYPE == 'postgresql':
            return f"postgresql://{Config.POSTGRES_USERNAME}:{Config.POSTGRES_PASSWORD}@{Config.POSTGRES_HOST}:{Config.POSTGRES_PORT}/{Config.POSTGRES_DATABASE}"
        elif Config.DATABASE_TYPE == 'mongodb':
            return f"mongodb://{Config.MONGODB_USERNAME}:{Config.MONGODB_PASSWORD}@{Config.MONGODB_HOST}:{Config.MONGODB_PORT}/{Config.MONGODB_DATABASE}"
        else:  # sqlite
            return f"sqlite:///{Config.SQLITE_DATABASE}"
    
    @staticmethod
    def get_mongodb_config():
        """获取MongoDB配置"""
        return {
            'host': Config.MONGODB_HOST,
            'port': Config.MONGODB_PORT,
            'username': Config.MONGODB_USERNAME,
            'password': Config.MONGODB_PASSWORD,
            'database': Config.MONGODB_DATABASE
        }

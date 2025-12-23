"""
使用 Flask-SQLAlchemy 初始化数据库
为了确保数据库结构与原有的 Flask 应用兼容
"""
from flask import Flask
from models import db, User, JobPosting
from config import Config
import sys

print("=" * 70)
print("🔨 使用 Flask 初始化数据库")
print("=" * 70)

app = Flask(__name__)
app.config['SECRET_KEY'] = Config.SECRET_KEY
app.config['SQLALCHEMY_DATABASE_URI'] = Config.get_database_uri()
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

with app.app_context():
    try:
        print("\n[1/3] 创建数据库表...")
        db.create_all()
        print("✅ 数据库表创建成功")
        
        print("\n[2/3] 创建默认管理员用户...")
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@jobseek.chat',
                full_name='系统管理员',
                is_admin=True
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
            print("✅ 管理员用户创建成功")
            print("   用户名: admin")
            print("   密码: admin123")
        else:
            print("✅ 管理员用户已存在")
        
        print("\n[3/3] 验证数据库...")
        user_count = User.query.count()
        job_count = JobPosting.query.count()
        print(f"✅ 用户数: {user_count}")
        print(f"✅ 职位数: {job_count}")
        
        print("\n" + "=" * 70)
        print("✅ 数据库初始化完成！")
        print("=" * 70)
        
    except Exception as e:
        print(f"\n❌ 数据库初始化失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


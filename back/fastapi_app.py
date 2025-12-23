"""
FastAPI 应用 - 替代 Flask 版本
继承原有的 SQLite 数据库 jobseek.db
"""
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime, timezone
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from contextlib import asynccontextmanager
from sqlalchemy import create_engine, desc, text
from sqlalchemy.orm import sessionmaker, Session
from apscheduler.schedulers.background import BackgroundScheduler
import requests
import time
import logging
import sys
import traceback
import os
from threading import Thread, Lock
from pathlib import Path

# 导入模型和配置
from fastapi_models import Base, User, JobPosting, FavoriteJob, SystemLog, UserPreference
from config import Config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('app.log', encoding='utf-8')
    ]
)

# 定义全局调度器变量
scheduler = None

# 定义 lifespan 事件处理器
@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global scheduler
    
    # 启动时执行
    logging.info("🚀 启动 FastAPI 应用...")
    
    # 确保数据库目录存在
    db_dir = Path("instance")
    db_dir.mkdir(exist_ok=True)
    logging.info(f"✅ 确保数据库目录存在: {db_dir.absolute()}")
    
    # 初始化数据库
    if not init_database():
        logging.error("数据库初始化失败")
    else:
        # 首次获取飞书数据
        logging.info("📥 首次加载飞书数据...")
        Thread(target=fetch_feishu_data, daemon=True).start()
        
        # 启动定时任务
        scheduler = init_scheduler()
        
        logging.info("=" * 70)
        logging.info("服务已启动！")
        logging.info(f"数据更新策略: 每{CACHE_UPDATE_INTERVAL/3600}小时自动更新")
        logging.info("=" * 70)
    
    yield  # 应用运行中
    
    # 关闭时执行
    logging.info("应用正在关闭...")
    if scheduler:
        scheduler.shutdown()
        logging.info("定时任务已关闭")

# 创建 FastAPI 应用
app = FastAPI(
    title="JobSeek API",
    description="求职信息管理系统 API",
    version="2.0.0",
    lifespan=lifespan
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 数据库配置
DATABASE_URL = f"sqlite:///instance/{Config.SQLITE_DATABASE}"

# 优化 SQLite 引擎配置
engine = create_engine(
    DATABASE_URL, 
    connect_args={
        "check_same_thread": False,
        "timeout": 60,  # 增加超时时间到60秒
    },
    pool_pre_ping=True,    # 连接前检查连接是否有效
    pool_recycle=1800,     # 30分钟后回收连接
    pool_size=3,           # 减小连接池大小，SQLite不需要太多连接
    max_overflow=5,        # 减小溢出连接数
    echo=False             # 不输出SQL日志
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 数据库操作锁（确保串行处理）
db_lock = Lock()

# 飞书配置
APP_ID = Config.FEISHU_APP_ID
APP_SECRET = Config.FEISHU_APP_SECRET
APP_TOKEN = Config.FEISHU_APP_TOKEN
TABLE_ID = Config.FEISHU_TABLE_ID

# 缓存配置
cache = {
    "data": None,
    "last_update": 0,
    "is_updating": False
}
CACHE_UPDATE_INTERVAL = 21600  # 6小时

# ==================== 依赖注入 ====================

def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==================== Pydantic 模型 ====================

class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: Optional[str] = None

class UserLogin(BaseModel):
    username: str
    password: str

class FavoriteJobCreate(BaseModel):
    user_id: int
    feishu_record_id: Optional[str] = None
    updateDate: Optional[str] = None
    company: Optional[str] = None
    position: Optional[str] = None
    location: Optional[str] = None
    industry: Optional[str] = None
    nature: Optional[str] = None
    object: Optional[str] = None
    ddl: Optional[str] = None
    announcementUrl: Optional[str] = None
    submitUrl: Optional[str] = None
    interviewLink: Optional[str] = None
    submitDate: Optional[str] = None
    progress: Optional[str] = None
    reminder: Optional[str] = None
    notes: Optional[str] = None

class FavoriteJobUpdate(BaseModel):
    user_id: Optional[int] = None
    updateDate: Optional[str] = None
    company: Optional[str] = None
    position: Optional[str] = None
    location: Optional[str] = None
    industry: Optional[str] = None
    nature: Optional[str] = None
    object: Optional[str] = None
    ddl: Optional[str] = None
    announcementUrl: Optional[str] = None
    submitUrl: Optional[str] = None
    interviewLink: Optional[str] = None
    submitDate: Optional[str] = None
    progress: Optional[str] = None
    reminder: Optional[str] = None
    notes: Optional[str] = None

class FavoriteCheckRequest(BaseModel):
    user_id: int
    company: str
    updateDate: Optional[str] = None
    object: Optional[str] = None

# ==================== 飞书数据同步 ====================

def get_tenant_access_token():
    """获取飞书访问令牌"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    data = {"app_id": APP_ID, "app_secret": APP_SECRET}
    resp = requests.post(url, json=data).json()
    return resp["tenant_access_token"]

def fetch_feishu_data():
    """从飞书获取表格数据并写入数据库"""
    if cache["is_updating"]:
        logging.info("⏸️ 数据更新已在进行中，跳过本次更新")
        return False
    
    cache["is_updating"] = True
    logging.info("🔄 开始更新飞书数据...")
    
    try:
        token = get_tenant_access_token()
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{TABLE_ID}/records"
        headers = {"Authorization": f"Bearer {token}"}
        
        all_records = []
        page_token = None
        page_count = 0
        
        while True:
            page_count += 1
            params = {"page_size": 500}
            if page_token:
                params["page_token"] = page_token
            
            logging.info(f"📄 正在获取第 {page_count} 页数据...")
            
            try:
                resp = requests.get(url, headers=headers, params=params, timeout=30)
                resp.raise_for_status()
                resp_data = resp.json()
            except requests.exceptions.RequestException as e:
                logging.error(f"❌ 第 {page_count} 页网络请求失败: {e}")
                cache["is_updating"] = False
                return False
            
            if resp_data.get('code') == 0 and "data" in resp_data and "items" in resp_data["data"]:
                page_records = []
                for item in resp_data["data"]["items"]:
                    record = {
                        "record_id": item.get("record_id"),
                        "fields": item.get("fields", {})
                    }
                    page_records.append(record)
                    
                    # 调试：打印第一条记录的字段名
                    if page_count == 1 and len(page_records) == 1:
                        field_names = list(item.get("fields", {}).keys())
                        logging.info(f"📝 飞书数据字段名列表: {field_names}")
                
                all_records.extend(page_records)
                logging.info(f"✅ 第 {page_count} 页获取到 {len(page_records)} 条记录")
                
                if resp_data["data"].get("has_more") and resp_data["data"].get("page_token"):
                    page_token = resp_data["data"]["page_token"]
                    time.sleep(0.1)
                else:
                    logging.info(f"✅ 所有数据获取完成，共 {len(all_records)} 条记录")
                    break
            else:
                error_msg = resp_data.get('msg', 'unknown error')
                logging.error(f"❌ 第 {page_count} 页API请求失败: {error_msg}")
                if resp_data.get('code') == 99991663:
                    logging.warning("⚠️ 触发API限流，等待后重试...")
                    time.sleep(2)
                    continue
                cache["is_updating"] = False
                return False
        
        # 写入数据库
        logging.info("💾 开始将数据写入数据库...")
        success_count = save_jobs_to_database(all_records)
        logging.info(f"✅ 成功写入数据库 {success_count} 条记录")
        
        # 从数据库重新加载数据到缓存（确保缓存和数据库一致）
        logging.info("📦 从数据库加载数据到缓存...")
        db = SessionLocal()
        try:
            jobs = db.query(JobPosting).filter_by(is_active=True).order_by(desc(JobPosting.pub_date)).all()
            job_list = [job.to_dict() for job in jobs]
            
            cache["data"] = {
                "code": 0,
                "msg": "success",
                "data": {
                    "records": job_list,  # 现在缓存的是数据库数据，不是飞书原始数据
                    "total": len(job_list),
                    "has_more": False
                }
            }
            logging.info(f"✅ 缓存已更新：{len(job_list)} 条数据库记录")
            
            # 执行 checkpoint，将 WAL 日志合并到主数据库文件
            logging.info("🔄 执行 WAL checkpoint...")
            db.execute(text("PRAGMA wal_checkpoint(FULL)"))
            db.commit()
            logging.info("✅ Checkpoint 完成，主数据库文件已更新")
        finally:
            db.close()
        
        cache["last_update"] = time.time()
        cache["is_updating"] = False
        
        update_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        logging.info(f"✅ 数据更新完成！数据库: {success_count} 条，缓存: {cache['data']['data']['total']} 条，更新时间: {update_time}")
        return True
            
    except Exception as e:
        logging.error(f"❌ 获取数据异常: {e}")
        traceback.print_exc()
        cache["is_updating"] = False
        return False

def save_jobs_to_database(records):
    """将飞书记录保存到数据库"""
    # 使用锁确保串行处理，避免SQLite并发问题
    with db_lock:
        # 提取文本内容的辅助函数
        def extract_text(field):
            if not field:
                return None
            if isinstance(field, list) and len(field) > 0:
                if isinstance(field[0], dict) and 'text' in field[0]:
                    return field[0]['text']
            elif isinstance(field, dict) and 'text' in field:
                return field['text']
            elif isinstance(field, str):
                return field
            return None
        
        # 格式化日期
        def format_date(date_str):
            if not date_str:
                return None
            try:
                date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                return date_obj.strftime('%Y/%m/%d')
            except:
                return date_str
        
        success_count = 0
        update_count = 0
        insert_count = 0
        deleted_count = 0
        
        db = None
        try:
            # 创建数据库会话
            db = SessionLocal()
            
            # 配置SQLite参数，优化性能
            db.execute(text("PRAGMA journal_mode=WAL"))
            db.execute(text("PRAGMA synchronous=NORMAL"))
            db.execute(text("PRAGMA busy_timeout=60000"))  # 60秒超时
            db.execute(text("PRAGMA cache_size=-64000"))   # 64MB缓存
            db.execute(text("PRAGMA temp_store=MEMORY"))
            db.commit()
            
            # 第一阶段：一次性加载所有现有记录到内存（避免后续逐条查询）
            logging.info("📊 加载现有记录到内存...")
            existing_jobs = db.query(JobPosting).all()
            existing_jobs_map = {job.feishu_record_id: job for job in existing_jobs if job.feishu_record_id}
            existing_ids = set(existing_jobs_map.keys())
            logging.info(f"📊 已加载 {len(existing_jobs_map)} 条现有记录")
            
            # 获取本次更新的所有record_id
            new_ids = {record['record_id'] for record in records if record.get('record_id')}
            
            # 删除不在新数据中的记录
            deleted_ids = existing_ids - new_ids
            if deleted_ids:
                logging.info(f"🗑️ 准备删除 {len(deleted_ids)} 条过期记录...")
                db.query(JobPosting).filter(JobPosting.feishu_record_id.in_(deleted_ids)).delete(synchronize_session=False)
                db.commit()
                deleted_count = len(deleted_ids)
                logging.info(f"🗑️ 已删除 {deleted_count} 条过期记录")
            
            # 第二阶段：准备更新的记录和插入的记录
            records_to_update = []
            records_to_insert = []
            
            logging.info("🔄 准备批量更新/插入数据...")
            for record in records:
                record_id = record.get('record_id')
                if not record_id:
                    continue
                
                fields = record.get('fields', {})
                
                # 提取字段
                title = extract_text(fields.get('title'))
                company = extract_text(fields.get('company'))
                position = extract_text(fields.get('position'))
                location = extract_text(fields.get('base'))
                industry = extract_text(fields.get('industry'))
                nature = extract_text(fields.get('性质2'))
                obj = extract_text(fields.get('object'))
                ddl = extract_text(fields.get('ddl'))
                job_type = extract_text(fields.get('type'))  # 提取类型字段
                link = fields.get('link')
                toudi_link = extract_text(fields.get('toudilink'))
                pub_date_raw = fields.get('pubDate')
                pub_date = format_date(pub_date_raw) if pub_date_raw else None
                
                # 调试：记录第一条有type字段的数据
                if job_type and len(records_to_update) + len(records_to_insert) < 5:
                    logging.info(f"📝 调试：发现type字段 - 公司: {company}, type: {job_type}")
                
                # 检查是否已存在（使用内存中的映射，避免数据库查询）
                if record_id in existing_jobs_map:
                    # 更新现有记录
                    existing_job = existing_jobs_map[record_id]
                    existing_job.title = title
                    existing_job.company = company
                    existing_job.position = position
                    existing_job.location = location
                    existing_job.industry = industry
                    existing_job.nature = nature
                    existing_job.object = obj
                    existing_job.ddl = ddl
                    existing_job.type = job_type
                    existing_job.link = link
                    existing_job.toudi_link = toudi_link
                    existing_job.pub_date = pub_date
                    existing_job.updated_at = datetime.now(timezone.utc)
                    records_to_update.append(existing_job)
                else:
                    # 准备插入新记录
                    new_job = JobPosting(
                        feishu_record_id=record_id,
                        title=title,
                        company=company,
                        position=position,
                        location=location,
                        industry=industry,
                        nature=nature,
                        object=obj,
                        ddl=ddl,
                        type=job_type,
                        link=link,
                        toudi_link=toudi_link,
                        pub_date=pub_date
                    )
                    records_to_insert.append(new_job)
            
            # 第三阶段：批量提交更新和插入
            batch_size = 200  # 批量提交大小
            
            # 批量更新（所有更改已在内存中完成，一次性提交）
            if records_to_update:
                logging.info(f"📝 开始批量更新 {len(records_to_update)} 条记录...")
                try:
                    db.commit()  # 一次性提交所有更新
                    update_count = len(records_to_update)
                    logging.info(f"✅ 批量更新完成：{update_count} 条")
                except Exception as e:
                    db.rollback()
                    logging.error(f"❌ 批量更新失败: {e}")
                    raise
            
            # 批量插入（分批插入以避免事务过大）
            if records_to_insert:
                logging.info(f"📝 开始批量插入 {len(records_to_insert)} 条记录...")
                for i in range(0, len(records_to_insert), batch_size):
                    batch = records_to_insert[i:i + batch_size]
                    try:
                        db.bulk_save_objects(batch)
                        db.commit()
                        insert_count += len(batch)
                        if (i // batch_size + 1) % 5 == 0 or i + batch_size >= len(records_to_insert):
                            logging.info(f"💾 已插入 {insert_count}/{len(records_to_insert)} 条记录")
                    except Exception as e:
                        db.rollback()
                        logging.error(f"❌ 批量插入失败（批次 {i//batch_size + 1}）: {e}")
                        raise
                logging.info(f"✅ 批量插入完成：{insert_count} 条")
            
            success_count = len(records_to_update) + len(records_to_insert)
            logging.info(f"✅ 数据库更新完成：新增 {insert_count} 条，更新 {update_count} 条，删除 {deleted_count} 条")
            
            return success_count
            
        except Exception as e:
            if db:
                db.rollback()
            logging.error(f"❌ 保存数据到数据库失败: {e}")
            traceback.print_exc()
            return success_count  # 返回已处理的数量
        finally:
            if db:
                db.close()

# ==================== 飞书数据API ====================

@app.get("/api/jobs")
async def get_jobs(force_db: bool = False, db: Session = Depends(get_db)):
    """API接口：从数据库获取职位数据（推荐使用）
    
    优先返回缓存（缓存源自数据库），如果缓存失效则从数据库读取
    参数 force_db=true 可强制从数据库读取
    """
    try:
        # 如果有有效的缓存且不强制从数据库读取，直接返回缓存
        if not force_db and cache["data"] is not None:
            cache_age = time.time() - cache["last_update"]
            if cache_age < CACHE_UPDATE_INTERVAL:
                logging.info(f"✅ 返回缓存数据（缓存年龄: {int(cache_age)}秒）")
                return cache["data"]
        
        # 缓存失效或强制从数据库读取
        logging.info("📖 从数据库读取数据...")
        
        # 如果数据库为空，触发首次同步
        job_count = db.query(JobPosting).count()
        if job_count == 0:
            logging.info("📭 数据库为空，首次同步数据...")
            fetch_feishu_data()
            # 同步后缓存已更新，直接返回
            if cache["data"]:
                return cache["data"]
        
        # 查询所有活跃的职位，按发布日期倒序
        jobs = db.query(JobPosting).filter_by(is_active=True).order_by(desc(JobPosting.pub_date)).all()
        
        # 转换为字典格式
        job_list = [job.to_dict() for job in jobs]
        
        result = {
            "code": 0,
            "msg": "success",
            "data": {
                "records": job_list,
                "total": len(job_list),
                "has_more": False
            }
        }
        
        # 更新缓存
        cache["data"] = result
        cache["last_update"] = time.time()
        logging.info(f"✅ 从数据库返回 {len(job_list)} 条记录，缓存已更新")
        
        return result
        
    except Exception as e:
        logging.error(f"❌ 从数据库获取职位数据失败: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"获取数据失败: {str(e)}")

@app.get("/api/feishu-data")
async def get_feishu_data(db: Session = Depends(get_db)):
    """API接口：获取飞书数据（兼容旧接口，现在也从数据库读取）
    
    注意：此接口已改为从数据库读取，不再直接返回飞书API数据
    建议使用 /api/jobs 接口
    """
    logging.warning("⚠️ 使用了旧接口 /api/feishu-data，建议改用 /api/jobs")
    
    # 触发后台更新（如果需要）
    if (time.time() - cache["last_update"]) > CACHE_UPDATE_INTERVAL and not cache["is_updating"]:
        logging.info("🔄 缓存已过期，启动后台更新...")
        Thread(target=fetch_feishu_data, daemon=True).start()
    
    # 返回数据库数据（通过缓存或直接查询）
    return await get_jobs(force_db=False, db=db)

@app.get("/api/refresh")
async def refresh_data():
    """API接口：强制刷新数据"""
    success = fetch_feishu_data()
    return {"success": success, "message": "数据刷新成功" if success else "数据刷新失败"}

@app.get("/api/health")
async def health_check():
    """健康检查端点"""
    current_time = time.time()
    last_update_time = datetime.fromtimestamp(cache["last_update"]).strftime('%Y-%m-%d %H:%M:%S') if cache["last_update"] > 0 else "从未更新"
    time_since_update = int(current_time - cache["last_update"]) if cache["last_update"] > 0 else 0
    next_update_in = max(0, CACHE_UPDATE_INTERVAL - time_since_update)
    
    return {
        "status": "healthy",
        "timestamp": current_time,
        "cache_status": "active" if cache["data"] else "inactive",
        "is_updating": cache["is_updating"],
        "last_update": last_update_time,
        "time_since_update_seconds": time_since_update,
        "next_update_in_seconds": next_update_in,
        "update_interval_hours": CACHE_UPDATE_INTERVAL / 3600,
        "data_count": len(cache["data"]["data"]["records"]) if cache["data"] else 0
    }

@app.get("/api/debug/types")
async def debug_types(db: Session = Depends(get_db)):
    """调试端点：查看数据库中的type字段分布"""
    try:
        # 查询所有不同的type值及其数量
        result = db.execute(text("""
            SELECT type, COUNT(*) as count 
            FROM job_postings 
            WHERE is_active = 1
            GROUP BY type 
            ORDER BY count DESC
        """))
        
        type_stats = [{"type": row[0] or "空值", "count": row[1]} for row in result.fetchall()]
        
        # 获取几个示例数据
        sample_jobs = db.query(JobPosting).filter(JobPosting.type.isnot(None)).limit(5).all()
        samples = [{"company": job.company, "type": job.type} for job in sample_jobs]
        
        return {
            "code": 0,
            "message": "success",
            "data": {
                "type_distribution": type_stats,
                "samples": samples,
                "total_jobs": sum(stat["count"] for stat in type_stats)
            }
        }
    except Exception as e:
        logging.error(f"❌ 调试接口失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ==================== 用户认证API ====================

@app.post("/api/auth/register")
async def register(user_data: UserRegister, request: Request, db: Session = Depends(get_db)):
    """用户注册"""
    try:
        # 检查用户名是否已存在
        if db.query(User).filter_by(username=user_data.username).first():
            raise HTTPException(status_code=400, detail="用户名已存在")
        
        # 检查邮箱是否已存在
        if db.query(User).filter_by(email=user_data.email).first():
            raise HTTPException(status_code=400, detail="邮箱已被注册")
        
        # 创建新用户
        user = User(
            username=user_data.username,
            email=user_data.email,
            full_name=user_data.full_name or user_data.username
        )
        user.set_password(user_data.password)
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        # 记录日志
        log = SystemLog(
            level='INFO',
            message=f'新用户注册: {user.username}',
            module='auth',
            user_id=user.id,
            ip_address=request.client.host,
            user_agent=request.headers.get('User-Agent')
        )
        db.add(log)
        db.commit()
        
        logging.info(f"✅ 新用户注册成功: {user.username}")
        
        return {
            'code': 0,
            'message': '注册成功',
            'data': {
                'user': user.to_dict()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logging.error(f"❌ 注册失败: {e}")
        raise HTTPException(status_code=500, detail=f"注册失败: {str(e)}")

@app.post("/api/auth/login")
async def login(user_data: UserLogin, request: Request, db: Session = Depends(get_db)):
    """用户登录"""
    try:
        # 查找用户（支持用户名或邮箱登录）
        user = db.query(User).filter(
            (User.username == user_data.username) | (User.email == user_data.username)
        ).first()
        
        if not user:
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        
        # 验证密码
        if not user.check_password(user_data.password):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        
        # 检查用户是否被禁用
        if not user.is_active:
            raise HTTPException(status_code=403, detail="账户已被禁用，请联系管理员")
        
        # 更新最后登录时间
        user.last_login = datetime.now(timezone.utc)
        db.commit()
        
        # 记录日志
        log = SystemLog(
            level='INFO',
            message=f'用户登录: {user.username}',
            module='auth',
            user_id=user.id,
            ip_address=request.client.host,
            user_agent=request.headers.get('User-Agent')
        )
        db.add(log)
        db.commit()
        
        logging.info(f"✅ 用户登录成功: {user.username}")
        
        return {
            'code': 0,
            'message': '登录成功',
            'data': {
                'user': user.to_dict()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logging.error(f"❌ 登录失败: {e}")
        raise HTTPException(status_code=500, detail=f"登录失败: {str(e)}")

@app.get("/api/auth/check")
async def check_auth():
    """检查用户是否登录"""
    return {
        'code': 0,
        'message': 'Auth check endpoint',
        'data': {
            'authenticated': False
        }
    }

@app.get("/api/users/{user_id}")
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """获取用户信息"""
    try:
        user = db.query(User).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="用户不存在")
        
        return {
            'code': 0,
            'message': '成功',
            'data': {
                'user': user.to_dict()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"❌ 获取用户信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取用户信息失败: {str(e)}")

# ==================== 收藏职位API ====================

@app.get("/api/favorites")
async def get_favorites(user_id: int, db: Session = Depends(get_db)):
    """获取用户收藏的所有职位"""
    try:
        if not user_id:
            raise HTTPException(status_code=400, detail="缺少用户ID参数")
        
        # 查询用户的所有收藏职位，按创建时间倒序排列
        favorites = db.query(FavoriteJob).filter_by(user_id=user_id).order_by(desc(FavoriteJob.created_at)).all()
        
        return {
            'code': 0,
            'message': '成功',
            'data': {
                'favorites': [fav.to_dict() for fav in favorites],
                'total': len(favorites)
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"❌ 获取收藏列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取收藏列表失败: {str(e)}")

@app.post("/api/favorites")
async def add_favorite(favorite_data: FavoriteJobCreate, db: Session = Depends(get_db)):
    """添加收藏职位"""
    try:
        # 创建新的收藏记录
        favorite = FavoriteJob(
            user_id=favorite_data.user_id,
            feishu_record_id=favorite_data.feishu_record_id,
            update_date=favorite_data.updateDate,
            company=favorite_data.company,
            position=favorite_data.position,
            location=favorite_data.location,
            industry=favorite_data.industry,
            nature=favorite_data.nature,
            object=favorite_data.object,
            ddl=favorite_data.ddl,
            announcement_url=favorite_data.announcementUrl,
            submit_url=favorite_data.submitUrl,
            interview_link=favorite_data.interviewLink,
            submit_date=favorite_data.submitDate,
            progress=favorite_data.progress,
            reminder=favorite_data.reminder,
            notes=favorite_data.notes
        )
        
        db.add(favorite)
        db.commit()
        db.refresh(favorite)
        
        logging.info(f"✅ 用户 {favorite_data.user_id} 添加收藏: {favorite_data.company} (record_id: {favorite_data.feishu_record_id})")
        
        return {
            'code': 0,
            'message': '添加成功',
            'data': {
                'favorite': favorite.to_dict()
            }
        }
        
    except Exception as e:
        db.rollback()
        logging.error(f"❌ 添加收藏失败: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"添加收藏失败: {str(e)}")

@app.put("/api/favorites/{favorite_id}")
async def update_favorite(favorite_id: int, favorite_data: FavoriteJobUpdate, db: Session = Depends(get_db)):
    """更新收藏职位"""
    try:
        # 查找收藏记录
        favorite = db.query(FavoriteJob).filter_by(id=favorite_id).first()
        if not favorite:
            raise HTTPException(status_code=404, detail="收藏记录不存在")
        
        # 验证用户权限
        if favorite_data.user_id and favorite.user_id != favorite_data.user_id:
            raise HTTPException(status_code=403, detail="无权限修改此记录")
        
        # 更新字段
        if favorite_data.updateDate is not None:
            favorite.update_date = favorite_data.updateDate
        if favorite_data.company is not None:
            favorite.company = favorite_data.company
        if favorite_data.position is not None:
            favorite.position = favorite_data.position
        if favorite_data.location is not None:
            favorite.location = favorite_data.location
        if favorite_data.industry is not None:
            favorite.industry = favorite_data.industry
        if favorite_data.nature is not None:
            favorite.nature = favorite_data.nature
        if favorite_data.object is not None:
            favorite.object = favorite_data.object
        if favorite_data.ddl is not None:
            favorite.ddl = favorite_data.ddl
        if favorite_data.announcementUrl is not None:
            favorite.announcement_url = favorite_data.announcementUrl
        if favorite_data.submitUrl is not None:
            favorite.submit_url = favorite_data.submitUrl
        if favorite_data.interviewLink is not None:
            favorite.interview_link = favorite_data.interviewLink
        if favorite_data.submitDate is not None:
            favorite.submit_date = favorite_data.submitDate
        if favorite_data.progress is not None:
            favorite.progress = favorite_data.progress
        if favorite_data.reminder is not None:
            favorite.reminder = favorite_data.reminder
        if favorite_data.notes is not None:
            favorite.notes = favorite_data.notes
        
        db.commit()
        db.refresh(favorite)
        
        logging.info(f"✅ 更新收藏记录 ID: {favorite_id}")
        
        return {
            'code': 0,
            'message': '更新成功',
            'data': {
                'favorite': favorite.to_dict()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logging.error(f"❌ 更新收藏失败: {e}")
        raise HTTPException(status_code=500, detail=f"更新收藏失败: {str(e)}")

@app.delete("/api/favorites/{favorite_id}")
async def delete_favorite(favorite_id: int, user_id: Optional[int] = None, db: Session = Depends(get_db)):
    """删除收藏职位"""
    try:
        # 查找收藏记录
        favorite = db.query(FavoriteJob).filter_by(id=favorite_id).first()
        if not favorite:
            raise HTTPException(status_code=404, detail="收藏记录不存在")
        
        # 验证用户权限
        if user_id and favorite.user_id != user_id:
            raise HTTPException(status_code=403, detail="无权限删除此记录")
        
        db.delete(favorite)
        db.commit()
        
        logging.info(f"✅ 删除收藏记录 ID: {favorite_id}")
        
        return {
            'code': 0,
            'message': '删除成功'
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logging.error(f"❌ 删除收藏失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除收藏失败: {str(e)}")

@app.post("/api/favorites/check")
async def check_favorite(check_data: FavoriteCheckRequest, db: Session = Depends(get_db)):
    """检查职位是否已收藏"""
    try:
        # 查找是否存在相同的收藏记录
        query = db.query(FavoriteJob).filter_by(user_id=check_data.user_id, company=check_data.company)
        
        if check_data.updateDate:
            query = query.filter_by(update_date=check_data.updateDate)
        if check_data.object:
            query = query.filter_by(object=check_data.object)
        
        favorite = query.first()
        
        return {
            'code': 0,
            'message': '成功',
            'data': {
                'is_favorited': favorite is not None,
                'favorite_id': favorite.id if favorite else None
            }
        }
        
    except Exception as e:
        logging.error(f"❌ 检查收藏状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"检查收藏状态失败: {str(e)}")

# ==================== 数据库初始化 ====================

def migrate_database():
    """数据库迁移：添加新字段"""
    db = None
    try:
        db = SessionLocal()
        
        # 检查 job_postings 表是否存在 type 列
        result = db.execute(text("PRAGMA table_info(job_postings)"))
        columns = [row[1] for row in result.fetchall()]
        
        if 'type' not in columns:
            logging.info("🔄 开始数据库迁移：添加 type 列...")
            db.execute(text("ALTER TABLE job_postings ADD COLUMN type VARCHAR(100)"))
            db.commit()
            logging.info("✅ 数据库迁移完成：已添加 type 列")
        else:
            logging.info("✅ 数据库结构已是最新版本")
        
        return True
        
    except Exception as e:
        if db:
            db.rollback()
        logging.error(f"❌ 数据库迁移失败: {e}")
        traceback.print_exc()
        return False
    finally:
        if db:
            db.close()

def init_database():
    """初始化数据库"""
    try:
        logging.info("开始创建数据库表...")
        Base.metadata.create_all(bind=engine)
        logging.info("✅ 数据库表创建成功")
        
        # 执行数据库迁移
        migrate_database()
        
        db = SessionLocal()
        try:
            # 创建默认管理员用户（如果不存在）
            admin_user = db.query(User).filter_by(username='admin').first()
            if not admin_user:
                admin_user = User(
                    username='admin',
                    email='admin@jobseek.chat',
                    full_name='系统管理员',
                    is_admin=True
                )
                admin_user.set_password('admin123')
                db.add(admin_user)
                db.commit()
                logging.info("✅ 默认管理员用户创建成功 (用户名: admin, 密码: admin123)")
            else:
                logging.info("管理员用户已存在")
        finally:
            db.close()
        
        return True
        
    except Exception as e:
        logging.error(f"❌ 数据库初始化失败: {e}")
        traceback.print_exc()
        return False

# ==================== 定时任务 ====================

def init_scheduler():
    """初始化定时任务调度器"""
    try:
        scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
        
        # 每6小时更新一次数据
        scheduler.add_job(
            func=fetch_feishu_data,
            trigger='interval',
            hours=6,
            id='update_feishu_data',
            name='定时更新飞书数据',
            replace_existing=True
        )
        
        scheduler.start()
        logging.info(f"✅ 定时任务已启动：每{CACHE_UPDATE_INTERVAL/3600}小时更新一次数据")
        return scheduler
        
    except Exception as e:
        logging.error(f"❌ 定时任务启动失败: {e}")
        return None

# ==================== 应用启动事件 ====================
# 注意：启动和关闭事件已通过 lifespan 上下文管理器处理（见文件顶部）

# ==================== 用户偏好设置 API ====================

class CustomFilterSettings(BaseModel):
    """自定义表单筛选条件"""
    industry: Optional[str] = ""
    nature: Optional[str] = ""
    position: Optional[str] = ""
    location: Optional[str] = ""
    object: Optional[str] = ""
    ddl: Optional[str] = ""

class CustomFilterSettingsWithUser(BaseModel):
    user_id: int
    industry: Optional[str] = ""
    nature: Optional[str] = ""
    position: Optional[str] = ""
    location: Optional[str] = ""
    object: Optional[str] = ""
    ddl: Optional[str] = ""

@app.post("/api/user/custom-filter")
async def save_custom_filter_settings(
    settings: CustomFilterSettingsWithUser,
    request: Request,
    db: Session = Depends(get_db)
):
    """保存用户的自定义表单筛选条件"""
    try:
        user_id = settings.user_id
        
        if not user_id:
            raise HTTPException(status_code=401, detail="未登录")
        
        # 验证用户是否存在
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="用户不存在")
        
        # 查找或创建用户偏好设置
        preference = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        
        if not preference:
            preference = UserPreference(user_id=user_id)
            db.add(preference)
        
        # 保存自定义筛选条件
        filter_settings = {
            "industry": settings.industry,
            "nature": settings.nature,
            "position": settings.position,
            "location": settings.location,
            "object": settings.object,
            "ddl": settings.ddl
        }
        preference.set_custom_filter_settings(filter_settings)
        db.commit()
        
        logging.info(f"✅ 用户 {user_id} ({user.username}) 保存了自定义表单设置: {filter_settings}")
        
        return {
            "success": True,
            "message": "自定义表单设置已保存",
            "settings": filter_settings
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logging.error(f"保存自定义表单设置失败: {e}")
        logging.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"保存失败: {str(e)}")

@app.get("/api/user/custom-filter")
async def get_custom_filter_settings(
    user_id: int = None,
    db: Session = Depends(get_db)
):
    """获取用户的自定义表单筛选条件"""
    try:
        if not user_id:
            raise HTTPException(status_code=401, detail="未登录")
        
        # 验证用户是否存在
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="用户不存在")
        
        # 查找用户偏好设置
        preference = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        
        if preference and preference.custom_filter_settings:
            settings = preference.get_custom_filter_settings()
            logging.info(f"✅ 用户 {user_id} ({user.username}) 获取自定义表单设置: {settings}")
            return {
                "success": True,
                "settings": settings
            }
        else:
            # 返回空设置
            logging.info(f"用户 {user_id} ({user.username}) 暂无自定义表单设置")
            return {
                "success": True,
                "settings": {
                    "industry": "",
                    "nature": "",
                    "position": "",
                    "location": "",
                    "object": "",
                    "ddl": ""
                }
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"获取自定义表单设置失败: {e}")
        logging.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")

# ==================== 根路由 ====================

@app.get("/")
async def root():
    """根路由"""
    return {
        "message": "JobSeek API (FastAPI Version)",
        "version": "2.0.0",
        "docs": "/docs",
        "status": "running"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5002, log_level="info")


"""
SQLAlchemy 模型定义 (适用于 FastAPI)
使用原生 SQLAlchemy 而非 Flask-SQLAlchemy
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from werkzeug.security import generate_password_hash, check_password_hash
import json

Base = declarative_base()

class User(Base):
    """用户模型"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    avatar_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    
    # 关联关系
    job_applications = relationship('JobApplication', back_populates='user', cascade='all, delete-orphan')
    saved_jobs = relationship('SavedJob', back_populates='user', cascade='all, delete-orphan')
    user_preferences = relationship('UserPreference', back_populates='user', uselist=False, cascade='all, delete-orphan')
    favorite_jobs = relationship('FavoriteJob', back_populates='user', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """设置密码"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """验证密码"""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'phone': self.phone,
            'avatar_url': self.avatar_url,
            'is_active': self.is_active,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }

class JobPosting(Base):
    """招聘信息模型（从飞书同步）"""
    __tablename__ = 'job_postings'
    
    id = Column(Integer, primary_key=True)
    feishu_record_id = Column(String(100), unique=True, nullable=False, index=True)
    
    # 基本信息
    title = Column(String(500), nullable=True)
    company = Column(String(200), nullable=True, index=True)
    position = Column(String(200), nullable=True, index=True)
    location = Column(String(200), nullable=True, index=True)
    industry = Column(String(100), nullable=True, index=True)
    nature = Column(String(100), nullable=True, index=True)
    object = Column(Text, nullable=True)
    ddl = Column(String(100), nullable=True)
    type = Column(String(100), nullable=True, index=True)  # 类型：暑期实习、秋招等
    
    # 链接
    link = Column(String(1000), nullable=True)
    toudi_link = Column(String(1000), nullable=True)
    
    # 日期
    pub_date = Column(String(50), nullable=True, index=True)
    
    # 状态
    is_active = Column(Boolean, default=True, index=True)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    applications = relationship('JobApplication', back_populates='job_posting', cascade='all, delete-orphan')
    saved_by_users = relationship('SavedJob', back_populates='job_posting', cascade='all, delete-orphan')
    
    def to_dict(self):
        """转换为字典（前端格式）"""
        return {
            'id': self.id,
            'feishu_record_id': self.feishu_record_id,
            'updateDate': self.pub_date,
            'company': self.company or '暂无',
            'position': self.position or '暂无',
            'location': self.location or '暂无',
            'industry': self.industry or '暂无',
            'nature': self.nature or '暂无',
            'object': self.object or '暂无',
            'ddl': self.ddl or '暂无',
            'type': self.type,  # 隐藏字段，用于筛选
            'announcementLink': '查看公告' if self.link else '暂无',
            'submitLink': '去投递' if self.toudi_link and self.toudi_link != '无' else (self.toudi_link if self.toudi_link == '无' else '暂无'),
            '_announcementUrl': self.link,
            '_submitUrl': self.toudi_link if self.toudi_link and self.toudi_link != '无' else None,
            '_title': self.title,
            '_ddl': self.ddl,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class JobApplication(Base):
    """求职申请模型"""
    __tablename__ = 'job_applications'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    job_posting_id = Column(Integer, ForeignKey('job_postings.id'), nullable=False, index=True)
    status = Column(String(20), default='applied', index=True)
    cover_letter = Column(Text, nullable=True)
    resume_url = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    applied_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (UniqueConstraint('user_id', 'job_posting_id', name='unique_user_job_application'),)
    
    # 关联关系
    user = relationship('User', back_populates='job_applications')
    job_posting = relationship('JobPosting', back_populates='applications')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'job_posting_id': self.job_posting_id,
            'status': self.status,
            'cover_letter': self.cover_letter,
            'resume_url': self.resume_url,
            'notes': self.notes,
            'applied_at': self.applied_at.isoformat() if self.applied_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'job_posting': self.job_posting.to_dict() if self.job_posting else None
        }

class SavedJob(Base):
    """收藏的职位模型"""
    __tablename__ = 'saved_jobs'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    job_posting_id = Column(Integer, ForeignKey('job_postings.id'), nullable=False, index=True)
    saved_at = Column(DateTime, default=datetime.utcnow, index=True)
    notes = Column(Text, nullable=True)
    
    __table_args__ = (UniqueConstraint('user_id', 'job_posting_id', name='unique_user_saved_job'),)
    
    # 关联关系
    user = relationship('User', back_populates='saved_jobs')
    job_posting = relationship('JobPosting', back_populates='saved_by_users')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'job_posting_id': self.job_posting_id,
            'saved_at': self.saved_at.isoformat() if self.saved_at else None,
            'notes': self.notes,
            'job_posting': self.job_posting.to_dict() if self.job_posting else None
        }

class UserPreference(Base):
    """用户偏好设置模型"""
    __tablename__ = 'user_preferences'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, unique=True, index=True)
    preferred_positions = Column(Text, nullable=True)
    preferred_locations = Column(Text, nullable=True)
    preferred_industries = Column(Text, nullable=True)
    preferred_company_nature = Column(Text, nullable=True)
    salary_expectation = Column(String(100), nullable=True)
    experience_level = Column(String(50), nullable=True)
    education_level = Column(String(50), nullable=True)
    job_type = Column(String(50), nullable=True)
    remote_work = Column(Boolean, default=False)
    email_notifications = Column(Boolean, default=True)
    sms_notifications = Column(Boolean, default=False)
    custom_filter_settings = Column(Text, nullable=True)  # 自定义表单筛选条件（JSON格式）
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    user = relationship('User', back_populates='user_preferences')
    
    def set_preferred_positions(self, positions):
        """设置偏好职位"""
        self.preferred_positions = json.dumps(positions, ensure_ascii=False)
    
    def get_preferred_positions(self):
        """获取偏好职位"""
        if self.preferred_positions:
            return json.loads(self.preferred_positions)
        return []
    
    def set_custom_filter_settings(self, settings):
        """设置自定义筛选条件"""
        self.custom_filter_settings = json.dumps(settings, ensure_ascii=False)
    
    def get_custom_filter_settings(self):
        """获取自定义筛选条件"""
        if self.custom_filter_settings:
            try:
                return json.loads(self.custom_filter_settings)
            except:
                return {}
        return {}
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'preferred_positions': self.get_preferred_positions(),
            'custom_filter_settings': self.get_custom_filter_settings(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class FavoriteJob(Base):
    """用户收藏的职位模型（支持自定义添加）"""
    __tablename__ = 'favorite_jobs'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    feishu_record_id = Column(String(100), nullable=True, index=True)
    
    # 基本信息
    update_date = Column(String(50), nullable=True)
    company = Column(String(200), nullable=True, index=True)
    position = Column(String(200), nullable=True)
    location = Column(String(200), nullable=True)
    industry = Column(String(100), nullable=True)
    nature = Column(String(100), nullable=True)
    object = Column(Text, nullable=True)
    ddl = Column(String(50), nullable=True)
    
    # 链接信息
    announcement_url = Column(String(500), nullable=True)
    submit_url = Column(String(500), nullable=True)
    interview_link = Column(String(500), nullable=True)
    
    # 投递进度信息
    submit_date = Column(String(50), nullable=True)
    progress = Column(String(50), nullable=True, index=True)
    reminder = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    user = relationship('User', back_populates='favorite_jobs')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'feishu_record_id': self.feishu_record_id,
            'updateDate': self.update_date,
            'company': self.company,
            'position': self.position,
            'location': self.location,
            'industry': self.industry,
            'nature': self.nature,
            'object': self.object,
            'ddl': self.ddl,
            'announcementUrl': self.announcement_url,
            'submitUrl': self.submit_url,
            'interviewLink': self.interview_link,
            'submitDate': self.submit_date,
            'progress': self.progress,
            'reminder': self.reminder,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class SystemLog(Base):
    """系统日志模型"""
    __tablename__ = 'system_logs'
    
    id = Column(Integer, primary_key=True)
    level = Column(String(20), nullable=False, index=True)
    message = Column(Text, nullable=False)
    module = Column(String(100), nullable=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=True, index=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'level': self.level,
            'message': self.message,
            'module': self.module,
            'user_id': self.user_id,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


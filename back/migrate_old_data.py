#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据迁移脚本 - 从旧版本 CSV 导入到新版本数据库
用途：将旧数据迁移到包含 type 字段的新数据库
运行方式：python3 migrate_old_data.py
"""

import csv
import sqlite3
import os
from datetime import datetime

# 数据库路径
DB_PATH = 'instance/jobseek.db'
CSV_DIR = '../data'  # 旧数据目录

def connect_db():
    """连接数据库"""
    return sqlite3.connect(DB_PATH)

def ensure_type_column():
    """确保 job_postings 表有 type 列"""
    conn = connect_db()
    cursor = conn.cursor()
    
    try:
        # 检查 type 列是否存在
        cursor.execute("PRAGMA table_info(job_postings)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if 'type' not in columns:
            print("🔄 添加 type 列到 job_postings 表...")
            cursor.execute("ALTER TABLE job_postings ADD COLUMN type VARCHAR(100)")
            conn.commit()
            print("✅ type 列添加成功")
        else:
            print("✅ 数据库结构已是最新版本")
    except Exception as e:
        print(f"❌ 检查数据库结构失败: {e}")
    finally:
        conn.close()

def infer_job_type(title, company, position, obj):
    """根据现有字段推断 type 类型"""
    # 转小写用于匹配
    text = f"{title or ''} {company or ''} {position or ''} {obj or ''}".lower()
    
    # 判断是否为暑期实习
    if any(keyword in text for keyword in ['暑期实习', '暑假实习', '夏季实习', 'summer intern', '暑期']):
        return '暑期实习'
    
    # 默认为校园招聘
    return '校园招聘'

def import_users():
    """导入用户数据"""
    csv_file = os.path.join(CSV_DIR, 'users.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    count = 0
    skip_count = 0
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # 跳过 admin 用户（ID=1），避免覆盖
            if row.get('id') == '1' or row.get('username') == 'admin':
                skip_count += 1
                continue
            
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO users 
                    (id, username, email, password_hash, full_name, phone, avatar_url, 
                     is_active, is_admin, created_at, updated_at, last_login)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['username'],
                    row['email'],
                    row['password_hash'],
                    row['full_name'] or None,
                    row['phone'] or None,
                    row['avatar_url'] or None,
                    int(row['is_active']) if row.get('is_active') else 1,
                    int(row['is_admin']) if row.get('is_admin') else 0,
                    row['created_at'],
                    row['updated_at'],
                    row['last_login'] or None
                ))
                count += 1
            except Exception as e:
                print(f"❌ 导入用户失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    print(f"✅ 导入用户: {count} 条 (跳过 {skip_count} 条)")
    return count

def import_job_postings():
    """导入职位数据（包含智能推断 type 字段）"""
    csv_file = os.path.join(CSV_DIR, 'job_postings.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # 清空表
    cursor.execute("DELETE FROM job_postings")
    conn.commit()
    
    count = 0
    type_stats = {}
    
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                # 智能推断 type 字段
                job_type = infer_job_type(
                    row.get('title'),
                    row.get('company'),
                    row.get('position'),
                    row.get('object')
                )
                
                # 统计 type 分布
                type_stats[job_type] = type_stats.get(job_type, 0) + 1
                
                # 显示前5条有特殊type的记录
                if job_type == '暑期实习' and type_stats[job_type] <= 5:
                    print(f"  📝 发现暑期实习 - 公司: {row.get('company')}")
                
                cursor.execute('''
                    INSERT INTO job_postings 
                    (id, feishu_record_id, title, company, position, location, industry, 
                     nature, object, ddl, type, link, toudi_link, pub_date, is_active, 
                     created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['feishu_record_id'],
                    row['title'] or None,
                    row['company'] or None,
                    row['position'] or None,
                    row['location'] or None,
                    row['industry'] or None,
                    row['nature'] or None,
                    row['object'] or None,
                    row['ddl'] or None,
                    job_type,  # 添加智能推断的 type 字段
                    row['link'] or None,
                    row['toudi_link'] or None,
                    row['pub_date'] or None,
                    int(row['is_active']) if row.get('is_active') else 1,
                    row['created_at'],
                    row['updated_at']
                ))
                count += 1
                
                # 每200条提交一次
                if count % 200 == 0:
                    conn.commit()
                    print(f"  💾 已导入 {count} 条职位...")
                    
            except Exception as e:
                print(f"❌ 导入职位失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    
    print(f"✅ 导入职位: {count} 条")
    print(f"\n📊 Type字段分布:")
    for type_name, type_count in sorted(type_stats.items(), key=lambda x: x[1], reverse=True):
        print(f"  - {type_name}: {type_count} 条")
    
    return count

def import_favorite_jobs():
    """导入收藏数据"""
    csv_file = os.path.join(CSV_DIR, 'favorite_jobs.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # 清空表
    cursor.execute("DELETE FROM favorite_jobs")
    
    count = 0
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cursor.execute('''
                    INSERT INTO favorite_jobs 
                    (id, user_id, feishu_record_id, update_date, company, position, 
                     location, industry, nature, object, ddl, announcement_url, 
                     submit_url, interview_link, submit_date, progress, reminder, 
                     notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['user_id'],
                    row['feishu_record_id'] or None,
                    row['update_date'] or None,
                    row['company'] or None,
                    row['position'] or None,
                    row['location'] or None,
                    row['industry'] or None,
                    row['nature'] or None,
                    row['object'] or None,
                    row['ddl'] or None,
                    row['announcement_url'] or None,
                    row['submit_url'] or None,
                    row['interview_link'] or None,
                    row['submit_date'] or None,
                    row['progress'] or None,
                    row['reminder'] or None,
                    row['notes'] or None,
                    row['created_at'],
                    row['updated_at']
                ))
                count += 1
            except Exception as e:
                print(f"❌ 导入收藏失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    print(f"✅ 导入收藏: {count} 条")
    return count

def import_job_applications():
    """导入求职申请数据"""
    csv_file = os.path.join(CSV_DIR, 'job_applications.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # 清空表
    cursor.execute("DELETE FROM job_applications")
    
    count = 0
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cursor.execute('''
                    INSERT INTO job_applications 
                    (id, user_id, job_posting_id, status, cover_letter, resume_url, 
                     notes, applied_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['user_id'],
                    row['job_posting_id'],
                    row['status'] or 'applied',
                    row['cover_letter'] or None,
                    row['resume_url'] or None,
                    row['notes'] or None,
                    row['applied_at'],
                    row['updated_at']
                ))
                count += 1
            except Exception as e:
                print(f"❌ 导入申请失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    print(f"✅ 导入申请: {count} 条")
    return count

def import_saved_jobs():
    """导入保存的职位数据"""
    csv_file = os.path.join(CSV_DIR, 'saved_jobs.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # 清空表
    cursor.execute("DELETE FROM saved_jobs")
    
    count = 0
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cursor.execute('''
                    INSERT INTO saved_jobs 
                    (id, user_id, job_posting_id, saved_at, notes)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['user_id'],
                    row['job_posting_id'],
                    row['saved_at'],
                    row['notes'] or None
                ))
                count += 1
            except Exception as e:
                print(f"❌ 导入保存职位失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    print(f"✅ 导入保存职位: {count} 条")
    return count

def import_user_preferences():
    """导入用户偏好数据"""
    csv_file = os.path.join(CSV_DIR, 'user_preferences.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # 清空表
    cursor.execute("DELETE FROM user_preferences")
    
    count = 0
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cursor.execute('''
                    INSERT INTO user_preferences 
                    (id, user_id, preferred_positions, preferred_locations, 
                     preferred_industries, preferred_company_nature, salary_expectation, 
                     experience_level, education_level, job_type, remote_work, 
                     email_notifications, sms_notifications, custom_filter_settings,
                     created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['user_id'],
                    row['preferred_positions'] or None,
                    row['preferred_locations'] or None,
                    row['preferred_industries'] or None,
                    row['preferred_company_nature'] or None,
                    row['salary_expectation'] or None,
                    row['experience_level'] or None,
                    row['education_level'] or None,
                    row['job_type'] or None,
                    int(row['remote_work']) if row.get('remote_work') else 0,
                    int(row['email_notifications']) if row.get('email_notifications') else 1,
                    int(row['sms_notifications']) if row.get('sms_notifications') else 0,
                    row.get('custom_filter_settings') or None,
                    row['created_at'],
                    row['updated_at']
                ))
                count += 1
            except Exception as e:
                print(f"❌ 导入用户偏好失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    print(f"✅ 导入用户偏好: {count} 条")
    return count

def import_system_logs():
    """导入系统日志数据"""
    csv_file = os.path.join(CSV_DIR, 'system_logs.csv')
    if not os.path.exists(csv_file):
        print(f"⚠️  文件不存在: {csv_file}")
        return 0
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # 清空表
    cursor.execute("DELETE FROM system_logs")
    
    count = 0
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                cursor.execute('''
                    INSERT INTO system_logs 
                    (id, level, message, module, user_id, ip_address, user_agent, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row['id'],
                    row['level'],
                    row['message'],
                    row['module'] or None,
                    row['user_id'] or None,
                    row['ip_address'] or None,
                    row['user_agent'] or None,
                    row['created_at']
                ))
                count += 1
            except Exception as e:
                print(f"❌ 导入日志失败 (ID: {row.get('id')}): {e}")
    
    conn.commit()
    conn.close()
    print(f"✅ 导入日志: {count} 条")
    return count

def verify_data():
    """验证导入的数据"""
    conn = connect_db()
    cursor = conn.cursor()
    
    print("\n" + "=" * 70)
    print("数据验证")
    print("=" * 70)
    
    tables = [
        'users',
        'job_postings',
        'favorite_jobs',
        'job_applications',
        'saved_jobs',
        'user_preferences',
        'system_logs'
    ]
    
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"  {table:20s}: {count:5d} 条记录")
    
    # 显示 type 字段统计
    print("\n📊 Type字段最终分布:")
    cursor.execute("""
        SELECT type, COUNT(*) as count 
        FROM job_postings 
        WHERE is_active = 1 
        GROUP BY type 
        ORDER BY count DESC
    """)
    for row in cursor.fetchall():
        type_name = row[0] or '空值'
        print(f"  - {type_name}: {row[1]} 条")
    
    conn.close()

def main():
    print("=" * 70)
    print("JobSeek 数据迁移工具")
    print("从旧版本 CSV 迁移到新版本数据库（包含 type 字段）")
    print("=" * 70)
    print()
    
    # 检查目录
    if not os.path.exists(CSV_DIR):
        print(f"❌ CSV 目录不存在: {CSV_DIR}")
        print("💡 请确保 data 目录存在于 back 目录的上一级")
        return
    
    if not os.path.exists(DB_PATH):
        print(f"❌ 数据库文件不存在: {DB_PATH}")
        print("💡 请先运行 FastAPI 应用以创建数据库")
        return
    
    print(f"📂 CSV 目录: {os.path.abspath(CSV_DIR)}")
    print(f"🗄️  数据库: {os.path.abspath(DB_PATH)}")
    print()
    
    # 确保数据库结构正确
    ensure_type_column()
    print()
    
    # 确认操作
    print("⚠️  警告: 此操作将覆盖数据库中的现有数据（admin 用户除外）")
    confirm = input("是否继续? (yes/no): ")
    if confirm.lower() not in ['yes', 'y']:
        print("已取消操作")
        return
    
    print("\n开始导入数据...")
    print("-" * 70)
    
    # 导入各个表
    total = 0
    total += import_users()
    total += import_job_postings()
    total += import_favorite_jobs()
    total += import_job_applications()
    total += import_saved_jobs()
    total += import_user_preferences()
    total += import_system_logs()
    
    print("-" * 70)
    print(f"✅ 总计导入: {total} 条记录")
    
    # 验证数据
    verify_data()
    
    print("\n" + "=" * 70)
    print("✅ 数据迁移完成！")
    print("=" * 70)
    print("\n💡 下一步:")
    print("  1. 重启 FastAPI 应用")
    print("  2. 刷新前端页面")
    print("  3. 点击'暑期实习'表单测试筛选功能")
    print()

if __name__ == '__main__':
    main()

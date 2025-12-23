#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库检查工具
用途：快速查看数据库状态和统计信息
运行方式：python3 check_database.py
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = 'instance/jobseek.db'

def format_file_time(filepath):
    """格式化文件修改时间"""
    if os.path.exists(filepath):
        mtime = os.path.getmtime(filepath)
        return datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
    return "文件不存在"

def check_database():
    """检查数据库状态"""
    
    print("=" * 70)
    print("📊 数据库检查工具")
    print("=" * 70)
    
    # 1. 检查文件状态
    print("\n📁 文件状态:")
    db_file = DB_PATH
    wal_file = f"{DB_PATH}-wal"
    shm_file = f"{DB_PATH}-shm"
    
    print(f"  主数据库:  {db_file}")
    print(f"    修改时间: {format_file_time(db_file)}")
    if os.path.exists(db_file):
        size_mb = os.path.getsize(db_file) / 1024 / 1024
        print(f"    文件大小: {size_mb:.2f} MB")
    
    print(f"\n  WAL 日志:  {wal_file}")
    print(f"    修改时间: {format_file_time(wal_file)}")
    if os.path.exists(wal_file):
        size_kb = os.path.getsize(wal_file) / 1024
        print(f"    文件大小: {size_kb:.2f} KB")
    
    print(f"\n  共享内存:  {shm_file}")
    print(f"    修改时间: {format_file_time(shm_file)}")
    
    # 2. 连接数据库并查询统计信息
    if not os.path.exists(db_file):
        print(f"\n❌ 数据库文件不存在: {db_file}")
        return
    
    try:
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        # 数据表统计
        print("\n" + "=" * 70)
        print("📊 数据表统计:")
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
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                print(f"  {table:20s}: {count:5d} 条记录")
            except sqlite3.OperationalError:
                print(f"  {table:20s}: 表不存在")
        
        # Type 字段分布
        print("\n" + "=" * 70)
        print("📊 职位类型分布 (Type):")
        print("=" * 70)
        
        cursor.execute("""
            SELECT type, COUNT(*) as count 
            FROM job_postings 
            WHERE is_active = 1 
            GROUP BY type 
            ORDER BY count DESC
        """)
        
        total_active = 0
        for row in cursor.fetchall():
            type_name = row[0] if row[0] else '空值'
            count = row[1]
            total_active += count
            percentage = (count / total_active * 100) if total_active > 0 else 0
            print(f"  {type_name:15s}: {count:4d} 条 ({percentage:.1f}%)")
        
        print(f"\n  {'总计':15s}: {total_active:4d} 条活跃职位")
        
        # 最近更新的职位
        print("\n" + "=" * 70)
        print("📋 最近更新的 5 条职位:")
        print("=" * 70)
        
        cursor.execute("""
            SELECT company, position, type, pub_date, updated_at 
            FROM job_postings 
            WHERE is_active = 1 
            ORDER BY updated_at DESC 
            LIMIT 5
        """)
        
        for idx, row in enumerate(cursor.fetchall(), 1):
            company = row[0] or '暂无'
            position = row[1] or '暂无'
            job_type = row[2] or '暂无'
            pub_date = row[3] or '暂无'
            updated_at = row[4][:19] if row[4] else '暂无'
            print(f"  {idx}. {company[:20]:20s} | {position[:15]:15s} | {job_type:10s}")
            print(f"     发布: {pub_date:12s} | 更新: {updated_at}")
        
        # WAL 信息
        print("\n" + "=" * 70)
        print("🔧 WAL 模式信息:")
        print("=" * 70)
        
        cursor.execute("PRAGMA journal_mode")
        mode = cursor.fetchone()[0]
        print(f"  日志模式: {mode}")
        
        if mode.upper() == 'WAL':
            cursor.execute("PRAGMA wal_checkpoint")
            result = cursor.fetchone()
            print(f"  WAL 状态: Busy={result[0]}, Log={result[1]}, Checkpointed={result[2]}")
        
        conn.close()
        
        print("\n" + "=" * 70)
        print("✅ 检查完成")
        print("=" * 70)
        
    except Exception as e:
        print(f"\n❌ 检查失败: {e}")
        import traceback
        traceback.print_exc()

def checkpoint_database():
    """执行数据库 checkpoint"""
    print("\n" + "=" * 70)
    print("🔄 执行 WAL Checkpoint")
    print("=" * 70)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print("正在执行 checkpoint...")
        cursor.execute("PRAGMA wal_checkpoint(FULL)")
        result = cursor.fetchone()
        
        conn.close()
        
        print(f"✅ Checkpoint 完成")
        print(f"   Busy: {result[0]}, Log: {result[1]}, Checkpointed: {result[2]}")
        print(f"   主数据库文件已更新: {format_file_time(DB_PATH)}")
        
    except Exception as e:
        print(f"❌ Checkpoint 失败: {e}")

def main():
    """主函数"""
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'checkpoint':
        # 只执行 checkpoint
        checkpoint_database()
    else:
        # 完整检查
        check_database()
        
        # 询问是否执行 checkpoint
        print("\n💡 提示: 如果主数据库文件修改时间较旧，可以执行 checkpoint 更新")
        response = input("是否执行 checkpoint? (y/N): ")
        if response.lower() == 'y':
            checkpoint_database()

if __name__ == '__main__':
    main()


"""
MongoDB 数据库连接模块
"""
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from config import get_settings

settings = get_settings()


class Database:
    """MongoDB 数据库连接管理"""
    
    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None
    
    @classmethod
    async def connect(cls):
        """建立数据库连接"""
        cls.client = AsyncIOMotorClient(settings.mongodb_url)
        cls.db = cls.client[settings.mongodb_db_name]
        
        # 创建索引以优化查询性能
        await cls._create_indexes()
        
        print(f"✅ 已连接到 MongoDB: {settings.mongodb_url}")
        print(f"📁 数据库: {settings.mongodb_db_name}")
    
    @classmethod
    async def disconnect(cls):
        """关闭数据库连接"""
        if cls.client:
            cls.client.close()
            print("🔌 已断开 MongoDB 连接")
    
    @classmethod
    async def _create_indexes(cls):
        """创建数据库索引"""
        memories = cls.db.memories
        
        # 用户ID索引
        await memories.create_index("user_id")
        
        # 标签索引
        await memories.create_index("tags")
        
        # 记忆类型索引
        await memories.create_index("memory_type")
        
        # 重要程度索引
        await memories.create_index("importance")
        
        # 创建时间索引
        await memories.create_index("created_at")
        
        # 最后访问时间索引
        await memories.create_index("last_accessed")
        
        # 全文搜索索引
        await memories.create_index([("content", "text")])
        
        print("📊 数据库索引已创建")


def get_database() -> AsyncIOMotorDatabase:
    """获取数据库实例"""
    return Database.db


def get_memories_collection():
    """获取记忆集合"""
    return Database.db.memories

"""
MCP 服务器模块
为 Dify 提供 MCP (Model Context Protocol) 支持
通过 HTTP/SSE 传输让 LLM 能够直接操作记忆系统
"""
from datetime import datetime, timedelta
from typing import Optional
from bson import ObjectId
from bson.errors import InvalidId

from mcp.server.fastmcp import FastMCP

from config import get_settings
from database import get_memories_collection

settings = get_settings()

# 创建 MCP 服务器实例
mcp_server = FastMCP(
    name=settings.mcp_server_name if hasattr(settings, 'mcp_server_name') else "Dify Memory Server",
    stateless_http=True,
    json_response=True,
    host="0.0.0.0"
)
# 配置挂载路径为根，因为我们在 main.py 中已经将其挂载到了 /mcp
mcp_server.settings.streamable_http_path = "/"


def serialize_memory(doc: dict) -> dict:
    """序列化记忆文档"""
    if doc and "_id" in doc:
        doc["_id"] = str(doc["_id"])
    # 转换 datetime 为字符串
    for key in ["created_at", "updated_at", "last_accessed"]:
        if key in doc and isinstance(doc[key], datetime):
            doc[key] = doc[key].isoformat()
    return doc


# ==================== MCP 工具定义 ====================

@mcp_server.tool()
async def create_memory(
    content: str,
    user_id: str = "default",
    memory_type: str = "other",
    tags: list[str] = None,
    importance: int = 5
) -> dict:
    """
    创建新记忆。LLM 可以使用此工具存储任何想要记住的信息。
    
    参数:
    - content: 记忆内容（必填）
    - user_id: 用户/会话ID，默认为 "default"
    - memory_type: 记忆类型，可选值：fact, preference, experience, knowledge, context, emotion, goal, task, conversation, other
    - tags: 标签列表，用于分类和搜索
    - importance: 重要程度 1-10，默认为 5
    
    返回: 创建的记忆对象，包含 _id
    """
    collection = get_memories_collection()
    
    if tags is None:
        tags = []
    
    # 验证 importance 范围
    importance = max(1, min(10, importance))
    
    doc = {
        "user_id": user_id,
        "content": content,
        "memory_type": memory_type,
        "tags": tags,
        "metadata": {},
        "importance": importance,
        "related_memories": [],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "last_accessed": datetime.utcnow(),
        "access_count": 0
    }
    
    result = await collection.insert_one(doc)
    doc["_id"] = str(result.inserted_id)
    
    return {
        "success": True,
        "message": "记忆创建成功",
        "memory": serialize_memory(doc)
    }


@mcp_server.tool()
async def search_memories(
    user_id: str = "default",
    keyword: str = None,
    memory_type: str = None,
    tags: list[str] = None,
    min_importance: int = None,
    limit: int = 20
) -> dict:
    """
    搜索记忆。在回答问题或执行任务前，先搜索相关记忆。
    
    参数:
    - user_id: 用户/会话ID
    - keyword: 搜索关键词
    - memory_type: 按记忆类型过滤
    - tags: 按标签过滤
    - min_importance: 最低重要程度过滤
    - limit: 返回结果数量限制，默认 20
    
    返回: 匹配的记忆列表
    """
    collection = get_memories_collection()
    
    query = {"user_id": user_id}
    
    if keyword:
        query["$text"] = {"$search": keyword}
    
    if memory_type:
        query["memory_type"] = memory_type
    
    if tags:
        query["tags"] = {"$all": tags}
    
    if min_importance is not None:
        query["importance"] = {"$gte": min_importance}
    
    cursor = collection.find(query)
    cursor = cursor.sort("created_at", -1).limit(limit)
    
    memories = []
    async for doc in cursor:
        memories.append(serialize_memory(doc))
    
    return {
        "success": True,
        "count": len(memories),
        "memories": memories
    }


@mcp_server.tool()
async def get_memory(memory_id: str) -> dict:
    """
    获取单条记忆的详细信息。
    
    参数:
    - memory_id: 记忆ID（必填）
    
    返回: 记忆对象
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        return {"success": False, "error": "无效的记忆ID"}
    
    # 更新访问信息并获取记忆
    doc = await collection.find_one_and_update(
        {"_id": oid},
        {
            "$set": {"last_accessed": datetime.utcnow()},
            "$inc": {"access_count": 1}
        },
        return_document=True
    )
    
    if not doc:
        return {"success": False, "error": "记忆不存在"}
    
    return {
        "success": True,
        "memory": serialize_memory(doc)
    }


@mcp_server.tool()
async def update_memory(
    memory_id: str,
    content: str = None,
    memory_type: str = None,
    tags: list[str] = None,
    importance: int = None
) -> dict:
    """
    更新记忆内容。当信息发生变化时使用此工具。
    
    参数:
    - memory_id: 要更新的记忆ID（必填）
    - content: 新的记忆内容
    - memory_type: 新的记忆类型
    - tags: 新的标签列表
    - importance: 新的重要程度 1-10
    
    返回: 更新后的记忆对象
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        return {"success": False, "error": "无效的记忆ID"}
    
    update_data = {"updated_at": datetime.utcnow()}
    
    if content is not None:
        update_data["content"] = content
    if memory_type is not None:
        update_data["memory_type"] = memory_type
    if tags is not None:
        update_data["tags"] = tags
    if importance is not None:
        update_data["importance"] = max(1, min(10, importance))
    
    result = await collection.find_one_and_update(
        {"_id": oid},
        {"$set": update_data},
        return_document=True
    )
    
    if not result:
        return {"success": False, "error": "记忆不存在"}
    
    return {
        "success": True,
        "message": "记忆更新成功",
        "memory": serialize_memory(result)
    }


@mcp_server.tool()
async def delete_memory(memory_id: str) -> dict:
    """
    删除记忆。当信息不再需要或用户要求遗忘时使用。
    
    参数:
    - memory_id: 要删除的记忆ID（必填）
    
    返回: 删除结果
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        return {"success": False, "error": "无效的记忆ID"}
    
    result = await collection.delete_one({"_id": oid})
    
    if result.deleted_count == 0:
        return {"success": False, "error": "记忆不存在"}
    
    return {
        "success": True,
        "message": "记忆已删除"
    }


@mcp_server.tool()
async def get_recent_memories(
    user_id: str = "default",
    limit: int = 10
) -> dict:
    """
    获取用户最近的记忆。用于了解用户近期的对话和信息。
    
    参数:
    - user_id: 用户/会话ID
    - limit: 返回数量，默认 10
    
    返回: 最近的记忆列表
    """
    collection = get_memories_collection()
    
    cursor = collection.find({"user_id": user_id})
    cursor = cursor.sort("created_at", -1).limit(limit)
    
    memories = []
    async for doc in cursor:
        memories.append(serialize_memory(doc))
    
    return {
        "success": True,
        "count": len(memories),
        "memories": memories
    }


@mcp_server.tool()
async def get_important_memories(
    user_id: str = "default",
    min_importance: int = 7,
    limit: int = 20
) -> dict:
    """
    获取用户重要的记忆。用于回顾关键信息。
    
    参数:
    - user_id: 用户/会话ID
    - min_importance: 最低重要程度，默认 7
    - limit: 返回数量，默认 20
    
    返回: 重要记忆列表
    """
    collection = get_memories_collection()
    
    cursor = collection.find({
        "user_id": user_id,
        "importance": {"$gte": min_importance}
    })
    cursor = cursor.sort("importance", -1).limit(limit)
    
    memories = []
    async for doc in cursor:
        memories.append(serialize_memory(doc))
    
    return {
        "success": True,
        "count": len(memories),
        "memories": memories
    }


@mcp_server.tool()
async def get_memory_stats(user_id: str = None) -> dict:
    """
    获取记忆统计信息。了解记忆库的整体情况。
    
    参数:
    - user_id: 用户ID（可选，不填则统计全部）
    
    返回: 统计信息，包括总数、类型分布、标签分布等
    """
    collection = get_memories_collection()
    
    match_stage = {}
    if user_id:
        match_stage = {"user_id": user_id}
    
    # 总数
    total_count = await collection.count_documents(match_stage)
    
    # 类型分布
    type_pipeline = []
    if match_stage:
        type_pipeline.append({"$match": match_stage})
    type_pipeline.extend([
        {"$group": {"_id": "$memory_type", "count": {"$sum": 1}}}
    ])
    type_dist = {}
    async for doc in collection.aggregate(type_pipeline):
        type_dist[doc["_id"]] = doc["count"]
    
    # 标签分布
    tag_pipeline = []
    if match_stage:
        tag_pipeline.append({"$match": match_stage})
    tag_pipeline.extend([
        {"$unwind": "$tags"},
        {"$group": {"_id": "$tags", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 10}
    ])
    tag_dist = {}
    async for doc in collection.aggregate(tag_pipeline):
        tag_dist[doc["_id"]] = doc["count"]
    
    return {
        "success": True,
        "stats": {
            "total_count": total_count,
            "type_distribution": type_dist,
            "top_tags": tag_dist
        }
    }


@mcp_server.tool()
async def cleanup_memories(
    user_id: str = None,
    max_importance: int = 3,
    inactive_days: int = 30
) -> dict:
    """
    清理旧的或不重要的记忆。定期维护记忆库。
    
    参数:
    - user_id: 用户ID（可选，不填则清理全部用户）
    - max_importance: 清理重要程度低于等于此值的记忆，默认 3
    - inactive_days: 清理超过此天数未访问的记忆，默认 30
    
    返回: 清理结果，包括删除的记忆数量
    """
    collection = get_memories_collection()
    
    query = {
        "importance": {"$lte": max_importance},
        "last_accessed": {"$lt": datetime.utcnow() - timedelta(days=inactive_days)}
    }
    
    if user_id:
        query["user_id"] = user_id
    
    # 先统计
    count = await collection.count_documents(query)
    
    if count > 0:
        result = await collection.delete_many(query)
        return {
            "success": True,
            "message": f"清理完成，已删除 {result.deleted_count} 条记忆",
            "deleted_count": result.deleted_count
        }
    
    return {
        "success": True,
        "message": "没有符合条件的记忆需要清理",
        "deleted_count": 0
    }


@mcp_server.tool()
async def relate_memories(
    memory_id: str,
    related_ids: list[str]
) -> dict:
    """
    关联记忆。建立记忆之间的关联关系，便于后续检索。
    
    参数:
    - memory_id: 主记忆ID（必填）
    - related_ids: 要关联的记忆ID列表（必填）
    
    返回: 关联结果
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
        related_oids = [ObjectId(id) for id in related_ids]
    except InvalidId:
        return {"success": False, "error": "包含无效的记忆ID"}
    
    # 检查主记忆是否存在
    main_memory = await collection.find_one({"_id": oid})
    if not main_memory:
        return {"success": False, "error": "主记忆不存在"}
    
    # 添加双向关联
    await collection.update_one(
        {"_id": oid},
        {
            "$addToSet": {"related_memories": {"$each": related_ids}},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    await collection.update_many(
        {"_id": {"$in": related_oids}},
        {
            "$addToSet": {"related_memories": memory_id},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    return {
        "success": True,
        "message": f"成功关联 {len(related_ids)} 条记忆"
    }

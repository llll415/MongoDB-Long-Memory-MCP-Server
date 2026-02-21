"""
Dify 长期记忆 API
为 LLM 提供完整的记忆控制能力
"""
from datetime import datetime, timedelta
from typing import List, Optional
from contextlib import asynccontextmanager
import json

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from bson import ObjectId
from bson.errors import InvalidId

from starlette.routing import Mount
from config import get_settings
from database import Database, get_memories_collection
from mcp_server import mcp_server
from models import (
    Memory, MemoryCreate, MemoryUpdate, MemorySearchParams,
    BatchMemoryCreate, BatchMemoryDelete, BatchMemoryUpdate,
    RelateMemoriesRequest, BrainCleanupRequest, BrainResetRequest,
    MemoryStats, APIResponse, MemoryType, ImportData
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    await Database.connect()
    # 启动 MCP session manager
    if settings.mcp_enabled:
        async with mcp_server.session_manager.run():
            yield
    else:
        yield
    await Database.disconnect()


app = FastAPI(
    title="Dify 长期记忆 API",
    description="为 Dify 提供永久性长期记忆存储，让 LLM 拥有对其大脑的绝对控制能力",
    version="1.0.0",
    lifespan=lifespan
)

# 挂载 MCP 服务器
if settings.mcp_enabled:
    app.mount("/mcp", mcp_server.streamable_http_app())

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def serialize_memory(doc: dict) -> dict:
    """序列化记忆文档"""
    if doc and "_id" in doc:
        doc["_id"] = str(doc["_id"])
    return doc


# ==================== 基础 CRUD 操作 ====================

@app.post("/memories", response_model=APIResponse, tags=["记忆管理"])
async def create_memory(memory: MemoryCreate):
    """
    创建新记忆
    
    LLM 可以使用此接口存储任何想要记住的信息。
    """
    collection = get_memories_collection()
    
    doc = memory.model_dump()
    doc["created_at"] = datetime.utcnow()
    doc["updated_at"] = datetime.utcnow()
    doc["last_accessed"] = datetime.utcnow()
    doc["access_count"] = 0
    
    result = await collection.insert_one(doc)
    doc["_id"] = str(result.inserted_id)
    
    return APIResponse(
        message="记忆创建成功",
        data=doc
    )


# ==================== 静态路径必须放在动态路径之前 ====================

@app.get("/memories/stats", response_model=APIResponse, tags=["统计分析"])
async def get_memory_stats(user_id: Optional[str] = None):
    """
    获取记忆统计信息
    """
    collection = get_memories_collection()
    
    match_stage = {}
    if user_id:
        match_stage = {"user_id": user_id}
    
    # 总数
    total_count = await collection.count_documents(match_stage)
    
    # 用户数
    user_count = len(await collection.distinct("user_id", match_stage))
    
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
        {"$limit": 20}
    ])
    tag_dist = {}
    async for doc in collection.aggregate(tag_pipeline):
        tag_dist[doc["_id"]] = doc["count"]
    
    # 重要程度分布
    importance_pipeline = []
    if match_stage:
        importance_pipeline.append({"$match": match_stage})
    importance_pipeline.extend([
        {"$group": {"_id": "$importance", "count": {"$sum": 1}}}
    ])
    importance_dist = {}
    async for doc in collection.aggregate(importance_pipeline):
        importance_dist[str(doc["_id"])] = doc["count"]
    
    # 平均重要程度
    avg_pipeline = []
    if match_stage:
        avg_pipeline.append({"$match": match_stage})
    avg_pipeline.append({"$group": {"_id": None, "avg": {"$avg": "$importance"}}})
    avg_result = await collection.aggregate(avg_pipeline).to_list(1)
    avg_importance = avg_result[0]["avg"] if avg_result else 0
    
    # 最早和最新记忆
    oldest = await collection.find_one(match_stage, sort=[("created_at", 1)])
    newest = await collection.find_one(match_stage, sort=[("created_at", -1)])
    
    stats = {
        "total_count": total_count,
        "user_count": user_count,
        "type_distribution": type_dist,
        "tag_distribution": tag_dist,
        "importance_distribution": importance_dist,
        "avg_importance": round(avg_importance, 2) if avg_importance else 0,
        "oldest_memory": oldest["created_at"].isoformat() if oldest and "created_at" in oldest else None,
        "newest_memory": newest["created_at"].isoformat() if newest and "created_at" in newest else None
    }
    
    return APIResponse(data=stats)


@app.get("/memories/tags", response_model=APIResponse, tags=["标签管理"])
async def get_all_tags(user_id: Optional[str] = None):
    """
    获取所有标签
    
    返回所有使用过的标签及其使用次数。
    """
    collection = get_memories_collection()
    
    match_stage = {}
    if user_id:
        match_stage = {"$match": {"user_id": user_id}}
    
    pipeline = []
    if match_stage:
        pipeline.append(match_stage)
    
    pipeline.extend([
        {"$unwind": "$tags"},
        {"$group": {"_id": "$tags", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}}
    ])
    
    tags = {}
    async for doc in collection.aggregate(pipeline):
        tags[doc["_id"]] = doc["count"]
    
    return APIResponse(data=tags)


# ==================== 动态路径路由 ====================

@app.get("/memories/{memory_id}", response_model=APIResponse, tags=["记忆管理"])
async def get_memory(memory_id: str):
    """
    获取单个记忆
    
    每次访问会更新访问时间和访问次数。
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的记忆ID")
    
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
        raise HTTPException(status_code=404, detail="记忆不存在")
    
    return APIResponse(data=serialize_memory(doc))



@app.put("/memories/{memory_id}", response_model=APIResponse, tags=["记忆管理"])
async def update_memory(memory_id: str, update: MemoryUpdate):
    """
    更新记忆
    
    LLM 可以修改任何已存储的记忆。
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的记忆ID")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="没有提供更新内容")
    
    update_data["updated_at"] = datetime.utcnow()
    
    result = await collection.find_one_and_update(
        {"_id": oid},
        {"$set": update_data},
        return_document=True
    )
    
    if not result:
        raise HTTPException(status_code=404, detail="记忆不存在")
    
    return APIResponse(
        message="记忆更新成功",
        data=serialize_memory(result)
    )


@app.delete("/memories/{memory_id}", response_model=APIResponse, tags=["记忆管理"])
async def delete_memory(memory_id: str):
    """
    删除记忆
    
    LLM 可以选择性遗忘不再需要的记忆。
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的记忆ID")
    
    result = await collection.delete_one({"_id": oid})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="记忆不存在")
    
    return APIResponse(message="记忆已删除")


# ==================== 搜索和列表 ====================

@app.get("/memories", response_model=APIResponse, tags=["记忆搜索"])
async def search_memories(
    user_id: Optional[str] = None,
    keyword: Optional[str] = None,
    memory_type: Optional[MemoryType] = None,
    tags: Optional[str] = Query(None, description="逗号分隔的标签列表"),
    min_importance: Optional[int] = Query(None, ge=1, le=10),
    max_importance: Optional[int] = Query(None, ge=1, le=10),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = Query(50, ge=1, le=500),
    skip: int = Query(0, ge=0),
    sort_by: str = "created_at",
    sort_order: int = Query(-1, ge=-1, le=1)
):
    """
    搜索记忆
    
    支持多种过滤条件的组合搜索。
    """
    collection = get_memories_collection()
    
    # 构建查询条件
    query = {}
    
    if user_id:
        query["user_id"] = user_id
    
    if keyword:
        query["$text"] = {"$search": keyword}
    
    if memory_type:
        query["memory_type"] = memory_type.value
    
    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        query["tags"] = {"$all": tag_list}
    
    if min_importance is not None or max_importance is not None:
        query["importance"] = {}
        if min_importance is not None:
            query["importance"]["$gte"] = min_importance
        if max_importance is not None:
            query["importance"]["$lte"] = max_importance
        if not query["importance"]:
            del query["importance"]
    
    if start_date or end_date:
        query["created_at"] = {}
        if start_date:
            query["created_at"]["$gte"] = start_date
        if end_date:
            query["created_at"]["$lte"] = end_date
    
    # 执行查询
    cursor = collection.find(query)
    cursor = cursor.sort(sort_by, sort_order)
    cursor = cursor.skip(skip).limit(limit)
    
    memories = []
    async for doc in cursor:
        memories.append(serialize_memory(doc))
    
    total = await collection.count_documents(query)
    
    return APIResponse(
        data={
            "memories": memories,
            "total": total,
            "limit": limit,
            "skip": skip
        }
    )


@app.get("/memories/recent/{user_id}", response_model=APIResponse, tags=["记忆搜索"])
async def get_recent_memories(
    user_id: str,
    limit: int = Query(10, ge=1, le=100)
):
    """
    获取用户最近的记忆
    
    按创建时间倒序返回。
    """
    collection = get_memories_collection()
    
    cursor = collection.find({"user_id": user_id})
    cursor = cursor.sort("created_at", -1).limit(limit)
    
    memories = []
    async for doc in cursor:
        memories.append(serialize_memory(doc))
    
    return APIResponse(data=memories)


@app.get("/memories/important/{user_id}", response_model=APIResponse, tags=["记忆搜索"])
async def get_important_memories(
    user_id: str,
    min_importance: int = Query(7, ge=1, le=10),
    limit: int = Query(20, ge=1, le=100)
):
    """
    获取用户重要的记忆
    
    返回重要程度高于阈值的记忆。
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
    
    return APIResponse(data=memories)


# ==================== 批量操作 ====================

@app.post("/memories/batch", response_model=APIResponse, tags=["批量操作"])
async def batch_create_memories(batch: BatchMemoryCreate):
    """
    批量创建记忆
    
    一次性存储多条记忆。
    """
    collection = get_memories_collection()
    
    docs = []
    for memory in batch.memories:
        doc = memory.model_dump()
        doc["created_at"] = datetime.utcnow()
        doc["updated_at"] = datetime.utcnow()
        doc["last_accessed"] = datetime.utcnow()
        doc["access_count"] = 0
        docs.append(doc)
    
    result = await collection.insert_many(docs)
    
    # 添加 ID 到返回数据
    for i, inserted_id in enumerate(result.inserted_ids):
        docs[i]["_id"] = str(inserted_id)
    
    return APIResponse(
        message=f"成功创建 {len(result.inserted_ids)} 条记忆",
        data=docs
    )


@app.delete("/memories/batch", response_model=APIResponse, tags=["批量操作"])
async def batch_delete_memories(batch: BatchMemoryDelete):
    """
    批量删除记忆
    
    一次性删除多条记忆。
    """
    collection = get_memories_collection()
    
    try:
        oids = [ObjectId(id) for id in batch.ids]
    except InvalidId:
        raise HTTPException(status_code=400, detail="包含无效的记忆ID")
    
    result = await collection.delete_many({"_id": {"$in": oids}})
    
    return APIResponse(
        message=f"成功删除 {result.deleted_count} 条记忆",
        data={"deleted_count": result.deleted_count}
    )


@app.put("/memories/batch", response_model=APIResponse, tags=["批量操作"])
async def batch_update_memories(batch: BatchMemoryUpdate):
    """
    批量更新记忆
    
    对多条记忆应用相同的更新。
    """
    collection = get_memories_collection()
    
    try:
        oids = [ObjectId(id) for id in batch.ids]
    except InvalidId:
        raise HTTPException(status_code=400, detail="包含无效的记忆ID")
    
    update_data = {k: v for k, v in batch.update.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="没有提供更新内容")
    
    update_data["updated_at"] = datetime.utcnow()
    
    result = await collection.update_many(
        {"_id": {"$in": oids}},
        {"$set": update_data}
    )
    
    return APIResponse(
        message=f"成功更新 {result.modified_count} 条记忆",
        data={"modified_count": result.modified_count}
    )




@app.post("/memories/tags/add", response_model=APIResponse, tags=["标签管理"])
async def add_tag_to_memories(
    tag: str,
    memory_ids: List[str]
):
    """
    为多条记忆添加标签
    """
    collection = get_memories_collection()
    
    try:
        oids = [ObjectId(id) for id in memory_ids]
    except InvalidId:
        raise HTTPException(status_code=400, detail="包含无效的记忆ID")
    
    result = await collection.update_many(
        {"_id": {"$in": oids}},
        {"$addToSet": {"tags": tag}, "$set": {"updated_at": datetime.utcnow()}}
    )
    
    return APIResponse(
        message=f"已为 {result.modified_count} 条记忆添加标签",
        data={"modified_count": result.modified_count}
    )


@app.post("/memories/tags/remove", response_model=APIResponse, tags=["标签管理"])
async def remove_tag_from_memories(
    tag: str,
    memory_ids: List[str]
):
    """
    从多条记忆移除标签
    """
    collection = get_memories_collection()
    
    try:
        oids = [ObjectId(id) for id in memory_ids]
    except InvalidId:
        raise HTTPException(status_code=400, detail="包含无效的记忆ID")
    
    result = await collection.update_many(
        {"_id": {"$in": oids}},
        {"$pull": {"tags": tag}, "$set": {"updated_at": datetime.utcnow()}}
    )
    
    return APIResponse(
        message=f"已从 {result.modified_count} 条记忆移除标签",
        data={"modified_count": result.modified_count}
    )


# ==================== 记忆关联 ====================

@app.post("/memories/{memory_id}/relate", response_model=APIResponse, tags=["记忆关联"])
async def relate_memories(memory_id: str, request: RelateMemoriesRequest):
    """
    关联记忆
    
    建立记忆之间的关联关系。
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
        related_oids = [ObjectId(id) for id in request.related_ids]
    except InvalidId:
        raise HTTPException(status_code=400, detail="包含无效的记忆ID")
    
    # 检查主记忆是否存在
    main_memory = await collection.find_one({"_id": oid})
    if not main_memory:
        raise HTTPException(status_code=404, detail="主记忆不存在")
    
    # 添加关联到主记忆
    await collection.update_one(
        {"_id": oid},
        {
            "$addToSet": {"related_memories": {"$each": request.related_ids}},
            "$set": {"updated_at": datetime.utcnow()}
        }
    )
    
    # 如果是双向关联，也更新关联的记忆
    if request.bidirectional:
        await collection.update_many(
            {"_id": {"$in": related_oids}},
            {
                "$addToSet": {"related_memories": memory_id},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )
    
    return APIResponse(message="记忆关联成功")


@app.get("/memories/{memory_id}/related", response_model=APIResponse, tags=["记忆关联"])
async def get_related_memories(memory_id: str):
    """
    获取关联的记忆
    """
    collection = get_memories_collection()
    
    try:
        oid = ObjectId(memory_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的记忆ID")
    
    # 获取主记忆
    memory = await collection.find_one({"_id": oid})
    if not memory:
        raise HTTPException(status_code=404, detail="记忆不存在")
    
    related_ids = memory.get("related_memories", [])
    if not related_ids:
        return APIResponse(data=[])
    
    try:
        related_oids = [ObjectId(id) for id in related_ids]
    except InvalidId:
        return APIResponse(data=[])
    
    cursor = collection.find({"_id": {"$in": related_oids}})
    
    related = []
    async for doc in cursor:
        related.append(serialize_memory(doc))
    
    return APIResponse(data=related)




# ==================== 大脑控制 ====================

@app.post("/brain/cleanup", response_model=APIResponse, tags=["大脑控制"])
async def brain_cleanup(request: BrainCleanupRequest):
    """
    清理大脑
    
    删除不重要或长期未访问的记忆。
    """
    collection = get_memories_collection()
    
    query = {}
    
    if request.user_id:
        query["user_id"] = request.user_id
    
    if request.before_date:
        query["created_at"] = {"$lt": request.before_date}
    
    if request.max_importance:
        query["importance"] = {"$lte": request.max_importance}
    
    if request.inactive_days:
        cutoff_date = datetime.utcnow() - timedelta(days=request.inactive_days)
        query["last_accessed"] = {"$lt": cutoff_date}
    
    if not query:
        raise HTTPException(status_code=400, detail="请至少提供一个清理条件")
    
    # 先统计要删除的数量
    count = await collection.count_documents(query)
    
    if count > 0:
        result = await collection.delete_many(query)
        return APIResponse(
            message=f"清理完成，已删除 {result.deleted_count} 条记忆",
            data={"deleted_count": result.deleted_count}
        )
    
    return APIResponse(message="没有符合条件的记忆需要清理", data={"deleted_count": 0})


@app.delete("/brain/reset", response_model=APIResponse, tags=["大脑控制"])
async def brain_reset(request: BrainResetRequest):
    """
    重置大脑
    
    ⚠️ 危险操作：清空所有记忆！
    """
    if not request.confirm:
        raise HTTPException(
            status_code=400, 
            detail="请设置 confirm=true 以确认此危险操作"
        )
    
    collection = get_memories_collection()
    
    query = {}
    if request.user_id:
        query["user_id"] = request.user_id
    
    result = await collection.delete_many(query)
    
    scope = f"用户 {request.user_id}" if request.user_id else "所有"
    
    return APIResponse(
        message=f"大脑重置完成，已删除 {scope} 的 {result.deleted_count} 条记忆",
        data={"deleted_count": result.deleted_count}
    )


@app.get("/brain/export", response_model=APIResponse, tags=["大脑控制"])
async def brain_export(
    user_id: Optional[str] = None,
    format: str = "json"
):
    """
    导出记忆
    
    导出所有记忆数据。
    """
    collection = get_memories_collection()
    
    query = {}
    if user_id:
        query["user_id"] = user_id
    
    cursor = collection.find(query)
    
    memories = []
    async for doc in cursor:
        serialized = serialize_memory(doc)
        # 转换 datetime 为字符串
        for key in ["created_at", "updated_at", "last_accessed"]:
            if key in serialized and isinstance(serialized[key], datetime):
                serialized[key] = serialized[key].isoformat()
        memories.append(serialized)
    
    return APIResponse(
        message=f"成功导出 {len(memories)} 条记忆",
        data={
            "memories": memories,
            "exported_at": datetime.utcnow().isoformat(),
            "count": len(memories)
        }
    )


@app.post("/brain/import", response_model=APIResponse, tags=["大脑控制"])
async def brain_import(data: ImportData):
    """
    导入记忆
    
    从导出的数据恢复记忆。
    """
    collection = get_memories_collection()
    
    imported_count = 0
    skipped_count = 0
    
    for memory_data in data.memories:
        # 移除 _id 如果存在，让 MongoDB 生成新的
        original_id = memory_data.pop("_id", None)
        
        # 转换日期字符串
        for key in ["created_at", "updated_at", "last_accessed"]:
            if key in memory_data and isinstance(memory_data[key], str):
                try:
                    memory_data[key] = datetime.fromisoformat(memory_data[key].replace("Z", "+00:00"))
                except:
                    memory_data[key] = datetime.utcnow()
        
        # 确保必要字段存在
        if "created_at" not in memory_data:
            memory_data["created_at"] = datetime.utcnow()
        if "updated_at" not in memory_data:
            memory_data["updated_at"] = datetime.utcnow()
        if "last_accessed" not in memory_data:
            memory_data["last_accessed"] = datetime.utcnow()
        if "access_count" not in memory_data:
            memory_data["access_count"] = 0
        
        try:
            await collection.insert_one(memory_data)
            imported_count += 1
        except Exception as e:
            skipped_count += 1
    
    return APIResponse(
        message=f"导入完成：成功 {imported_count} 条，跳过 {skipped_count} 条",
        data={
            "imported_count": imported_count,
            "skipped_count": skipped_count
        }
    )


# ==================== 健康检查 ====================

@app.get("/health", tags=["系统"])
async def health_check():
    """健康检查"""
    try:
        collection = get_memories_collection()
        await collection.find_one()
        db_status = "connected"
    except:
        db_status = "disconnected"
    
    return {
        "status": "healthy",
        "database": db_status,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/", tags=["系统"])
async def root():
    """API 根路径"""
    return {
        "name": "Dify 长期记忆 API",
        "version": "1.0.0",
        "description": "为 LLM 提供永久性长期记忆存储",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )

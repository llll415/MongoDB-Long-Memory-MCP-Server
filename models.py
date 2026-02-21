"""
数据模型定义
"""
from datetime import datetime
from typing import Optional, List, Any, Dict
from pydantic import BaseModel, Field
from enum import Enum


class MemoryType(str, Enum):
    """记忆类型枚举"""
    FACT = "fact"           # 事实
    PREFERENCE = "preference"  # 偏好
    EXPERIENCE = "experience"  # 经历
    KNOWLEDGE = "knowledge"    # 知识
    CONTEXT = "context"        # 上下文
    EMOTION = "emotion"        # 情感
    GOAL = "goal"             # 目标
    TASK = "task"             # 任务
    CONVERSATION = "conversation"  # 对话
    OTHER = "other"           # 其他


class MemoryBase(BaseModel):
    """记忆基础模型"""
    user_id: str = Field(default="default", description="用户/会话ID")
    content: str = Field(..., description="记忆内容")
    memory_type: MemoryType = Field(default=MemoryType.OTHER, description="记忆类型")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="扩展元数据")
    importance: int = Field(default=5, ge=1, le=10, description="重要程度 1-10")
    related_memories: List[str] = Field(default_factory=list, description="关联记忆ID列表")


class MemoryCreate(MemoryBase):
    """创建记忆的请求模型"""
    pass


class MemoryUpdate(BaseModel):
    """更新记忆的请求模型"""
    content: Optional[str] = None
    memory_type: Optional[MemoryType] = None
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    importance: Optional[int] = Field(default=None, ge=1, le=10)
    related_memories: Optional[List[str]] = None


class Memory(MemoryBase):
    """完整的记忆模型"""
    id: str = Field(..., alias="_id", description="记忆ID")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="更新时间")
    last_accessed: datetime = Field(default_factory=datetime.utcnow, description="最后访问时间")
    access_count: int = Field(default=0, description="访问次数")
    
    class Config:
        populate_by_name = True


class MemorySearchParams(BaseModel):
    """记忆搜索参数"""
    user_id: Optional[str] = None
    keyword: Optional[str] = None
    memory_type: Optional[MemoryType] = None
    tags: Optional[List[str]] = None
    min_importance: Optional[int] = Field(default=None, ge=1, le=10)
    max_importance: Optional[int] = Field(default=None, ge=1, le=10)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = Field(default=50, ge=1, le=500)
    skip: int = Field(default=0, ge=0)
    sort_by: str = Field(default="created_at")
    sort_order: int = Field(default=-1, ge=-1, le=1)


class BatchMemoryCreate(BaseModel):
    """批量创建记忆的请求模型"""
    memories: List[MemoryCreate]


class BatchMemoryDelete(BaseModel):
    """批量删除记忆的请求模型"""
    ids: List[str]


class BatchMemoryUpdate(BaseModel):
    """批量更新记忆的请求模型"""
    ids: List[str]
    update: MemoryUpdate


class RelateMemoriesRequest(BaseModel):
    """关联记忆的请求模型"""
    related_ids: List[str] = Field(..., description="要关联的记忆ID列表")
    bidirectional: bool = Field(default=True, description="是否双向关联")


class BrainCleanupRequest(BaseModel):
    """大脑清理请求"""
    user_id: Optional[str] = None
    before_date: Optional[datetime] = None
    max_importance: Optional[int] = Field(default=3, ge=1, le=10, description="清理重要程度低于此值的记忆")
    inactive_days: Optional[int] = Field(default=None, ge=1, description="清理多少天未访问的记忆")


class BrainResetRequest(BaseModel):
    """大脑重置请求"""
    user_id: Optional[str] = None
    confirm: bool = Field(default=False, description="确认重置")


class MemoryStats(BaseModel):
    """记忆统计"""
    total_count: int
    user_count: int
    type_distribution: Dict[str, int]
    tag_distribution: Dict[str, int]
    importance_distribution: Dict[str, int]
    avg_importance: float
    oldest_memory: Optional[datetime]
    newest_memory: Optional[datetime]


class APIResponse(BaseModel):
    """API 响应模型"""
    success: bool = True
    message: str = "操作成功"
    data: Any = None


class ExportFormat(str, Enum):
    """导出格式"""
    JSON = "json"


class ImportData(BaseModel):
    """导入数据模型"""
    memories: List[Dict[str, Any]]
    overwrite: bool = Field(default=False, description="是否覆盖已存在的记忆")

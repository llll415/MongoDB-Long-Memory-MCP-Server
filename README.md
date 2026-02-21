# LLM 长期记忆 API&MCP

为 LLM 提供长期记忆存储能力，支持持久化存储和检索用户信息。

[README_EN](README_EN.md) | [MCP 工具使用指南](MCP_TOOL_GUIDE.md)

## 功能

- 基于 MongoDB 的持久化存储
- 支持关键词、标签、时间范围等多维度搜索
- 灵活的标签系统
- 记忆关联功能
- 统计分析
- 支持 REST API 和 MCP 两种访问方式
- OpenAPI 文档自动生成

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境

创建 `.env` 文件：

```env
MONGODB_URL=mongodb://127.0.0.1:27017
MONGODB_DB_NAME=bot_memory
API_HOST=0.0.0.0
API_PORT=8100
```

### 3. 启动服务

```bash
python main.py
```

或使用 uvicorn：

```bash
uvicorn main:app --host 0.0.0.0 --port 8100 --reload
```

启动后访问 `http://localhost:8100/docs` 查看 API 文档。

## API 端点

### 记忆管理

| 方法 | 端点 | 功能 |
|------|------|------|
| `POST` | `/memories` | 创建记忆 |
| `GET` | `/memories/{id}` | 获取记忆 |
| `PUT` | `/memories/{id}` | 更新记忆 |
| `DELETE` | `/memories/{id}` | 删除记忆 |
| `GET` | `/memories` | 搜索记忆 |
| `GET` | `/memories/recent/{user_id}` | 最近记忆 |
| `GET` | `/memories/important/{user_id}` | 重要记忆 |

### 批量操作

| 方法 | 端点 | 功能 |
|------|------|------|
| `POST` | `/memories/batch` | 批量创建 |
| `PUT` | `/memories/batch` | 批量更新 |
| `DELETE` | `/memories/batch` | 批量删除 |

### 标签管理

| 方法 | 端点 | 功能 |
|------|------|------|
| `GET` | `/memories/tags` | 获取所有标签 |
| `POST` | `/memories/tags/add` | 添加标签 |
| `POST` | `/memories/tags/remove` | 移除标签 |

### 记忆关联

| 方法 | 端点 | 功能 |
|------|------|------|
| `POST` | `/memories/{id}/relate` | 关联记忆 |
| `GET` | `/memories/{id}/related` | 获取关联记忆 |

### 大脑控制

| 方法 | 端点 | 功能 |
|------|------|------|
| `GET` | `/memories/stats` | 统计信息 |
| `POST` | `/brain/cleanup` | 清理记忆 |
| `DELETE` | `/brain/reset` | 重置大脑 |
| `GET` | `/brain/export` | 导出记忆 |
| `POST` | `/brain/import` | 导入记忆 |

## MCP 集成

本项目支持 [Model Context Protocol (MCP)](https://modelcontextprotocol.io)，可作为 MCP 服务器与支持 MCP 的客户端集成。

### 配置方式

在 MCP 客户端配置文件中添加：

```json
{
  "mcpServers": {
    "long-memory": {
      "url": "http://localhost:8100/mcp",
      "type": "sse"
    }
  }
}
```

如果是远程服务器，将 `localhost` 替换为实际 IP 地址。

### MCP 端点

`http://localhost:8100/mcp` (HTTP SSE 模式)

详细使用指南请参阅 [MCP 工具使用指南](MCP_TOOL_GUIDE.md)。

## 记忆类型

| 类型 | 说明 |
|------|------|
| `fact` | 事实信息 |
| `preference` | 用户偏好 |
| `experience` | 经历事件 |
| `knowledge` | 知识信息 |
| `context` | 上下文信息 |
| `emotion` | 情感状态 |
| `goal` | 目标愿望 |
| `task` | 待办任务 |
| `conversation` | 对话记录 |
| `other` | 其他类型 |

## 项目结构

```
├── main.py           # FastAPI 主程序
├── mcp_server.py     # MCP 服务器
├── config.py         # 配置管理
├── database.py       # MongoDB 连接
├── models.py         # 数据模型
└── requirements.txt  # 依赖列表
```

## 配置说明

| 环境变量 | 默认值 | 说明 |
|---------|-------|------|
| `MONGODB_URL` | `mongodb://127.0.0.1:27017` | MongoDB 连接地址 |
| `MONGODB_DB_NAME` | `bot_memory` | 数据库名称 |
| `API_HOST` | `0.0.0.0` | API 监听地址 |
| `API_PORT` | `8100` | API 端口 |

## AI 声明

本项目代码由 Claude Opus 4.5 完成，文档由 GLM-5 完成。

## License

MIT License
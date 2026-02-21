# LLM Long-Term Memory API&MCP

Provides long-term memory storage for LLMs, enabling persistent storage and retrieval of user information.

[中文README](README.md) | [MCP Tool Guide](MCP_TOOL_GUIDE.md)

## Features

- MongoDB-based persistent storage
- Multi-dimensional search: keywords, tags, time range
- Flexible tagging system
- Memory association
- Statistics and analytics
- REST API and MCP support
- Auto-generated OpenAPI documentation

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file:

```env
MONGODB_URL=mongodb://127.0.0.1:27017
MONGODB_DB_NAME=bot_memory
API_HOST=0.0.0.0
API_PORT=8100
```

### 3. Run the Server

```bash
python main.py
```

Or with uvicorn:

```bash
uvicorn main:app --host 0.0.0.0 --port 8100 --reload
```

Access `http://localhost:8100/docs` for API documentation.

## API Endpoints

### Memory Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/memories` | Create memory |
| `GET` | `/memories/{id}` | Get memory |
| `PUT` | `/memories/{id}` | Update memory |
| `DELETE` | `/memories/{id}` | Delete memory |
| `GET` | `/memories` | Search memories |
| `GET` | `/memories/recent/{user_id}` | Recent memories |
| `GET` | `/memories/important/{user_id}` | Important memories |

### Batch Operations

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/memories/batch` | Batch create |
| `PUT` | `/memories/batch` | Batch update |
| `DELETE` | `/memories/batch` | Batch delete |

### Tag Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/memories/tags` | Get all tags |
| `POST` | `/memories/tags/add` | Add tags |
| `POST` | `/memories/tags/remove` | Remove tags |

### Memory Association

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/memories/{id}/relate` | Relate memories |
| `GET` | `/memories/{id}/related` | Get related memories |

### Brain Control

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/memories/stats` | Statistics |
| `POST` | `/brain/cleanup` | Cleanup memories |
| `DELETE` | `/brain/reset` | Reset brain |
| `GET` | `/brain/export` | Export memories |
| `POST` | `/brain/import` | Import memories |

## MCP Integration

This project supports [Model Context Protocol (MCP)](https://modelcontextprotocol.io) and can be integrated with MCP-compatible clients.

### Configuration

Add to your MCP client configuration:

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

For remote servers, replace `localhost` with the actual IP address.

### MCP Endpoint

`http://localhost:8100/mcp` (HTTP SSE mode)

For detailed usage, see [MCP Tool Guide](MCP_TOOL_GUIDE.md).

## Memory Types

| Type | Description |
|------|-------------|
| `fact` | Factual information |
| `preference` | User preferences |
| `experience` | Events and experiences |
| `knowledge` | Knowledge information |
| `context` | Contextual information |
| `emotion` | Emotional states |
| `goal` | Goals and wishes |
| `task` | To-do tasks |
| `conversation` | Conversation records |
| `other` | Other types |

## Project Structure

```
├── main.py           # FastAPI application
├── mcp_server.py     # MCP server
├── config.py         # Configuration
├── database.py       # MongoDB connection
├── models.py         # Data models
└── requirements.txt  # Dependencies
```

## Configuration

| Environment Variable | Default | Description |
|---------------------|---------|-------------|
| `MONGODB_URL` | `mongodb://127.0.0.1:27017` | MongoDB connection URL |
| `MONGODB_DB_NAME` | `bot_memory` | Database name |
| `API_HOST` | `0.0.0.0` | API host |
| `API_PORT` | `8100` | API port |

## AI Statement

The code in this project was written by Claude Opus 4.5, and the documentation was written by GLM-5.

## License

MIT License

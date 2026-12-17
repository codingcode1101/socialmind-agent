# SocialMind Agent — 数据模型与存储设计 (DATA_SCHEMA)

## 1. 统一消息模型 (`Message`)

所有导入格式（JSONL / JSON / CSV / TXT / Markdown）与数据源适配器（WeChat / Telegram / Discord）均归一化为以下 Pydantic 模型并持久化至 SQLite `messages` 表：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `message_id` | `str` | 是 | 全局唯一 ID（若源文件缺失，基于 `platform + conversation_id + sender + timestamp + content` 生成确定性 SHA-256 哈希，确保增量导入幂等去重） |
| `platform` | `str` | 是 | 来源平台，如 `wechat`, `telegram`, `discord`, `generic` |
| `conversation_id` | `str` | 是 | 会话唯一标识（如 `dm_alice` 或 `group_tech`） |
| `conversation_name` | `str` | 否 | 会话显示名（联系人名或群聊名） |
| `is_group` | `bool` | 是 | 是否群聊，默认 `false` |
| `sender_id` | `str` | 是 | 发送者唯一标识 |
| `sender_name` | `str` | 是 | 发送者显示名称 |
| `timestamp` | `datetime` | 是 | ISO-8601 UTC/带时区时间戳 |
| `message_type` | `str` | 是 | `text` / `image` / `voice` / `link` / `file` / `system` 等 |
| `content` | `str` | 是 | 消息文本内容或媒体转写/占位描述 |
| `reply_to` | `str \| None` | 否 | 被引用消息 ID |
| `attachment_path` | `str \| None` | 否 | 本地附件相对路径 |
| `metadata` | `dict` | 否 | 原始扩展字段（JSON 序列化存储） |

## 2. SQLite 表结构

- **`contacts`**：联系人/会话主表（`conversation_id` PK、`display_name`、`is_group`、`platform`、`aliases_json`、`created_at`、`updated_at`）。
- **`messages`**：消息事实表（`message_id` PK、`conversation_id` FK、`sender_id`、`sender_name`、`timestamp`、`message_type`、`content`、`reply_to`、`attachment_path`、`metadata_json`）。
- **`messages_fts`**：SQLite FTS5 虚拟表（`message_id UNINDEXED`, `conversation_id UNINDEXED`, `sender_name`, `content`，通过插入/删除逻辑保持与 `messages` 严格同步）。
- **`contact_memories`**：联系人长期记忆表（`memory_id` PK、`conversation_id`、`category`、`content`、`source_message_ids_json`、`confidence`、`fact_type` [`fact` / `inference`]、`created_at`、`updated_at`）。
- **`user_memory`**：用户自身表达习惯与偏好键值表。
- **`import_logs`**：导入审计日志（文件路径、总条数、新增、重复跳过、错误条数、耗时）。

## 3. 五层记忆映射

1. **Conversation Memory** -> SQLite `messages` + `messages_fts`
2. **Contact Memory** -> SQLite `contact_memories` + 渲染视图 `data/memory/<conversation_id>.md`
3. **User Memory** -> SQLite `user_memory` + `data/memory/user_profile.md`
4. **Episodic Memory** -> `contact_memories` 中 `category in ('event', 'commitment', 'todo')`
5. **Working Memory** -> 单次 Agent 运行的 `AgentState` 内存态，结束后写入脱敏 Trace

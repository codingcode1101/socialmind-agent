---
name: context-retrieval
description: 按任务需求动态组合 FTS5 关键词检索、时间窗口与消息前后上下文，严格控制 Token 消耗。
metadata:
  version: "0.1.0"
  status: "active"
---

# Context Retrieval Skill

## 功能描述
在严格 Token 预算内精准召回与当前问题相关的聊天片段，避免无条件发送全量历史记录。

## 触发条件
- 任何需要查找历史讨论细节、定位某条消息前后对话的请求

## 执行流程
1. 调用 `search_messages` 定位命中消息。
2. 对关键命中调用 `get_message_context(before=5, after=5)` 补全上下文。
3. 交由 `ContextBuilder` 按 Token 预算截断并包裹不可信数据边界。

## 可用工具
- `search_messages`
- `get_recent_messages`
- `get_message_context`

## 输入输出要求
- 输入：联系人、关键词、时间范围或目标 `message_id`。
- 输出：有序、去重且受 Token 预算约束的消息列表。

## 约束条件
- 禁止无条件将整库历史聊天发送给模型。

## 评估标准
- FTS5 关键词检索准确率 = 100%（针对测试集）
- 单次上下文不超过 `SOCIALMIND_MAX_CONTEXT_TOKENS`

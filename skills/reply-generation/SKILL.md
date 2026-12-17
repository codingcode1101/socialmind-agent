---
name: reply-generation
description: 结合最近上下文、历史相关话题、联系人记忆与用户表达习惯，生成自然、去 AI 味的回复建议。
metadata:
  version: "0.1.0"
  status: "active"
---

# Reply Generation Skill

## 功能描述
针对联系人发来的最新消息与用户表达意图，生成可直接参考的推荐回复、备选回复、回复思路及潜在沟通风险提示。

## 触发条件
- 用户输入“帮我回复……”“怎么回……”“给我几个回复建议”
- CLI 执行 `socialmind reply`

## 执行流程
1. 调用 `get_recent_messages` 获取最近上下文。
2. 基于最新消息关键词调用 `search_messages` 检索历史相关话题。
3. 调用 `get_contact_memory` 读取联系人偏好与约定。
4. 调用 `generate_reply` 按指定风格（自然/幽默/简洁/真诚/正式/轻松/高情商）生成建议。

## 可用工具
- `get_recent_messages`
- `search_messages`
- `get_contact_memory`
- `generate_reply`

## 输入输出要求
- 输入：联系人、最新消息、表达意图、可选风格。
- 输出：`ReplySuggestionResult`（推荐回复、备选回复、回复思路、潜在沟通问题、人工发送提示）。

## 约束条件
- 禁止机械套话、过度讨好、分点说教或明显 AI 痕迹。
- 仅提供建议，绝不自动操作微信发送消息。

## 评估标准
- 回复自然度与上下文贴合度人工抽检 >= 4/5
- 始终包含人工确认发送提醒

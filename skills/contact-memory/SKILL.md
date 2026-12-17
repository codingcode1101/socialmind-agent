---
name: contact-memory
description: 为每个联系人维护可溯源、可纠错、可删除的独立长期记忆（SQLite 权威源 + Markdown 视图）。
metadata:
  version: "0.1.0"
  status: "active"
---

# Contact Memory Skill

## 功能描述
查看、增量新增、去重更新与清理联系人长期记忆（兴趣爱好、沟通偏好、重要事件、历史约定、共同话题、待办事项）。

## 触发条件
- 用户查看或更新某位联系人的长期记忆
- 对话分析中确认了高置信度的新事实或历史约定

## 执行流程
1. 调用 `get_contact_memory` 读取已有记忆避免重复。
2. 校验新条目是否包含敏感个人隐私（手机号、身份证、银行卡等，默认不提取不入库）。
3. 调用 `update_contact_memory` 写入 SQLite 并同步渲染 Markdown 视图。

## 可用工具
- `get_contact_profile`
- `get_contact_memory`
- `update_contact_memory`

## 输入输出要求
- 输入：联系人、类别、内容、来源 `message_id` 列表、置信度、`fact` 或 `inference` 标记。
- 输出：结构化 `MemoryItem` 及同步后的 Markdown 路径。

## 约束条件
- SQLite 为唯一权威数据源，Markdown 仅作为同步渲染视图。
- 默认不提取或长期保存他人敏感个人信息。

## 评估标准
- 重复记忆比例 <= 5%
- 每条自动提取记忆均带来源 `message_id` 与置信度

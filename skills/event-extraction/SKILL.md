---
name: event-extraction
description: 从聊天记录中提取重要事件、见面约定与尚未完成的承诺/待办。
metadata:
  version: "0.1.0"
  status: "active"
---

# Event Extraction Skill

## 功能描述
扫描历史聊天记录，定位所有时间明确的事件、约定与用户/对方许下的承诺。

## 触发条件
- 用户询问“我有没有答应对方什么事还没做？”“帮我找一下我们约好的时间”

## 执行流程
1. 调用 `extract_events` 与 `extract_commitments`。
2. 必要时调用 `get_message_context` 核对约定是否后续已取消或完成。

## 可用工具
- `extract_events`
- `extract_commitments`
- `get_message_context`

## 输入输出要求
- 输入：联系人、扫描条数上限。
- 输出：带 `message_id` 和时间戳的事件/承诺列表。

## 约束条件
- 必须返回原始消息时间与引用，便于用户核实当前是否仍有效。

## 评估标准
- 约定与待办召回率 >= 85%

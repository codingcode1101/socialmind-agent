---
name: communication-review
description: 复盘用户自身的表达方式、倾听习惯与沟通盲区，给出具体可落地的改进建议。
metadata:
  version: "0.1.0"
  status: "active"
---

# Communication Review Skill

## 功能描述
围绕用户自身发出的消息进行复盘，识别表达不清、话题中断或回复过长/过短等问题。

## 触发条件
- 用户提问“我有哪些可以改进的沟通习惯？”

## 执行流程
1. 调用 `get_recent_messages` 与 `get_conversation_statistics`。
2. 聚焦用户自身发言与上下文衔接，输出带具体消息引用的复盘建议。

## 可用工具
- `get_recent_messages`
- `get_conversation_statistics`
- `summarize_conversation`

## 输入输出要求
- 输入：联系人与时间窗口。
- 输出：聚焦用户侧可改进动作的 `ChatAnalysisResult`。

## 约束条件
- 聚焦用户自身可控的表达方式，不对他人做道德评判或心理定性。

## 评估标准
- 每条建议至少对应 1 条具体历史消息证据

---
name: interaction-analysis
description: 基于客观聊天记录计算双方消息量、主动开启话题次数、回复延迟与频率变化等互动指标。
metadata:
  version: "0.1.0"
  status: "active"
---

# Interaction Analysis Skill

## 功能描述
用确定性统计方法量化双人或群聊的客观互动趋势，避免主观臆断。

## 触发条件
- 用户询问“我们最近互动有什么变化”“谁主动得多”“回复速度怎么样”

## 执行流程
1. 调用 `get_conversation_statistics` 计算双方消息数、平均长度、主动开启会话次数、回复延迟中位数与按日趋势。
2. 如需解释具体峰值或空档，再调用 `search_messages` 抽样核对具体事件。

## 可用工具
- `get_conversation_statistics`
- `search_messages`

## 输入输出要求
- 输入：联系人、可选起止时间。
- 输出：`ConversationStatistics` 及客观文字解读。

## 约束条件
- 严禁将回复时长或消息数量直接等同于对方的好感程度或心理状态。

## 评估标准
- 所有统计数值与 SQLite 原始表严格一致

# Windows 微信 4.x 聊天记录导出方案调研报告

> 调研日期：2026-12-17（所有 GitHub 仓库 Star、最近推送时间与开源协议均通过 GitHub API 实测核验）

## 1. Windows 微信 4.x 架构变化与兼容性背景

Windows 微信自 4.0/4.1 起进行了底层重构：
- 进程名由 `WeChat.exe` 变为 `Weixin.exe`。
- 数据存储目录与数据库加密升级（新版 `xwechat_files` / `db_storage` 与 SQLCipher 4 / 新内存密钥机制）。
- **结论**：3.x 时代的老牌工具（如原版 `xaoyaoo/PyWxDump`、`LC044/WeChatMsg`）已失效、停更或删库，**绝不可直接选用**。

## 2. 主流开源项目实测对比

| 项目 | GitHub 仓库 | Star | 最近更新 | 协议 | 微信 4.x 兼容 | 导出格式 | 评估结论 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Moect** | `mofan6/Moect` | 2,253 | 2026-12-14 | **GPL-3.0** | 深度适配 Windows 4.x | HTML, **JSON**, **JSONL**, TXT, CSV, Markdown | **首选外部导出工具**。格式最全（原生 JSONL 契合 SocialMind），维护极活跃；因 GPL-3.0 协议，仅作为用户侧独立导出工具消费其产出文件，**不内嵌代码**。 |
| **WeFlow** | `hicccc77/WeFlow` | 16,898 | 2026-12-15 | 自定义/未标注标准 SPDX (`NOASSERTION`) | 支持 4.x | HTML, JSON, Markdown 等 | 社区热度最高、桌面体验好，适合作为第二备选；需注意协议条款，仅消费其标准导出文件。 |
| **wechat-chat-export** | `zhuzhangxue/wechat-chat-export` | 205 | 2026-10-13 | **Apache-2.0** | 明确支持 Windows 4.1.12+ | TXT, Markdown, JSON | 面向 LLM 场景设计，协议最友好（Apache-2.0），支持本地语音转文字，适合作为轻量化备选。 |
| **Weport** | `Panther114/Weport` | 268 | 2026-12-13 | `NOASSERTION` | 支持 Windows | 10 种格式（含 JSON/TXT/MD/XLSX） | 支持增量备份与精确时间筛选，持续活跃，可作为备选。 |
| **wxexport** | `zhiyu-zheng/wxexport` / `arldka/wxexport` | 0 | 2026-10 / 2026-12 | `NOASSERTION` / MIT | 4.x 截图+本地 OCR / Linux | 文本/自定义 | 社区体量极小；其中截图+OCR 路线不读数据库、规避内存 Hook，但效率与结构化精度偏低，不作为主力方案。 |
| **chatlog** | `sjzar/chatlog` | 9,165 | 2025-10-20 | 无协议 | 主要 3.x/早期 4.0 | 文本/HTTP/MCP | 超过一年未更新且无开源协议，暂不依赖。 |
| **PyWxDump** | `xaoyaoo/PyWxDump` | 9,602 | 2025-10-20 | 无协议 | 不支持 4.x | — | 仓库描述已标为“删库”，**明确排除**。 |

## 3. 安全风险与工程集成策略

1. **安全风险**：
   - 任何涉及读取本地加密数据库或内存密钥的工具均可能触发杀软误报，且产出的 `keys.json` 与明文数据库属于极高敏感隐私。
   - **规避原则**：不下载来历不明的闭源魔改版；仅由用户在本地按需运行开源工具导出到 `data/raw/`（已加入 `.gitignore`），SocialMind 绝不读取或存储微信密钥。
2. **SocialMind 集成决策（解耦适配器模式）**：
   - **不重复造轮子**：SocialMind 不内嵌微信数据库解密或进程注入逻辑。
   - **标准格式优先**：第一阶段即原生支持 `JSONL / JSON / CSV / TXT / Markdown`，可直接无缝承接 `Moect`、`WeFlow`、`wechat-chat-export` 的导出结果。
   - **适配器预留**：在 `src/socialmind/adapters/data_sources/wechat.py` 预留字段映射层，Phase 3 在真实 Windows 微信 4.x 导出样本上做一对一字段校验与增量同步优化。

# Claude Remote Control V2 - 架构设计文档

> 最后更新：2026-02-15

## 1. 核心理念：分层协作 (Tiered Collaboration)

V2 版本将系统从单一的"远程遥控器"升级为**"分层式人机协作系统"**，将安全保障与业务沟通彻底解耦：

1.  **Daemon (守护进程) - "生理反射层"**：
    * **职责**：拦截高危操作，处理原子化权限审批。通过 **智能屏幕映射** 注入数字键。
2.  **MCP Server (智能接口) - "主动意识层"**：
    * **职责**：提供 `ask_user_and_wait` 等工具，允许 Claude 主动发起邮件对话。
3.  **Session Start Hook (行为准则) - "认知逻辑层"**：
    * **职责**：在 Claude Code 会话启动时，通过 stdout 向 Claude 注入静态行为准则，使其理解系统规则及自身职责。

---

## 2. 行为准则注入

通过 `session_start.py` hook 在会话启动时向 Claude 输出一段**静态行为准则**（硬编码在 hook 中），包含：

* **流程认知**：明确告知 Claude 它运行在远程服务器上，且有一套基于邮件的审批与对话系统。
* **状态响应**：
    * 告知 Claude 可通过 `~/.claude-remote-control/presence.json` 读取用户在线状态。
    * 当在终端接收到 Daemon 的固定唤醒词（"User requested email communication..."）时，必须立即总结上下文并发送邮件。
* **交互边界**：理解哪些是 Daemon 处理的（权限数字），哪些是 MCP 处理的（自然语言回复）。

---

## 3. 详细组件设计

### 3.1 Daemon：智能开关
* **指令集**：`yes`, `no`, `always`, `mail me`。
* **mail me 机制**：
    * **触发场景**：用户可回复任意系统邮件（session 启动邮件或 permission 邮件）触发。
    * **屏幕检测**：注入前检测当前是否在 permission 审批页面。
    * **处理逻辑**：
        1. 若在审批页面 → 先按 No 关闭对话框 → 等待恢复 → 注入唤醒消息。
        2. 若不在审批页面 → 直接注入唤醒消息。
    * **唤醒消息**：`[Remote System] User requested mail communication. Please use ask_user_and_wait.`
    * 详见 [mail me 机制设计](./plans/2026-02-15-mail-me-mechanism-design.md)。

### 3.2 MCP Server：双向通信

**实现**：`src/claude_remote_control/mcps/remote_control.py`（基于 FastMCP）

* **ask_user_and_wait**：发送带 `#ticket_` ID 的邮件，使用 **PEEK 模式** 轮询回复，实现非抢占式监听。
* **get_presence**：提供用户在线状态查询。

安装方式：通过 `claude mcp add --scope user` 注册，启动命令为 `python -m claude_remote_control.mcps.remote_control`。

---

## 4. 安全与并发协议

* **标题隔离**：Daemon 识别 `#perm_` / `#session_`；MCP 识别 `#ticket_`。
* **认领机制**：两进程均使用 `BODY.PEEK` 读取邮件，仅在确认标题符合自身协议后，才标记邮件为已读（Seen）。

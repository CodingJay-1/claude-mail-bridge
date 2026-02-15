# Claude Remote Control V2 - 架构设计文档

## 1. 核心理念：分层协作 (Tiered Collaboration)

V2 版本将系统从单一的“远程遥控器”升级为**“分层式人机协作系统”**，将安全保障与业务沟通彻底解耦：

1.  **Daemon (守护进程) - "生理反射层"**：
    * **职责**：拦截高危操作，处理原子化权限审批。通过 **智能屏幕映射** 注入数字键。
2.  **MCP Server (智能接口) - "主动意识层"**：
    * **职责**：提供 `ask_user_and_wait` 等工具，允许 Claude 主动发起邮件对话。
3.  **Claude Skill (行为准则) - "认知逻辑层"**：
    * **职责**：向 Claude 注入全套交互流程的“知识”，使其理解系统规则及自身职责。

---

## 2. 新增组件：Claude Skill (关键升级)

为了确保 Claude 能够正确使用 MCP 工具，系统在安装时会向 Claude 注入一套 **Skill (能力描述)**：

* **流程认知**：明确告知 Claude 它运行在远程服务器上，且有一套基于邮件的审批与对话系统。
* **状态响应**：
    * 当读取到 `presence_mode` 为 `away` 时，禁止在终端“干等”，必须主动调用邮件工具。
    * 当在终端接收到 Daemon 的固定唤醒词（"User requested email communication..."）时，必须立即总结上下文并发送邮件。
* **交互边界**：理解哪些是 Daemon 处理的（权限数字），哪些是 MCP 处理的（自然语言回复）。

---

## 3. 详细组件设计

### 3.1 Daemon：智能开关
* **指令集**：`yes`, `no`, `always`, `mail me`。
* **mail me 握手协议**：
    1.  扫描屏幕找到 `No` 对应的数字并注入。
    2.  等待 1.5s 恢复 REPL。
    3.  注入固定唤醒词引导 Claude 调用 MCP 工具。

### 3.2 MCP Server：双向通信
* **ask_user_and_wait**：发送带 `#ticket_` ID 的邮件，使用 **PEEK 模式** 轮询回复，实现非抢占式监听。
* **Presence Management**：提供用户在线状态查询。

---

## 4. 安全与并发协议

* **标题隔离**：Daemon 识别 `#perm_`；MCP 识别 `#ticket_`。
* **认领机制**：两进程均使用 `BODY.PEEK` 读取邮件，仅在确认标题符合自身协议后，才标记邮件为已读（Seen）。
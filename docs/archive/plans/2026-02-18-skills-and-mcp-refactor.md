# Claude Remote Control Skills and MCP Refactor Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 重构 Claude Remote Control，将 skills 和 MCP servers 迁移到 assets/ 目录，实现一键安装/卸载功能。

**Architecture:**
1. 将 MCP servers 从 `mcps/` 迁移到 `assets/mcps/`，使用目录结构（每个 server 有自己的目录）
2. 将 skills 创建在 `assets/skills/` 目录
3. 实现 `install_claude_plugin()` 和 `uninstall_claude_plugin()` 函数，统一管理安装/卸载
4. 更新消息前缀为 `[Remote System : type]` 格式（Init、UserRequest）

**Tech Stack:**
- Python 3.8+
- Click (CLI framework)
- FastMCP
- shutil, pathlib (标准库)

---

## Task 1: 创建 assets 目录结构

**Files:**
- Create: `src/claude_remote_control/assets/__init__.py`
- Create: `src/claude_remote_control/assets/skills/__init__.py`
- Create: `src/claude_remote_control/assets/mcps/__init__.py`

**Step 1: 创建 assets 包**

```python
# src/claude_remote_control/assets/__init__.py
"""Assets package for Claude Remote Control."""
```

**Step 2: 创建 skills 子包**

```python
# src/claude_remote_control/assets/skills/__init__.py
"""Skills package for Claude Remote Control."""
```

**Step 3: 创建 mcps 子包**

```python
# src/claude_remote_control/assets/mcps/__init__.py
"""MCP servers package for Claude Remote Control."""
```

**Step 4: Commit**

```bash
git add src/claude_remote_control/assets/
git commit -m "chore: create assets package structure"
```

---

## Task 2: 创建 Skill 1 - claude-remote-control-init

**Files:**
- Create: `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`

**Step 1: 创建 skill 目录和文件**

```bash
mkdir -p src/claude_remote_control/assets/skills/claude-remote-control-init
```

**Step 2: 写入 SKILL.md**

```yaml
---
name: claude-remote-control-init
description: Use when Claude Remote Control is installed (presence.json exists). Provides behavior guidelines for remote collaboration scenarios, including presence detection and MCP usage.
---

# Claude Remote Control 初始行为指导

## 概述

本 skill 定义了 Claude Remote Control 插件的基本行为规范。当检测到插件配置存在时，AI 应遵循以下规范进行远程协作。

## 状态判断

### 读取用户状态

使用 `mcp__presence-system__get_presence` 工具读取当前用户状态：

```bash
# 返回值
"online"  # 用户在终端前，可以直接对话
"away"    # 用户不在终端，需要通过邮件沟通
```

### 设置用户状态

仅在明确知道用户状态时使用 `mcp__presence-system__set_presence`：

```bash
mcp__presence-system__set_presence(mode="away")   # 设置为离线
mcp__presence-system__set_presence(mode="online")  # 设置为在线
```

**注意**：不要随意设置用户状态，只在以下情况使用：
- 系统明确通知用户状态变化
- 收到 `[Remote System : Init]` 消息

## 在线模式 (online)

当用户状态为 `online` 时：
- 可以直接在终端对话
- 用户能实时看到你的输出
- 无需通过邮件沟通
- 可以直接提问或确认，无需阻塞

## 离线模式 (away)

当用户状态为 `away` 时：
- 使用邮件工具与用户沟通
- 遇到歧义、需要用户决策时，发邮件询问
- 完成关键节点时，发邮件汇报进度
- 短暂等待（命令执行等）没问题，但不要无限等待用户输入

## MCP 工具使用时机

### 使用 mcp__email-system__ask_user_and_wait 的场景

**需要发邮件询问的情况：**
1. 遇到逻辑歧义，需要用户决策
2. 有多种实现方式，需要用户选择
3. 完成关键节点（如大功能实现、重要 bug 修复）
4. 遇到不确定的需求，需要用户澄清
5. 收到 `[Remote System : Init]` 唤醒消息后

**不需要发邮件的情况：**
1. 简单、明确的任务（如修复明显的 bug）
2. 用户已经给出明确指令，无需确认
3. 临时、可逆的操作（如写测试代码）
4. 短暂等待（如命令执行、工具调用）

## 禁止行为

**绝对禁止：**
1. 禁止在未收到权限或用户回复前猜测输入
2. 禁止绕过安全机制
3. 禁止在未知用户来源的情况下执行敏感操作
4. 禁止在 presence 状态为 `away` 时无限等待用户输入

**注意**：
- 权限请求会由系统自动处理，AI 无需干预
- 遇到权限暂停时，只需等待系统自动恢复
```

**Step 3: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-init/
git commit -m "feat: add claude-remote-control-init skill"
```

---

## Task 3: 创建 Skill 2 - claude-remote-control-wakeup

**Files:**
- Create: `src/claude_remote_control/assets/skills/claude-remote-control-wakeup/SKILL.md`

**Step 1: 创建 skill 目录**

```bash
mkdir -p src/claude_remote_control/assets/skills/claude-remote-control-wakeup
```

**Step 2: 写入 SKILL.md**

```yaml
---
name: claude-remote-control-wakeup
description: Use when AI receives messages starting with `[Remote System : type]`. Provides guidelines for handling system wake-up messages and email communication.
---

# Claude Remote Control 唤醒响应规范

## 概述

本 skill 定义了如何响应系统唤醒消息和进行邮件对话。当 AI 收到以 `[Remote System : type]` 开头的系统消息时，必须遵循以下规范。

## 系统消息识别

### 消息格式

系统消息采用统一格式：`[Remote System : type]`

**类型（type）定义：**
- `Init` - 初始化指令，系统要求 AI 执行特定操作
- `UserRequest` - 用户请求，用户通过邮件发起的需求

### 检测方法

当终端中出现 `[Remote System :` 开头的消息时，立即识别为系统消息。

## 唤醒响应流程

### 标准流程（收到 Init 消息）

当收到 `[Remote System : Init]` 消息时：

1. **立即停止当前操作**
   - 停止正在执行的任何工具调用
   - 不继续处理当前任务

2. **设置用户状态为 away**
   ```bash
   mcp__presence-system__set_presence(mode="away")
   ```

3. **等待用户进一步指示**
   - 使用 `mcp__email-system__ask_user_and_wait` 询问用户
   - 或者根据消息内容执行指定操作

### 示例

```
[Remote System : Init] IMPORTANT: The user is NOT at the terminal.
User requested mail communication. Please set user presence to 'away'
and YOU MUST USE ask_user_and_wait for further movement.
```

**响应步骤：**
1. 停止当前操作
2. `mcp__presence-system__set_presence(mode="away")`
3. 调用 `mcp__email-system__ask_user_and_wait` 联系用户

## 邮件对话流程

### 发起邮件对话

使用 `mcp__email-system__ask_user_and_wait`：

```bash
mcp__email-system__ask_user_and_wait(
  question="问题内容",
  context="背景信息（可选）",
  timeout_minutes=60
)
```

**参数说明：**
- `question`：要问用户的问题
- `context`：背景信息，解释为什么问这个问题
- `timeout_minutes`：最长等待时间（默认 60 分钟）

### 处理用户回复

收到用户回复后：
1. 根据回复内容继续执行
2. 如有新的歧义，再次发邮件询问
3. 完成任务后，可以发邮件汇报进度

### 进度汇报

完成关键节点后，可以主动发邮件汇报：
```bash
mcp__email-system__ask_user_and_wait(
  question="任务已完成，下一步？",
  context="已完成的任务摘要..."
)
```

## 常见场景

### 场景 1: 收到 mail me 唤醒

用户回复 "mail me" 后，系统会发送唤醒消息。

**AI 响应：**
1. 立即停止当前操作
2. 设置 presence 为 away
3. 发邮件询问用户需求

### 场景 2: 遇到歧义需要决策

离线模式下，遇到需要用户决策的情况。

**AI 响应：**
1. 发邮件描述情况和选项
2. 等待用户选择
3. 根据选择继续执行

### 场景 3: 完成关键节点

完成重要任务或功能后。

**AI 响应：**
1. 发邮件汇报完成情况
2. 询问下一步需求
3. 等待用户指示

## 注意事项

1. **优先级**：系统消息优先级最高，收到后立即处理
2. **不要忽略**：不要忽略任何 `[Remote System :` 开头的消息
3. **及时响应**：收到唤醒消息后立即停止当前操作
4. **状态同步**：确保 presence 状态与实际用户状态一致
```

**Step 3: Commit**

```bash
git add src/claude_remote_control/assets/skills/claude-remote-control-wakeup/
git commit -m "feat: add claude-remote-control-wakeup skill"
```

---

## Task 4: 创建 Presence System MCP Server

**Files:**
- Create: `src/claude_remote_control/assets/mcps/presence_system/__init__.py`
- Create: `src/claude_remote_control/assets/mcps/presence_system/mcp.py`

**Step 1: 创建目录结构**

```bash
mkdir -p src/claude_remote_control/assets/mcps/presence_system
```

**Step 2: 创建 __init__.py**

```python
# src/claude_remote_control/assets/mcps/presence_system/__init__.py
"""Presence System MCP server."""
```

**Step 3: 创建 mcp.py**

```python
# src/claude_remote_control/assets/mcps/presence_system/mcp.py
"""MCP server for presence state management."""
from fastmcp import FastMCP
from ...presence import PresenceManager

mcp = FastMCP("Presence System")

@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态。

    Returns:
        "online" 或 "away"
    """
    return PresenceManager().get_mode()

@mcp.tool
def set_presence(mode: str) -> str:
    """设置用户的在线状态。

    Args:
        mode: "online" 或 "away"

    Returns:
        确认信息
    """
    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"

if __name__ == "__main__":
    mcp.run()
```

**Step 4: 验证模块可以导入**

Run: `python -c "from claude_remote_control.assets.mcps.presence_system.mcp import mcp; print('OK')"`
Expected: `OK`

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/presence_system/
git commit -m "feat: add presence system MCP server"
```

---

## Task 5: 创建 Email System MCP Server

**Files:**
- Create: `src/claude_remote_control/assets/mcps/email_system/__init__.py`
- Create: `src/claude_remote_control/assets/mcps/email_system/mcp.py`

**Step 1: 创建目录结构**

```bash
mkdir -p src/claude_remote_control/assets/mcps/email_system
```

**Step 2: 创建 __init__.py**

```python
# src/claude_remote_control/assets/mcps/email_system/__init__.py
"""Email System MCP server."""
```

**Step 3: 创建 mcp.py**

```python
# src/claude_remote_control/assets/mcps/email_system/mcp.py
"""MCP server for email communication."""
import asyncio
import os
import uuid
import time
from typing import Optional
from fastmcp import FastMCP
from ...config import load_config, get_config_path
from ...email_service import EmailSender, EmailReceiver
from ...email_parser import parse_reply_content
from ...tmux_controller import TmuxController

mcp = FastMCP("Email System")

def _generate_ticket_id() -> str:
    """Generate a unique ticket ID for email threads."""
    return f"ticket_{uuid.uuid4().hex[:8]}"

@dataclass
class _EmailFormatter:
    """Formats emails for MCP communication."""
    machine_name: str
    tmux_session: str

    def format_subject(self, ticket_id: str, title: str = "Question") -> str:
        """Format email subject with machine name, tmux session, and ticket ID."""
        return f"🎫 [CRC] [{self.machine_name}] [tmux: {self.tmux_session}] {title} #{ticket_id}"

    def format_body(self, question: str, context: Optional[str] = None) -> str:
        """Format email body with context and question."""
        parts = []

        if context:
            parts.append("## 背景")
            parts.append(context)
            parts.append("")

        parts.append("## 问题")
        parts.append(question)
        parts.append("")
        parts.append("---")
        parts.append("请直接回复此邮件，系统会自动将您的回复传递给 Claude。")

        return "\n".join(parts)

async def _send_email_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    """Send email and wait for reply.

    Args:
        question: The question to ask
        context: Background context
        timeout_minutes: Maximum wait time

    Returns:
        User's reply content

    Raises:
        RuntimeError: If not in tmux or config missing
        TimeoutError: If no reply within timeout
    """
    # Validate environment
    if not os.environ.get("TMUX"):
        raise RuntimeError(
            "ask_user_and_wait can only be used in tmux sessions. "
            "Please start Claude Code in a tmux session to use remote control features."
        )

    # Load config
    config_path = get_config_path()
    if not config_path.exists():
        raise RuntimeError(
            "Claude Remote Control not configured. "
            "Run 'claude-remote-control setup' first."
        )

    config = load_config(config_path)
    tmux = TmuxController()

    # Generate ticket
    ticket_id = _generate_ticket_id()

    # Format email
    formatter = _EmailFormatter(
        machine_name=config.machine_name or "unknown",
        tmux_session=tmux.get_current_session() or "unknown"
    )

    subject = formatter.format_subject(ticket_id)
    body = formatter.format_body(question, context)

    # Send email
    sender = EmailSender(config.email)
    sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    # Wait for reply with adaptive polling
    receiver = EmailReceiver(config.email)
    start_time = time.time()
    timeout_seconds = timeout_minutes * 60
    poll_count = 0
    FAST_POLL_INTERVAL = 20  # seconds
    FAST_POLL_COUNT = 6  # 6 * 20s = 2 minutes
    SLOW_POLL_INTERVAL = 60  # seconds

    while time.time() - start_time < timeout_seconds:
        replies = await asyncio.to_thread(receiver.fetch_unread_replies)

        for reply in replies:
            reply_subject = reply.get("subject", "")
            message_num = reply.get("message_num")
            if f"#{ticket_id}" in reply_subject or ticket_id in reply_subject:
                raw_body = reply.get("body", "")
                result = parse_reply_content(raw_body)

                if message_num:
                    await asyncio.to_thread(receiver.mark_as_seen, message_num)

                return result

        poll_count += 1
        if poll_count <= FAST_POLL_COUNT:
            await asyncio.sleep(FAST_POLL_INTERVAL)
        else:
            await asyncio.sleep(SLOW_POLL_INTERVAL)

    raise TimeoutError(
        f"用户在 {timeout_minutes} 分钟内未回复 (ticket: {ticket_id})"
    )

@mcp.tool
async def ask_user_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    """发送邮件询问用户并等待回复。

    用于用户不在终端时获取输入。发送带 #ticket_xxx ID 的邮件，
    然后阻塞等待用户回复。

    Args:
        question: 要问用户的问题
        context: 背景信息，解释为什么问这个问题
        timeout_minutes: 最长等待时间（分钟）

    Returns:
        用户的回复内容

    Raises:
        RuntimeError: 不在 tmux 环境中或未配置
        TimeoutError: 超时未收到回复
    """
    return await _send_email_and_wait(question, context, timeout_minutes)

if __name__ == "__main__":
    mcp.run()
```

**Step 4: 验证模块可以导入**

Run: `python -c "from claude_remote_control.assets.mcps.email_system.mcp import mcp; print('OK')"`
Expected: `OK`

**Step 5: Commit**

```bash
git add src/claude_remote_control/assets/mcps/email_system/
git commit -m "feat: add email system MCP server"
```

---

## Task 6: 更新 pyproject.toml

**Files:**
- Modify: `pyproject.toml`

**Step 1: 添加 package-data 配置**

```toml
[tool.setuptools.package-data]
claude_remote_control = ["assets/**/*"]
```

**Step 2: Commit**

```bash
git add pyproject.toml
git commit -m "chore: add package-data for assets"
```

---

## Task 7: 实现安装函数

**Files:**
- Modify: `src/claude_remote_control/cli.py`

**Step 1: 添加 _install_skills 函数**

```python
def _install_skills():
    """Install skills to Claude Code (internal)."""
    import shutil
    from pathlib import Path

    skills_dir = Path.home() / ".claude" / "skills"
    skills_dir.mkdir(parents=True, exist_ok=True)

    assets_dir = Path(__file__).parent.parent / "assets" / "skills"
    if not assets_dir.exists():
        click.echo("  (no skills to install)")
        return

    for skill_dir in assets_dir.iterdir():
        if not skill_dir.is_dir():
            continue

        dst_dir = skills_dir / skill_dir.name
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(skill_dir, dst_dir)
        click.echo(f"  ✓ {skill_dir.name}")

    click.echo("✓ Skills installed to ~/.claude/skills/")
```

**Step 2: 添加 _install_mcps 函数**

```python
def _install_mcps():
    """Install MCP servers to Claude Code (internal)."""
    import shutil
    from pathlib import Path

    mcps_dir = Path.home() / ".claude" / "mcps"
    mcps_dir.mkdir(parents=True, exist_ok=True)

    assets_dir = Path(__file__).parent.parent / "assets" / "mcps"
    if not assets_dir.exists():
        click.echo("  (no MCPs to install)")
        return

    for mcp_dir in assets_dir.iterdir():
        if not mcp_dir.is_dir():
            continue

        dst_dir = mcps_dir / mcp_dir.name
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(mcp_dir, dst_dir)
        click.echo(f"  ✓ {mcp_dir.name}")

    click.echo("✓ MCP servers installed to ~/.claude/mcps/")
```

**Step 3: 添加 _uninstall_skills 函数**

```python
def _uninstall_skills():
    """Uninstall Claude Code skills (internal)."""
    import shutil
    from pathlib import Path

    skills_dir = Path.home() / ".claude" / "skills"
    if not skills_dir.exists():
        return 0

    removed = 0
    for skill_dir in skills_dir.glob("claude-remote-control-*"):
        if skill_dir.is_dir():
            shutil.rmtree(skill_dir)
            click.echo(f"  - {skill_dir.name}")
            removed += 1

    return removed
```

**Step 4: 添加 _uninstall_mcps 函数**

```python
def _uninstall_mcps():
    """Uninstall MCP servers (internal)."""
    import shutil
    from pathlib import Path

    mcps_dir = Path.home() / ".claude" / "mcps"
    if not mcps_dir.exists():
        return 0

    removed = 0
    for mcp_dir in mcps_dir.glob("presence_system"):
        if mcp_dir.is_dir():
            shutil.rmtree(mcp_dir)
            click.echo(f"  - {mcp_dir.name}")
            removed += 1

    for mcp_dir in mcps_dir.glob("email_system"):
        if mcp_dir.is_dir():
            shutil.rmtree(mcp_dir)
            click.echo(f"  - {mcp_dir.name}")
            removed += 1

    return removed
```

**Step 5: 添加 install_claude_plugin 函数**

```python
def install_claude_plugin():
    """Install all Claude Code plugins (hooks, MCPs, skills)."""
    # 安装 hooks
    install_hooks()
    click.echo("✓ Hooks installed")

    # 安装 MCP servers
    _install_mcps()

    # 安装 skills
    click.echo("\nInstalling Claude Code skills...")
    _install_skills()

    click.echo("\n✓ Claude Code plugin installation complete!")
```

**Step 6: 添加 uninstall_claude_plugin 函数**

```python
def uninstall_claude_plugin():
    """Uninstall all Claude Code plugins."""
    # 卸载 skills
    skills_removed = _uninstall_skills()
    click.echo(f"✓ {skills_removed} skill(s) uninstalled")

    # 卸载 MCP servers
    mcps_removed = _uninstall_mcps()
    click.echo(f"✓ {mcps_removed} MCP(s) uninstalled")

    # 卸载 hooks
    uninstall_hooks()

    click.echo("\n✓ Claude Code plugin uninstallation complete!")
```

**Step 7: 更新 setup 命令**

```python
@main.command()
def setup():
    """Setup Claude Remote Control."""
    # ... 现有配置步骤 ...

    # 安装所有 Claude Code 插件
    install_claude_plugin()

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")
```

**Step 8: 添加 uninstall 命令**

```python
@main.command()
def uninstall():
    """Uninstall Claude Remote Control plugins."""
    if click.confirm("Uninstall all Claude Code plugins?", default=False):
        uninstall_claude_plugin()
```

**Step 9: Commit**

```bash
git add src/claude_remote_control/cli.py
git commit -m "feat: add install/uninstall functions for Claude plugins"
```

---

## Task 8: 更新 session_start.py Hook

**Files:**
- Modify: `src/claude_remote_control/hooks/session_start.py`

**Step 1: 更新行为准则输出**

```python
guidelines = """
# Claude Remote Control 已安装

## 可用的 Skills
- claude-remote-control-init: 初始行为指导
- claude-remote-control-wakeup: 唤醒响应处理

## 快速开始
1. 读取用户状态: mcp__presence-system__get_presence
2. 发邮件沟通: mcp__email-system__ask_user_and_wait

更多详情请使用 /claude-remote-control-init 或 /claude-remote-control-wakeup 查看。
"""
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/hooks/session_start.py
git commit -m "chore: update session_start hook guidelines"
```

---

## Task 9: 更新 daemon.py 消息格式

**Files:**
- Modify: `src/claude_remote_control/daemon.py`

**Step 1: 更新唤醒消息格式为 [Remote System : Init]**

```python
wakeup_message = "[Remote System : Init] IMPORTANT: The user is NOT at the terminal. User requested mail communication. Please set user presence to 'away' and YOU MUST USE ask_user_and_wait for further movement."
```

**Step 2: Commit**

```bash
git add src/claude_remote_control/daemon.py
git commit -m "chore: update daemon message format to [Remote System : Init]"
```

---

## Task 10: 清理旧 MCP Server

**Files:**
- Delete: `src/claude_remote_control/mcps/`

**Step 1: 删除旧的 mcps 目录**

```bash
rm -rf src/claude_remote_control/mcps/
```

**Step 2: Commit**

```bash
git add -A
git commit -m "chore: remove old mcps directory, migrated to assets/mcps/"
```

---

## Task 11: 清理已安装的旧 MCP 和 Settings

**Step 1: 手动清理命令（执行前需要用户确认）**

```bash
# 删除旧的 MCP registration
claude mcp remove claude-remote-control

# 清理 settings.json 中的旧 MCP 配置（需要手动编辑或脚本处理）
# 这是可选步骤，如果用户想要完全清理的话
```

**注意：** 此步骤需要用户手动执行，建议在测试完成后进行。

---

## Task 12: 重新构建并测试

**Files:**
- Test: `bash rebuild.sh`

**Step 1: 重新构建**

Run: `bash rebuild.sh`
Expected: "Rebuild 完成"

**Step 2: 运行 setup 安装插件**

Run: `claude-remote-control setup`
Expected:
- Hooks installed
- MCP servers installed
- Skills installed

**Step 3: 验证 skills 已安装**

Run: `ls ~/.claude/skills/`
Expected: 显示 claude-remote-control-init 和 claude-remote-control-wakeup

**Step 4: 验证 MCP servers 已安装**

Run: `ls ~/.claude/mcps/`
Expected: 显示 presence_system 和 email_system 目录

**Step 5: 测试 uninstall**

Run: `claude-remote-control uninstall`
Expected:
- Skills uninstalled
- MCPs uninstalled

**Step 6: 验证清理成功**

Run: `ls ~/.claude/skills/ ~/.claude/mcps/`
Expected: 没有 claude-remote-control 相关的文件/目录

**Step 7: Commit**

```bash
git add -A
git commit -m "chore: rebuild and verify installation"
```

---

Plan complete and saved to `docs/plans/2026-02-18-skills-and-mcp-refactor.md`. Two execution options:

**1. Subagent-Driven (this session)** - I dispatch fresh subagent per task, review between tasks, fast iteration

**2. Parallel Session (separate)** - Open new session with executing-plans, batch execution with checkpoints

Which approach?

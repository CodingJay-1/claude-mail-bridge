# Claude Remote Control Skills 设计方案

日期：2026-02-18
状态：设计进行中

## 设计目标

为 Claude Remote Control 插件创建规范 AI 行为的 skills，确保 AI 在远程协作场景下行为稳定可靠。

## 背景

当前 session_start hook 在启动时输出行为准则，但 AI 不一定一直遵守。需要通过 skills 提供更持久、更明确的规范。

## 设计方案：Hook 提示 + 多个 Skills

### Hook 提示

session_start hook 输出：
```
Claude Remote Control 已安装，以下 skills 可用：
- claude-remote-control-init: 初始行为指导（状态判断、MCP 使用时机）
- claude-remote-control-wakeup: 唤醒响应处理

使用 /<skill-name> 或相关场景自动触发
```

## Skills 设计

### Skill 1: claude-remote-control-init

**用途**：初始行为指导，定义远程协作的基础规范

**内容规划**：
1. 状态判断
   - 如何读取 `~/.claude-remote-control/presence.json`
   - `online` vs `away` 的含义
2. MCP 使用时机（基础规范）
   - 什么时候需要调用邮件工具
   - 什么时候不需要
3. 基本行为准则
   - 在线模式行为
   - 离线模式行为
4. 禁止行为
   - 禁止猜测用户输入
   - 禁止绕过安全机制

**触发方式**：
- 检测到配置文件存在时自动激活
- session_start hook 提示使用

### Skill 2: claude-remote-control-wakeup

**用途**：唤醒响应处理，处理系统消息和邮件对话

**内容规划**：
1. 系统消息检测
   - 识别 `[Remote System : type]` 格式的消息
   - type 包括：`Init`（指令）、`UserRequest`（请求）等
2. 唤醒后的处理步骤
   - 收到唤醒消息后的标准流程
   - 如何设置 presence 状态
3. MCP 使用规范（在唤醒场景中）
   - 唤醒后如何使用 `ask_user_and_wait`
   - 邮件对话的完整流程
4. 邮件对话流程
   - 发邮件的时机
   - 如何处理用户回复
   - 如何汇报进度

**触发方式**：
- AI 看到 `[Remote System : ...]` 开头的系统消息时激活
- AI 主动调用邮件相关工具时激活

## 消息前缀规范

**统一格式**：`[Remote System : type]`

**类型（type）**：
- `Init`：系统指令
- `UserRequest`：用户请求

## MCP 工具分离计划

### 当前结构
```
文件: src/claude_remote_control/mcps/remote_control.py
Server 名: "Claude Remote Control"
工具:
  - mcp__claude-remote-control__get_presence
  - mcp__claude-remote-control__set_presence
  - mcp__claude-remote-control__ask_user_and_wait
```

### 计划分离为两个独立的 MCP Server（移至 assets/mcps/）

**新的文件架构：**
```
src/claude_remote_control/
  assets/
    skills/      → 安装到 ~/.claude/skills/
      claude-remote-control-init/
        SKILL.md
      claude-remote-control-wakeup/
        SKILL.md
    mcps/        → 安装到 ~/.claude/mcps/
      presence_system/
        __init__.py
        mcp.py
      email_system/
        __init__.py
        mcp.py
```

**删除：** `src/claude_remote_control/mcps/` 目录

**1. 远程控制系统 Server（Presence System）**
- 文件：`src/claude_remote_control/assets/mcps/presence_system/mcp.py`
- Server 名：`FastMCP("Presence System")`
- 职责：状态管理
- 工具：
  - `mcp__presence-system__get_presence`
  - `mcp__presence-system__set_presence`

**2. 邮件系统 Server（Email System）**
- 文件：`src/claude_remote_control/assets/mcps/email_system/mcp.py`
- Server 名：`FastMCP("Email System")`
- 职责：邮件通信
- 工具：
  - `mcp__email-system__ask_user_and_wait`
  - （未来可能添加其他邮件相关工具）

**分离原因**：
- 职责更清晰
- 邮件系统可以独立演进
- 状态管理和邮件通信解耦
- 可以独立安装/卸载

### 实现细节

**presence_system.py 结构**：
```python
# src/claude_remote_control/mcps/presence_system.py
"""MCP server for presence state management."""
from fastmcp import FastMCP
from ..presence import PresenceManager

mcp = FastMCP("Presence System")

@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态。"""
    return PresenceManager().get_mode()

@mcp.tool
def set_presence(mode: str) -> str:
    """设置用户的在线状态。"""
    PresenceManager().set_mode(mode)
    return f"presence set to {mode}"

if __name__ == "__main__":
    mcp.run()
```

**email_system.py 结构**：
```python
# src/claude_remote_control/mcps/email_system.py
"""MCP server for email communication."""
import asyncio
import os
import uuid
import time
from typing import Optional
from fastmcp import FastMCP
from ..config import load_config, get_config_path
from ..email_service import EmailSender, EmailReceiver
from ..email_parser import parse_reply_content
from ..tmux_controller import TmuxController

mcp = FastMCP("Email System")

# ... _generate_ticket_id, _EmailFormatter, _send_email_and_wait ...

@mcp.tool
async def ask_user_and_wait(
    question: str,
    context: Optional[str] = None,
    timeout_minutes: int = 60
) -> str:
    """发送邮件询问用户并等待回复。"""
    return await _send_email_and_wait(question, context, timeout_minutes)

if __name__ == "__main__":
    mcp.run()
```

**setup 命令更新**：
需要修改 `src/claude_remote_control/cli.py` 中的 `_install_mcp_server` 函数，改为安装两个 server：

```python
def _install_mcp_servers():
    """Install MCP servers to Claude Code (internal)."""
    import subprocess

    # Install presence system
    result = subprocess.run([
        "claude", "mcp", "add", "--scope", "user", "presence-system",
        "--", "python", "-m", "claude_remote_control.mcps.presence_system",
    ], capture_output=True, text=True)

    if result.returncode != 0:
        click.echo(f"Warning: Presence System MCP installation failed: {result.stderr}")
    else:
        click.echo("✓ Presence System MCP installed")

    # Install email system
    result = subprocess.run([
        "claude", "mcp", "add", "--scope", "user", "email-system",
        "--", "python", "-m", "claude_remote_control.mcps.email_system",
    ], capture_output=True, text=True)

    if result.returncode != 0:
        click.echo(f"Warning: Email System MCP installation failed: {result.stderr}")
    else:
        click.echo("✓ Email System MCP installed")
```

**向后兼容**：
- 保留 `remote_control.py` 作为兼容层，逐步迁移
- 或者在新版本中移除，要求用户重新 setup

## 待设计细节

- [x] Skill 1 (init) 的内容规划
- [x] Skill 2 (wakeup) 的内容规划
- [x] MCP 工具分离的具体实现方案
- [x] Skill 1 (init) 的详细内容
- [x] Skill 2 (wakeup) 的详细内容
- [x] 消息前缀的完整 type 定义
- [ ] skills 的文件位置和安装方式

---

## 消息前缀完整定义

### 格式规范

统一格式：`[Remote System : type]`

### 类型定义

| Type | 中文名称 | 用途 | 示例 |
|-------|---------|------|------|
| `Init` | 初始化指令 | 系统要求 AI 执行初始化操作 | `[Remote System : Init] IMPORTANT: User requested mail communication...` |
| `UserRequest` | 用户请求 | 用户通过邮件发起的需求 | `[Remote System : UserRequest] User asks to refactor module X...` |

### 使用规则

1. **系统消息**：所有通过 tmux 注入的消息必须使用此前缀
2. **AI 识别**：AI 检测到此格式时，立即识别为系统消息
3. **响应优先级**：系统消息优先级最高，收到后立即处理

---

## Skills 和 MCPs 的文件位置和安装方式

### 文件架构

**包内 assets 目录**：
```
src/claude_remote_control/
  assets/
    skills/      → 安装到 ~/.claude/skills/
      claude-remote-control-init/
        SKILL.md
      claude-remote-control-wakeup/
        SKILL.md
    mcps/        → 安装到 ~/.claude/mcps/
      presence_system/
        __init__.py
        mcp.py
      email_system/
        __init__.py
        mcp.py
```

**全局安装目标**：
```
~/.claude/
  skills/
    claude-remote-control-init/SKILL.md
    claude-remote-control-wakeup/SKILL.md
  mcps/
    presence_system.py
    email_system.py
```

**删除：** `src/claude_remote_control/mcps/` 目录（移至 assets/mcps/ 后）

### pyproject.toml 配置

添加 package-data 配置以打包 assets：
```toml
[tool.setuptools.package-data]
claude_remote_control = ["assets/**/*"]
```

### 安装函数（与 install_hooks、_install_mcp_server 类似）

```python
def _install_skills():
    """Install skills to Claude Code (internal)."""
    import shutil
    from pathlib import Path

    # 目标目录
    skills_dir = Path.home() / ".claude" / "skills"
    skills_dir.mkdir(parents=True, exist_ok=True)

    # 源目录（包内 assets/skills）
    assets_dir = Path(__file__).parent.parent / "assets" / "skills"
    if not assets_dir.exists():
        click.echo("  (no skills to install)")
        return

    # 复制所有 skills
    for skill_dir in assets_dir.iterdir():
        if not skill_dir.is_dir():
            continue

        dst_dir = skills_dir / skill_dir.name
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(skill_dir, dst_dir)
        click.echo(f"  ✓ {skill_dir.name}")

    click.echo("✓ Skills installed to ~/.claude/skills/")

def _install_mcps():
    """Install MCP servers to Claude Code (internal)."""
    import shutil
    from pathlib import Path

    # 目标目录
    mcps_dir = Path.home() / ".claude" / "mcps"
    mcps_dir.mkdir(parents=True, exist_ok=True)

    # 源目录（包内 assets/mcps）
    assets_dir = Path(__file__).parent.parent / "assets" / "mcps"
    if not assets_dir.exists():
        click.echo("  (no MCPs to install)")
        return

    # 复制所有 MCP server 目录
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

### 卸载函数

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

### install_claude_plugin 函数

将所有安装步骤打包：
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

### uninstall_claude_plugin 函数

删除所有安装和配置：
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

    # 删除配置文件（可选）
    # config_path = get_config_path()
    # if config_path.exists():
    #     config_path.unlink()
    #     click.echo("✓ Configuration removed")

    click.echo("\n✓ Claude Code plugin uninstallation complete!")
```

### CLI 命令更新

```python
@main.command()
def setup():
    """Setup Claude Remote Control."""
    # ... 现有配置步骤 ...

    # 安装所有 Claude Code 插件
    install_claude_plugin()

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")

@main.command()
def uninstall():
    """Uninstall Claude Remote Control plugins."""
    if click.confirm("Uninstall all Claude Code plugins?", default=False):
        uninstall_claude_plugin()
```

### Hook 提示更新

更新 `session_start.py` 输出：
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

---

## 待设计细节

- [x] Skill 1 (init) 的内容规划
- [x] Skill 2 (wakeup) 的内容规划
- [x] MCP 工具分离的具体实现方案
- [x] Skill 1 (init) 的详细内容
- [x] Skill 2 (wakeup) 的详细内容
- [x] 消息前缀的完整 type 定义
- [x] skills 的文件位置和安装方式

---

## 实现步骤

### Step 1: 创建 skills 目录和文件

**创建目录结构：**
```bash
mkdir -p src/claude_remote_control/assets/skills/claude-remote-control-init
mkdir -p src/claude_remote_control/assets/skills/claude-remote-control-wakeup
```

**创建 skill 文件：**
- `src/claude_remote_control/assets/skills/claude-remote-control-init/SKILL.md`
- `src/claude_remote_control/assets/skills/claude-remote-control-wakeup/SKILL.md`

### Step 2: 更新 pyproject.toml

添加 package-data 配置：
```toml
[tool.setuptools.package-data]
claude_remote_control = ["assets/**/*"]
```

### Step 3: 更新 cli.py

添加 skills 安装函数和命令：
- `_install_skills()` - 安装 skills
- 在 `setup` 命令中调用
- 添加 `uninstall-skills` 命令

### Step 4: 创建 MCP server 文件（移至 assets/mcps/）

```
src/claude_remote_control/assets/mcps/
  presence_system/
    __init__.py
    mcp.py
  email_system/
    __init__.py
    mcp.py
```

### Step 5: 更新 setup 命令

- 添加 `_install_mcps()` 函数，安装 MCP servers
- 添加 skills 安装调用
- 整合为 `install_claude_plugin()`

### Step 6: 更新 session_start.py

修改输出提示：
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

### Step 7: 更新 daemon.py

修改唤醒消息格式：
```python
wakeup_message = "[Remote System : Init] IMPORTANT: The user is NOT at the terminal. User requested mail communication. Please set user presence to 'away' and YOU MUST USE ask_user_and_wait for further movement."
```

---

## 验证清单

- [ ] Skills 文件创建完成 (assets/skills/)
- [ ] MCP servers 创建完成 (assets/mcps/)
- [ ] pyproject.toml 配置更新
- [ ] CLI 添加 skills/mcps 安装/卸载功能
- [ ] setup 命令更新为 install_claude_plugin()
- [ ] uninstall 命令更新为 uninstall_claude_plugin()
- [ ] session_start hook 更新
- [ ] daemon 消息格式更新 (Init, UserRequest)
- [ ] 删除外层 mcps/ 目录
- [ ] 重新构建并测试安装

---

## Skill 2: claude-remote-control-wakeup 详细内容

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
- `Init` - 系统指令，需要 AI 执行特定操作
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

---

## Skill 1: claude-remote-control-init 详细内容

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


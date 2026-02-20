# MCP 自动安装功能设计文档

> 基于 brainstorming 会议整理，2026-02-15

## 1. 目标

在 `claude-remote-control setup` 时自动安装 MCP server 到 Claude Code，使 Claude 能够调用 `ask_user_and_wait` 工具进行邮件沟通。

## 2. 目录结构

```
src/claude_remote_control/
├── hooks/                  # 现有 - Claude Code hooks
│   ├── __init__.py
│   ├── install.py
│   ├── session_start.py
│   ├── stop.py
│   └── permission_request.py
├── mcps/                   # 新增 - MCP servers
│   ├── __init__.py
│   └── remote_control.py   # FastMCP 实现，包含多个 tools
├── cli.py                  # 修改 - 添加 MCP 安装逻辑
├── mcp_server.py           # 现有 - 保留，提供核心逻辑
└── ...
```

## 3. FastMCP 实现

**文件**: `src/claude_remote_control/mcps/remote_control.py`

```python
# mcps/remote_control.py
import os
from fastmcp import FastMCP
from typing import Optional

mcp = FastMCP("Claude Remote Control")

@mcp.tool
def ask_user_and_wait(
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
        RuntimeError: 不在 tmux 环境中
        TimeoutError: 超时未收到回复
    """
    # 复用现有的 AskUserAndWaitTool 逻辑
    from ..mcp_server import AskUserAndWaitTool
    tool = AskUserAndWaitTool()
    return tool.execute(question, context, timeout_minutes)


@mcp.tool
def get_presence() -> str:
    """获取用户当前在线状态。

    Returns:
        "online" 或 "away"
    """
    from ..presence import PresenceManager
    return PresenceManager().get_mode()


if __name__ == "__main__":
    mcp.run()
```

**设计要点：**
- 复用现有的 `AskUserAndWaitTool` 逻辑，不重复实现
- 启动命令：`python -m claude_remote_control.mcps.remote_control`

## 4. CLI 修改

**文件**: `src/claude_remote_control/cli.py`

在 `setup` 命令中添加 MCP 安装：

```python
@main.command()
def setup():
    """Interactive setup for first-time use."""
    # ... 现有的配置流程 ...

    # 安装 hooks（现有）
    if click.confirm("\nInstall Claude Code hooks?", default=True):
        install_hooks()
        click.echo("✓ Hooks installed")

    # 安装 MCP server
    if click.confirm("\nInstall MCP server for Claude Code?", default=True):
        _install_mcp_server()

def _install_mcp_server():
    """Install MCP server to Claude Code (internal)."""
    import subprocess
    result = subprocess.run([
        "claude", "mcp", "add",
        "--scope", "user",
        "claude-remote-control",
        "--", "python", "-m", "claude_remote_control.mcps.remote_control"
    ], capture_output=True, text=True)

    if result.returncode != 0:
        click.echo(f"Warning: MCP installation failed: {result.stderr}")
    else:
        click.echo("✓ MCP server installed (scope: user)")
```

## 5. 依赖变更

**文件**: `pyproject.toml`

```toml
[project]
dependencies = [
    "click>=8.0",
    "fastmcp>=2.0.0",  # 新增
]
```

## 6. 测试计划

### 6.1 MCP 邮件测试命令

新增 `test-mcp` 命令用于测试 MCP 工具的邮件收发：

```bash
claude-remote-control test-mcp
```

**测试流程：**
1. 调用 `ask_user_and_wait` 发送带 `#ticket_xxx` 的邮件
2. 等待用户回复
3. 验证回复内容被正确解析（包括 QQ 邮箱的引用格式处理）
4. 验证 ticket ID 匹配逻辑正确
5. 返回结果

### 6.2 测试用例

| 测试项 | 预期结果 |
|--------|----------|
| 发送邮件 | 成功发送带 `#ticket_xxx` 的邮件 |
| 回复解析 | 正确解析回复内容（处理引用格式） |
| Ticket 匹配 | 回复邮件正确匹配到原 ticket |
| 超时处理 | 超时后正确抛出 TimeoutError |

### 6.3 集成验证流程

```bash
# 1. 安装
claude-remote-control setup

# 2. 验证 MCP 注册
claude mcp list  # 应看到 claude-remote-control

# 3. 邮件收发测试
claude-remote-control test-mcp

# 4. 在 Claude Code 中验证
/mcp  # 查看连接状态
```

## 7. 实现优先级

1. **P0 - 核心功能**
   - [ ] 创建 `mcps/` 目录和 `remote_control.py`
   - [ ] 添加 fastmcp 依赖
   - [ ] 修改 `setup` 命令添加 MCP 安装

2. **P1 - 测试**
   - [ ] 实现 `test-mcp` 命令
   - [ ] 验证完整流程

3. **P2 - 清理**
   - [ ] 删除旧的 `mcp_server.py`（逻辑已迁移）

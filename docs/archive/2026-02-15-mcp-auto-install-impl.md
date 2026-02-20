# MCP 自动安装功能实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在 setup 命令中自动安装 FastMCP server 到 Claude Code，使 Claude 能调用 ask_user_and_wait 工具。

**Architecture:** 创建 mcps/ 目录存放 FastMCP 实现，复用现有 mcp_server.py 的核心逻辑，在 setup 中调用 `claude mcp add` 命令注册 MCP server。

**Tech Stack:** Python, FastMCP, Click CLI

---

## Task 1: 添加 fastmcp 依赖

**Files:**
- Modify: `pyproject.toml:10-12`

**Step 1: 添加依赖**

```toml
dependencies = [
    "click>=8.0",
    "fastmcp>=2.0.0",
]
```

**Step 2: 安装依赖**

Run: `pip install -e .`
Expected: Successfully installed with fastmcp

**Step 3: 验证 fastmcp 安装**

Run: `python -c "import fastmcp; print(fastmcp.__version__)"`
Expected: 版本号输出（如 2.x.x）

**Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "chore: add fastmcp dependency"
```

---

## Task 2: 创建 mcps 目录结构

**Files:**
- Create: `src/claude_remote_control/mcps/__init__.py`

**Step 1: 创建目录和 __init__.py**

Run:
```bash
mkdir -p src/claude_remote_control/mcps
touch src/claude_remote_control/mcps/__init__.py
```

**Step 2: 写入 __init__.py 内容**

```python
# src/claude_remote_control/mcps/__init__.py
"""MCP servers for Claude Remote Control."""
```

**Step 3: Commit**

```bash
git add src/claude_remote_control/mcps/
git commit -m "feat: create mcps directory structure"
```

---

## Task 3: 创建 FastMCP server 实现

**Files:**
- Create: `src/claude_remote_control/mcps/remote_control.py`

**Step 1: 创建 remote_control.py**

```python
# src/claude_remote_control/mcps/remote_control.py
"""FastMCP server for Claude Remote Control."""
import os
from typing import Optional

from fastmcp import FastMCP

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
        RuntimeError: 不在 tmux 环境中或未配置
        TimeoutError: 超时未收到回复
    """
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

**Step 2: 验证模块可以导入**

Run: `python -c "from claude_remote_control.mcps.remote_control import mcp; print('OK')"`
Expected: `OK`

**Step 3: 验证 FastMCP server 可以启动（快速测试）**

Run: `timeout 2 python -m claude_remote_control.mcps.remote_control || true`
Expected: 无报错（可能超时退出，这是正常的）

**Step 4: Commit**

```bash
git add src/claude_remote_control/mcps/remote_control.py
git commit -m "feat: add FastMCP server with ask_user_and_wait and get_presence tools"
```

---

## Task 4: 添加 MCP 安装到 setup 命令

**Files:**
- Modify: `src/claude_remote_control/cli.py:116-121`

**Step 1: 在 cli.py 顶部添加 subprocess 导入（如果不存在）**

检查 `import subprocess` 是否存在，如不存在则添加。

**Step 2: 添加 _install_mcp_server 函数**

在 `install_hooks_cli` 函数之后添加：

```python
def _install_mcp_server():
    """Install MCP server to Claude Code (internal)."""
    import subprocess

    result = subprocess.run(
        [
            "claude",
            "mcp",
            "add",
            "--scope",
            "user",
            "claude-remote-control",
            "--",
            "python",
            "-m",
            "claude_remote_control.mcps.remote_control",
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        click.echo(f"Warning: MCP installation failed: {result.stderr}")
    else:
        click.echo("✓ MCP server installed (scope: user)")
        click.echo("  Run 'claude mcp list' to verify")
```

**Step 3: 修改 setup 命令，在 hooks 安装后添加 MCP 安装**

将原来的：
```python
    # Install hooks
    if click.confirm("\nInstall Claude Code hooks?", default=True):
        install_hooks()
        click.echo("Hooks installed successfully")

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")
```

改为：
```python
    # Install hooks
    if click.confirm("\nInstall Claude Code hooks?", default=True):
        install_hooks()
        click.echo("✓ Hooks installed")

    # Install MCP server
    if click.confirm("\nInstall MCP server for Claude Code?", default=True):
        _install_mcp_server()

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")
```

**Step 4: 验证 CLI 可以正常导入**

Run: `python -c "from claude_remote_control.cli import main; print('OK')"`
Expected: `OK`

**Step 5: Commit**

```bash
git add src/claude_remote_control/cli.py
git commit -m "feat: add MCP server installation to setup command"
```

---

## Task 5: 添加 test-mcp 命令

**Files:**
- Modify: `src/claude_remote_control/cli.py`（在 test_email 命令后添加）

**Step 1: 添加 test_mcp 命令**

在 `test_email` 命令后添加：

```python
@main.command()
@click.option("--timeout", "-t", default=300, help="Timeout in seconds to wait for reply")
def test_mcp(timeout: int):
    """Test MCP ask_user_and_wait tool with real email."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    from .mcp_server import AskUserAndWaitTool

    click.echo("Testing MCP ask_user_and_wait tool...")
    click.echo("=" * 50)

    tool = AskUserAndWaitTool()

    # Check environment
    if not tool.validate_environment():
        click.echo("Warning: Not running in tmux session.")
        click.echo("The tool will work but is designed for tmux environments.")

    click.echo(f"\nSending test email with #ticket_xxx ID...")
    click.echo(f"Timeout: {timeout} seconds")
    click.echo("")

    try:
        # Use a short timeout for testing
        result = tool.execute(
            question="这是一封 MCP 测试邮件。请回复任意内容完成测试。",
            context="测试 ask_user_and_wait 工具的邮件收发功能。",
            timeout_minutes=max(1, timeout // 60),
        )

        click.echo("\n✓ 收到回复!")
        click.echo("=" * 50)
        click.echo(f"回复内容:\n{result[:500]}")
        click.echo("=" * 50)
        click.echo("\n✓ MCP test passed!")

    except TimeoutError:
        click.echo(f"\n✗ 超时! 在 {timeout} 秒内未收到回复。")
        sys.exit(1)
    except RuntimeError as e:
        click.echo(f"\n✗ 错误: {e}")
        sys.exit(1)
```

**Step 2: 验证 CLI 可以正常导入**

Run: `python -c "from claude_remote_control.cli import test_mcp; print('OK')"`
Expected: `OK`

**Step 3: 验证命令在 help 中显示**

Run: `claude-remote-control --help | grep test-mcp`
Expected: 显示 `test-mcp` 命令

**Step 4: Commit**

```bash
git add src/claude_remote_control/cli.py
git commit -m "feat: add test-mcp command for testing ask_user_and_wait"
```

---

## Task 6: 重新构建并验证安装

**Step 1: 重新构建 wheel**

Run: `sh rebuild.sh`
Expected: 构建成功，显示 "Rebuild 完成"

**Step 2: 验证新模块可导入**

Run: `python -c "from claude_remote_control.mcps.remote_control import mcp, ask_user_and_wait, get_presence; print('All tools OK')"`
Expected: `All tools OK`

**Step 3: 验证 CLI 命令可用**

Run: `claude-remote-control --help`
Expected: 显示包括 `test-mcp` 在内的所有命令

**Step 4: Commit（如有变更）**

```bash
git status
# 如有变更则 commit
```

---

## Task 7: 集成测试 - MCP 注册

**Step 1: 检查当前 MCP 列表**

Run: `claude mcp list`
Expected: 显示当前 MCP 配置（可能为空或已有其他 server）

**Step 2: 手动运行 MCP 安装命令（模拟 setup）**

Run:
```bash
claude mcp add --scope user claude-remote-control -- python -m claude_remote_control.mcps.remote_control
```
Expected: 无报错

**Step 3: 验证 MCP 已注册**

Run: `claude mcp list`
Expected: 显示 `claude-remote-control` server

**Step 4: 清理测试（移除 MCP）**

Run: `claude mcp remove claude-remote-control`
Expected: 成功移除

**Step 5: Commit（如有变更）**

如有变更则 commit

---

## Task 8: 最终验证

**Step 1: 确认所有测试通过**

Run:
```bash
# 验证模块
python -c "from claude_remote_control.mcps.remote_control import mcp; print('✓ Module OK')"

# 验证 CLI
claude-remote-control --help | grep -E "(test-mcp|test-email)"

# 验证 FastMCP
python -c "import fastmcp; print('✓ FastMCP OK')"
```
Expected: 全部通过

**Step 2: 最终 commit（如有未提交的变更）**

```bash
git status
git add -A
git commit -m "feat: complete MCP auto-install feature"
```

---

## 完成后测试流程

用户需要手动执行：

```bash
# 1. 重新运行 setup 安装 MCP
claude-remote-control setup

# 2. 验证 MCP 注册
claude mcp list

# 3. 测试邮件收发（可选，需要真实邮箱）
claude-remote-control test-mcp
```

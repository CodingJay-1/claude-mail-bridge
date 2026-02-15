import json
import os
import subprocess
import sys
import time
import signal
import click
from pathlib import Path
from datetime import datetime

from .config import Config, EmailConfig, load_config, get_config_path
from .hooks.install import install_hooks
from .daemon import Daemon
from .logging_config import setup_root_logger
from .email_service import EmailSender, EmailReceiver


@click.group(invoke_without_command=True)
@click.version_option(version='0.1.0')
@click.pass_context
def main(ctx):
    """Claude Remote Control - Remote management for Claude Code."""
    if ctx.invoked_subcommand is None:
        # No subcommand, check if setup needed
        config_path = Path.home() / ".claude-remote-control" / "config.json"
        if not config_path.exists():
            ctx.invoke(setup)
        else:
            click.echo(ctx.get_help())


@main.command()
def setup():
    """Interactive setup for first-time use."""
    click.echo("Claude Remote Control Setup")
    click.echo("=" * 40)

    config_path = Path.home() / ".claude-remote-control" / "config.json"

    # Check if already configured
    if config_path.exists():
        if not click.confirm("Config already exists. Overwrite?"):
            return

    click.echo("\n[System Email] - Used by the program to send requests and receive replies")
    # Get system email settings
    system_email = click.prompt("System email address", type=str)

    click.echo("\nSelect email provider:")
    click.echo("1. QQ Mail (smtp.qq.com)")
    click.echo("2. Gmail (smtp.gmail.com)")
    click.echo("3. Custom")

    provider = click.prompt("Provider", type=int, default=1)

    if provider == 1:
        smtp_host = "smtp.qq.com"
        smtp_port = 465
        imap_host = "imap.qq.com"
        imap_port = 993
    elif provider == 2:
        smtp_host = "smtp.gmail.com"
        smtp_port = 465
        imap_host = "imap.gmail.com"
        imap_port = 993
    else:
        smtp_host = click.prompt("SMTP host", type=str)
        smtp_port = click.prompt("SMTP port", type=int, default=465)
        imap_host = click.prompt("IMAP host", type=str)
        imap_port = click.prompt("IMAP port", type=int, default=993)

    password = click.prompt("Authorization code / App password", type=str, hide_input=True)

    click.echo("\n[Receiver Email] - Your personal email to receive requests and send commands")
    receiver_email = click.prompt("Receiver email address", type=str)

    click.echo("\n[Machine Name] - A friendly name to identify this machine in email subjects")
    import socket
    default_name = socket.gethostname().split('.')[0]
    machine_name = click.prompt("Machine name", type=str, default=default_name)

    # Create config
    config = Config(
        email=EmailConfig(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            imap_host=imap_host,
            imap_port=imap_port,
            user=system_email,
            password=password
        ),
        receiver_email=receiver_email,
        machine_name=machine_name
    )

    # Save config
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, 'w') as f:
        json.dump({
            "email": {
                "smtp_host": config.email.smtp_host,
                "smtp_port": config.email.smtp_port,
                "imap_host": config.email.imap_host,
                "imap_port": config.email.imap_port,
                "user": config.email.user,
                "password": config.email.password
            },
            "receiver_email": config.receiver_email,
            "machine_name": config.machine_name,
            "poll_interval": config.poll_interval
        }, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)
    click.echo(f"\nConfig saved to {config_path} (permissions: 600)")

    # Install hooks
    if click.confirm("\nInstall Claude Code hooks?", default=True):
        install_hooks()
        click.echo("Hooks installed")

    # Install MCP server
    if click.confirm("\nInstall MCP server for Claude Code?", default=True):
        _install_mcp_server()

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")


@main.command(name='install-claude-plugin')
def install_claude_plugin():
    """Install Claude Code plugin (hooks + MCP).

    Run this after pip install to configure Claude Code integration.
    """
    click.echo("Installing Claude Code plugin...")
    click.echo("")

    # Install hooks
    click.echo("[1/2] Installing hooks...")
    try:
        install_hooks()
        click.echo("      ✓ Hooks installed")
    except Exception as e:
        click.echo(f"      ✗ Failed to install hooks: {e}")

    # Install MCP server
    click.echo("[2/2] Installing MCP server...")
    try:
        _install_mcp_server()
    except Exception as e:
        click.echo(f"      ✗ Failed to install MCP: {e}")

    click.echo("")
    click.echo("✓ Installation complete!")
    click.echo("  Note: Restart Claude Code session to apply changes.")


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
        click.echo("MCP server installed (scope: user)")
        click.echo("  Run 'claude mcp list' to verify")


@main.command()
@click.option('--foreground', '-f', is_flag=True, help='Run in foreground (for debugging)', default=False)
def start(foreground: bool):
    """Start the daemon (runs in background by default)."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    # Check if daemon is already running
    result = subprocess.run(
        ['pgrep', '-f', 'claude-remote-control start'],
        capture_output=True, text=True
    )
    if result.returncode == 0 and result.stdout.strip():
        pids = result.stdout.strip().split('\n')
        click.echo(f"Daemon already running (PID: {', '.join(pids)})")
        click.echo("Use 'claude-remote-control stop' to stop it first.")
        return

    if foreground:
        # Foreground mode for debugging
        _run_daemon_foreground(config_path)
    else:
        # Background mode (default)
        _run_daemon_background(config_path)


def _run_daemon_background(config_path: Path):
    """Start daemon in background using nohup."""
    config = load_config(config_path)
    log_file = config.log_file

    # Ensure log directory exists
    log_dir = Path(log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    # Start daemon in background using nohup
    # Redirect stdout/stderr to log file
    subprocess.Popen(
        ['nohup', sys.executable, '-m', 'claude_remote_control', 'start', '--foreground'],
        stdout=open(log_file, 'a'),
        stderr=subprocess.STDOUT,
        start_new_session=True,  # Detach from terminal
    )

    # Wait a moment and verify daemon started
    time.sleep(0.5)
    result = subprocess.run(
        ['pgrep', '-f', 'claude-remote-control start'],
        capture_output=True, text=True
    )
    if result.returncode == 0 and result.stdout.strip():
        pid = result.stdout.strip().split('\n')[-1]
        click.echo(f"✓ Daemon started in background (PID: {pid})")
        click.echo(f"  Log file: {log_file}")
    else:
        click.echo("✗ Failed to start daemon. Check log file for details.")


def _run_daemon_foreground(config_path: Path):
    """Run daemon in foreground (for debugging)."""
    try:
        config = load_config(config_path)
        state_path = Path.home() / ".claude-remote-control"

        # Setup root logger so daemon.py's logger also works
        logger = setup_root_logger(config.log_file)
        logger.info("Daemon starting in foreground mode...")

        daemon = Daemon(config, state_path)

        click.echo("Starting daemon in foreground (debug mode)...")
        click.echo(f"Daemon PID: {daemon.pid}")
        click.echo("Press Ctrl+C to stop")
        click.echo("=" * 50)

        daemon.start()

    except KeyboardInterrupt:
        click.echo("\nDaemon stopped by user")
    except Exception as e:
        click.echo(f"Error starting daemon: {e}", err=True)
        logger.error(f"Failed to start daemon: {e}", exc_info=True)
        sys.exit(1)


@main.command()
def stop():
    """Stop the daemon."""
    click.echo("Stopping daemon...")

    # Check if daemon is running
    result = subprocess.run(
        ['pgrep', '-f', 'claude-remote-control start'],
        capture_output=True, text=True
    )

    if result.returncode != 0 or not result.stdout.strip():
        click.echo("✓ No daemon running")
        return

    pids = result.stdout.strip().split('\n')
    click.echo(f"Found daemon process(es): {', '.join(pids)}")

    # Try SIGTERM first
    try:
        subprocess.run(['pkill', '-f', 'claude-remote-control start'], capture_output=True)
        time.sleep(1)

        # Check if still running
        result = subprocess.run(
            ['pgrep', '-f', 'claude-remote-control start'],
            capture_output=True, text=True
        )

        if result.returncode == 0 and result.stdout.strip():
            # Force kill with SIGKILL
            click.echo("Process not responding, force killing...")
            subprocess.run(['pkill', '-9', '-f', 'claude-remote-control start'], capture_output=True)
            time.sleep(1)

            # Final check
            result = subprocess.run(
                ['pgrep', '-f', 'claude-remote-control start'],
                capture_output=True, text=True
            )

            if result.returncode == 0 and result.stdout.strip():
                remaining = result.stdout.strip().split('\n')
                click.echo(f"✗ Warning: Could not stop process(es): {', '.join(remaining)}")
            else:
                click.echo("✓ Daemon stopped (force killed)")
        else:
            click.echo("✓ Daemon stopped")
    except Exception as e:
        click.echo(f"✗ Error stopping daemon: {e}")


@main.command()
def status():
    """Show current status."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Status: Not configured")
        return

    state_path = Path.home() / ".claude-remote-control"
    sessions_path = state_path / "sessions"
    requests_path = state_path / "requests"

    # Count active sessions
    active_sessions = 0
    if sessions_path.exists():
        for f in sessions_path.glob("*.json"):
            with open(f) as fp:
                data = json.load(fp)
                if data.get("status") == "active":
                    active_sessions += 1

    # Count pending requests
    pending_requests = 0
    if requests_path.exists():
        for f in requests_path.glob("*.json"):
            with open(f) as fp:
                data = json.load(fp)
                if data.get("status") == "pending":
                    pending_requests += 1

    click.echo(f"Status: Configured")
    click.echo(f"Active sessions: {active_sessions}")
    click.echo(f"Pending requests: {pending_requests}")


@main.command()
@click.argument('duration', required=False)
def dnd(duration: str):
    """Enable do-not-disturb mode. Use 'off' to disable."""
    if duration == 'off':
        click.echo("Do-not-disturb mode disabled")
    else:
        click.echo(f"Do-not-disturb mode enabled for {duration}")


@main.group()
def presence():
    """Manage user presence status (online/away)."""
    pass


@presence.command(name='set')
@click.argument('mode', type=click.Choice(['online', 'away']))
def set_presence(mode: str):
    """Set presence mode to 'online' or 'away'."""
    from .presence import PresenceManager

    manager = PresenceManager()
    manager.set_mode(mode)
    click.echo(f"Presence set to: {mode}")


@presence.command(name='get')
def get_presence():
    """Get current presence mode."""
    from .presence import PresenceManager

    manager = PresenceManager()
    mode = manager.get_mode()
    click.echo(f"Current presence: {mode}")


@main.command()
@click.option('--timeout', '-t', default=120, help='Timeout in seconds to wait for reply')
def test_email(timeout: int):
    """Send a test email and wait for reply (for development/debugging)."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    config = load_config(config_path)
    sender = EmailSender(config.email)
    receiver = EmailReceiver(config.email)

    # Send test email
    test_id = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    machine_name = config.machine_name or "unknown"
    subject = f"[Claude Remote Control] [{machine_name}] 测试邮件#{test_id}"
    body = f"""这是一封测试邮件

测试 ID: {test_id}
发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
系统邮箱: {config.email.user}
接收邮箱: {config.receiver_email}

请回复此邮件进行测试。回复任意内容即可。
"""

    click.echo(f"发送测试邮件到 {config.receiver_email}...")
    msg_id = sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    click.echo(f"✓ 邮件已发送")
    click.echo(f"  Message-ID: {msg_id}")
    click.echo(f"  主题: {subject}")
    click.echo(f"")
    click.echo(f"等待回复... (超时: {timeout} 秒)")
    click.echo(f"请在你的 {config.receiver_email} 邮箱中回复这封邮件")
    click.echo("=" * 50)

    # Wait for reply
    start_time = time.time()
    processed_ids = set()

    while time.time() - start_time < timeout:
        replies = receiver.fetch_unread_replies()

        for reply in replies:
            reply_id = reply.get('message_id', '')
            if reply_id in processed_ids:
                continue
            processed_ids.add(reply_id)

            in_reply_to = reply.get('in_reply_to', '')
            from_addr = reply.get('from', '')

            # Check if this is a reply to our test email
            if in_reply_to == msg_id:
                click.echo(f"\n✓ 收到回复!")
                click.echo("=" * 50)
                click.echo(f"From: {from_addr}")
                click.echo(f"Message-ID: {reply_id}")
                click.echo(f"In-Reply-To: {in_reply_to}")
                click.echo(f"Subject: {reply.get('subject', '')}")
                click.echo(f"\nBody:\n{reply.get('body', '')[:500]}")
                click.echo("=" * 50)

                # Validation
                click.echo(f"\n验证结果:")
                from_valid = from_addr == config.receiver_email
                reply_valid = in_reply_to == msg_id

                click.echo(f"  发件人验证: {'✓ 通过' if from_valid else '✗ 失败'}")
                click.echo(f"    期望: {config.receiver_email}")
                click.echo(f"    实际: {from_addr}")

                click.echo(f"  In-Reply-To 验证: {'✓ 通过' if reply_valid else '✗ 失败'}")
                click.echo(f"    期望: {msg_id}")
                click.echo(f"    实际: {in_reply_to}")

                if from_valid and reply_valid:
                    click.echo(f"\n✓ 测试通过! 邮件回复格式正确。")
                else:
                    click.echo(f"\n✗ 测试失败! 请检查上述验证结果。")

                return

        time.sleep(5)
        elapsed = int(time.time() - start_time)
        if elapsed % 30 == 0:
            click.echo(f"已等待 {elapsed} 秒...")

    click.echo(f"\n✗ 超时! 在 {timeout} 秒内未收到回复。")


@main.command()
@click.option("--timeout", "-t", default=300, help="Timeout in seconds to wait for reply")
def test_mcp(timeout: int):
    """Test MCP ask_user_and_wait tool with real email."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    from .mcps.remote_control import _send_email_and_wait

    click.echo("Testing MCP ask_user_and_wait tool...")
    click.echo("=" * 50)

    # Check environment
    if not os.environ.get("TMUX"):
        click.echo("Warning: Not running in tmux session.")
        click.echo("The tool will work but is designed for tmux environments.")

    click.echo(f"\nSending test email with #ticket_xxx ID...")
    click.echo(f"Timeout: {timeout} seconds")
    click.echo("")

    try:
        # Use a short timeout for testing
        result = _send_email_and_wait(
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


if __name__ == '__main__':
    main()

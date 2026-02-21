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
from .hooks.install import install_hooks, uninstall_hooks
from .daemon import Daemon
from .logging_config import setup_root_logger
from .email_service import EmailSender, EmailReceiver
from . import cli_teammates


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

    click.echo("\n[Your Alias] - A friendly name/alias for yourself (shown when sending emails to teammates, optional)")
    receiver_alias = click.prompt("Your alias", type=str, default="")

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
        receiver_alias=receiver_alias,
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
            "receiver_alias": config.receiver_alias,
            "machine_name": config.machine_name,
            "poll_interval": config.poll_interval
        }, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)
    click.echo(f"\nConfig saved to {config_path} (permissions: 600)")

    # Install Claude Code plugin
    if click.confirm("\nInstall Claude Code plugin?", default=True):
        install_claude_plugin()

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")


def install_claude_plugin():
    """Install all Claude Code plugins (hooks, MCPs, skills)."""
    # Install hooks
    install_hooks()
    click.echo("✓ Hooks installed")

    # Install MCP servers
    click.echo("\nInstalling Claude Code MCP servers...")
    _install_mcps()

    # Install skills
    click.echo("\nInstalling Claude Code skills...")
    _install_skills()

    click.echo("\n✓ Claude Code plugin installation complete!")


@main.command(name='install-claude-plugin')
def install_claude_plugin_command():
    """Install Claude Code plugins (hooks, MCPs, skills) - non-interactive."""
    install_claude_plugin()


@main.command()
def uninstall():
    """Uninstall Claude Remote Control plugins."""
    if click.confirm("Uninstall all Claude Code plugins?", default=False):
        uninstall_claude_plugin()


def _install_skills():
    """Install skills to Claude Code (internal)."""
    import shutil
    from pathlib import Path

    skills_dir = Path.home() / ".claude" / "skills"
    skills_dir.mkdir(parents=True, exist_ok=True)

    assets_dir = Path(__file__).parent / "assets" / "skills"
    if not assets_dir.exists():
        click.echo("  (no skills to install)")
        return

    for skill_dir in assets_dir.iterdir():
        if not skill_dir.is_dir() or skill_dir.name == "__pycache__":
            continue

        dst_dir = skills_dir / skill_dir.name
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(skill_dir, dst_dir, ignore=shutil.ignore_patterns('__pycache__'))
        click.echo(f"  ✓ {skill_dir.name}")

    click.echo("✓ Skills installed to ~/.claude/skills/")


def _install_mcps():
    """Install MCP servers to Claude Code (internal)."""
    import shutil
    import subprocess
    import json
    from pathlib import Path

    mcps_dir = Path.home() / ".claude" / "mcps"
    mcps_dir.mkdir(parents=True, exist_ok=True)

    assets_dir = Path(__file__).parent / "assets" / "mcps"
    if not assets_dir.exists():
        click.echo("  (no MCPs to install)")
        return

    click.echo("\nInstalling Claude Code MCP servers...")
    for mcp_dir in assets_dir.iterdir():
        if not mcp_dir.is_dir() or mcp_dir.name == "__pycache__":
            continue

        dst_dir = mcps_dir / mcp_dir.name
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(mcp_dir, dst_dir, ignore=shutil.ignore_patterns('__pycache__'))
        click.echo(f"  ✓ {mcp_dir.name} (copied)")

        # Find the mcp.py file
        mcp_file = dst_dir / "mcp.py"
        if not mcp_file.exists():
            click.echo(f"  ⚠ {mcp_dir.name} (no mcp.py found, skipping registration)")
            continue

        try:
            click.echo(f"  → Registering {mcp_dir.name}...")

            # Register with Claude Code using module syntax to handle relative imports:
            # claude mcp add <name> -- python -m claude_remote_control.assets.mcps.<name>.mcp
            module_name = f"claude_remote_control.assets.mcps.{mcp_dir.name}.mcp"
            result = subprocess.run(
                ["claude", "mcp", "add", mcp_dir.name, "--", "python", "-m", module_name],
                capture_output=True,
                text=True,
                timeout=60
            )

            if result.returncode == 0:
                click.echo(f"  ✓ {mcp_dir.name} (registered)")
            else:
                click.echo(f"  ⚠ {mcp_dir.name} (registration failed)")
                if result.stdout:
                    click.echo(f"    Output: {result.stdout.strip()}")
                if result.stderr:
                    click.echo(f"    Error: {result.stderr.strip()}")
        except subprocess.TimeoutExpired:
            click.echo(f"  ⚠ {mcp_dir.name} (registration timeout)")
        except Exception as e:
            click.echo(f"  ⚠ {mcp_dir.name} (registration error: {e})")

    click.echo("✓ MCP servers installed to ~/.claude/mcps/")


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
    import subprocess
    from pathlib import Path

    mcps_dir = Path.home() / ".claude" / "mcps"
    if not mcps_dir.exists():
        return 0

    removed = 0
    for mcp_dir in mcps_dir.glob("presence_system"):
        if mcp_dir.is_dir():
            # Unregister MCP server from Claude Code
            try:
                result = subprocess.run(
                    ["claude", "mcp", "remove", mcp_dir.name],
                    capture_output=True,
                    text=True,
                    timeout=15
                )
                if result.returncode == 0:
                    click.echo(f"  - {mcp_dir.name} (unregistered)")
                else:
                    click.echo(f"  ⚠ {mcp_dir.name} (unregistration failed)")
            except subprocess.TimeoutExpired:
                click.echo(f"  ⚠ {mcp_dir.name} (unregistration timeout)")
            except Exception as e:
                click.echo(f"  ⚠ {mcp_dir.name} (unregistration error: {e})")

            # Remove directory
            shutil.rmtree(mcp_dir)
            removed += 1

    for mcp_dir in mcps_dir.glob("email_system"):
        if mcp_dir.is_dir():
            # Unregister MCP server from Claude Code
            try:
                result = subprocess.run(
                    ["claude", "mcp", "remove", mcp_dir.name],
                    capture_output=True,
                    text=True,
                    timeout=15
                )
                if result.returncode == 0:
                    click.echo(f"  - {mcp_dir.name} (unregistered)")
                else:
                    click.echo(f"  ⚠ {mcp_dir.name} (unregistration failed)")
            except subprocess.TimeoutExpired:
                click.echo(f"  ⚠ {mcp_dir.name} (unregistration timeout)")
            except Exception as e:
                click.echo(f"  ⚠ {mcp_dir.name} (unregistration error: {e})")

            # Remove directory
            shutil.rmtree(mcp_dir)
            removed += 1

    return removed


def uninstall_claude_plugin():
    """Uninstall all Claude Code plugins."""
    # Uninstall skills
    skills_removed = _uninstall_skills()
    click.echo(f"✓ {skills_removed} skill(s) uninstalled")

    # Uninstall MCP servers
    mcps_removed = _uninstall_mcps()
    click.echo(f"✓ {mcps_removed} MCP(s) uninstalled")

    # Uninstall hooks
    uninstall_hooks()

    click.echo("\n✓ Claude Code plugin uninstallation complete!")


@main.command()
def start():
    """Start the daemon."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    # Kill any existing daemon processes first (one user = one daemon)
    result = subprocess.run(
        ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
        capture_output=True, text=True
    )
    if result.returncode == 0 and result.stdout.strip():
        old_pids = result.stdout.strip().split('\n')
        click.echo(f"Stopping existing daemon(s): {', '.join(old_pids)}")

        # Try SIGTERM first
        subprocess.run(['pkill', '-f', 'claude_remote_control.cli.*_run_daemon'], capture_output=True)
        time.sleep(1)

        # Check if still running, force kill if needed
        result = subprocess.run(
            ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
            capture_output=True, text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            subprocess.run(['pkill', '-9', '-f', 'claude_remote_control.cli.*_run_daemon'], capture_output=True)
            time.sleep(0.5)

        click.echo("✓ Old daemon(s) stopped")

    config = load_config(config_path)

    # Start daemon in background
    proc = subprocess.Popen(
        [sys.executable, '-m', 'claude_remote_control.cli', '_run_daemon'],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

    time.sleep(0.5)

    # Verify daemon started
    result = subprocess.run(
        ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
        capture_output=True, text=True
    )
    if result.returncode == 0 and result.stdout.strip():
        click.echo(f"✓ Daemon started (PID: {proc.pid})")
        click.echo(f"  Log file: {config.log_file}")
    else:
        click.echo("✗ Failed to start daemon. Check log file for details.")


@main.command(name='_run_daemon', hidden=True)
def _run_daemon():
    """Internal command to run the daemon."""
    config_path = get_config_path()
    config = load_config(config_path)
    state_path = Path.home() / ".claude-remote-control"

    # Setup root logger - logs only to file
    logger = setup_root_logger(config.log_file)
    logger.info("Daemon starting...")

    daemon = Daemon(config, state_path)

    try:
        daemon.start()
    except KeyboardInterrupt:
        logger.info("Daemon stopped by user")
    except Exception as e:
        logger.error(f"Failed to start daemon: {e}", exc_info=True)
        sys.exit(1)


@main.command()
def stop():
    """Stop the daemon."""
    click.echo("Stopping daemon...")

    # Check if daemon is running (match only actual daemon process)
    result = subprocess.run(
        ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
        capture_output=True, text=True
    )

    if result.returncode != 0 or not result.stdout.strip():
        click.echo("✓ No daemon running")
        return

    pids = result.stdout.strip().split('\n')
    click.echo(f"Found daemon process(es): {', '.join(pids)}")

    # Try SIGTERM first
    try:
        subprocess.run(['pkill', '-f', 'claude_remote_control.cli.*_run_daemon'], capture_output=True)
        time.sleep(1)

        # Check if still running
        result = subprocess.run(
            ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
            capture_output=True, text=True
        )

        if result.returncode == 0 and result.stdout.strip():
            # Force kill with SIGKILL
            click.echo("Process not responding, force killing...")
            subprocess.run(['pkill', '-9', '-f', 'claude_remote_control.cli.*_run_daemon'], capture_output=True)
            time.sleep(1)

            # Final check
            result = subprocess.run(
                ['pgrep', '-f', 'claude_remote_control.cli.*_run_daemon'],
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


main.add_command(cli_teammates.teammates)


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
    subject = f"📧 [CRC] [{machine_name}] Test email #{test_id}"
    body = f"""This is a test email

Test ID: {test_id}
Sent at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
System email: {config.email.user}
Receiver email: {config.receiver_email}

Please reply to this email for testing. Reply with any content.
"""

    click.echo(f"Sending test email to {config.receiver_email}...")
    msg_id = sender.send_email(
        to=config.receiver_email,
        subject=subject,
        body=body
    )

    click.echo(f"✓ Email sent")
    click.echo(f"  Message-ID: {msg_id}")
    click.echo(f"  Subject: {subject}")
    click.echo(f"")
    click.echo(f"Waiting for reply... (timeout: {timeout} seconds)")
    click.echo(f"Please reply to this email in your {config.receiver_email} inbox")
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
                click.echo(f"\n✓ Reply received!")
                click.echo("=" * 50)
                click.echo(f"From: {from_addr}")
                click.echo(f"Message-ID: {reply_id}")
                click.echo(f"In-Reply-To: {in_reply_to}")
                click.echo(f"Subject: {reply.get('subject', '')}")
                click.echo(f"\nBody:\n{reply.get('body', '')[:500]}")
                click.echo("=" * 50)

                # Validation
                click.echo(f"\nValidation results:")
                from_valid = from_addr == config.receiver_email
                reply_valid = in_reply_to == msg_id

                click.echo(f"  Sender validation: {'✓ Passed' if from_valid else '✗ Failed'}")
                click.echo(f"    Expected: {config.receiver_email}")
                click.echo(f"    Actual: {from_addr}")

                click.echo(f"  In-Reply-To validation: {'✓ Passed' if reply_valid else '✗ Failed'}")
                click.echo(f"    Expected: {msg_id}")
                click.echo(f"    Actual: {in_reply_to}")

                if from_valid and reply_valid:
                    click.echo(f"\n✓ Test passed! Email reply format is correct.")
                else:
                    click.echo(f"\n✗ Test failed! Please check the validation results above.")

                return

        time.sleep(5)
        elapsed = int(time.time() - start_time)
        if elapsed % 30 == 0:
            click.echo(f"Waited {elapsed} seconds...")

    click.echo(f"\n✗ Timeout! No reply received within {timeout} seconds.")


if __name__ == '__main__':
    main()

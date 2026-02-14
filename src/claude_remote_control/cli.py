import json
import os
import sys
import click
from pathlib import Path

from .config import Config, EmailConfig, load_config, get_config_path
from .hooks.install import install_hooks
from .daemon import Daemon
from .logging_config import setup_root_logger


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
        receiver_email=receiver_email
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
            "poll_interval": config.poll_interval
        }, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)
    click.echo(f"\nConfig saved to {config_path} (permissions: 600)")

    # Install hooks
    if click.confirm("\nInstall Claude Code hooks?", default=True):
        install_hooks()
        click.echo("Hooks installed successfully")

    click.echo("\nSetup complete! Run 'claude-remote-control start' to begin.")


@main.command()
@click.option('--foreground', '-f', is_flag=True, help='Run in foreground', default=True)
def start(foreground: bool):
    """Start the daemon."""
    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        sys.exit(1)

    try:
        config = load_config(config_path)
        state_path = Path.home() / ".claude-remote-control"

        # Setup root logger so daemon.py's logger also works
        logger = setup_root_logger(config.log_file)
        logger.info("Daemon starting...")

        daemon = Daemon(config, state_path)

        click.echo("Starting daemon in foreground...")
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
    # TODO: Implement via Unix socket IPC
    click.echo("Stopping daemon... (IPC not yet implemented)")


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


if __name__ == '__main__':
    main()

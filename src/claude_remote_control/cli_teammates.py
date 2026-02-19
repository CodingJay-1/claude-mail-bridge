"""CLI commands for teammates list management."""
import click
import json
import os
from .config import load_config


@click.group()
def teammates():
    """Manage teammates mail list.

    Examples:
        claude-remote-control teammates add alice@example.com
        claude-remote-control teammates remove bob@example.com
        claude-remote-control teammates list
    """
    pass


@teammates.command()
@click.argument('email')
def add(email: str):
    """Add an email to teammates list."""
    from .config import get_config_path

    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        raise click.Abort()

    config = load_config(config_path)

    if email in config.teammates_mail_list:
        click.echo(f"Email {email} is already in teammates list.")
        return

    # Add to list
    config.teammates_mail_list.append(email)

    # Save config
    import json
    with open(config_path, 'r') as f:
        data = json.load(f)
    data['teammates_mail_list'] = config.teammates_mail_list
    with open(config_path, 'w') as f:
        json.dump(data, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)

    click.echo(f"Added {email} to teammates list.")


@teammates.command()
@click.argument('email')
def remove(email: str):
    """Remove an email from teammates list."""
    from .config import get_config_path

    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        raise click.Abort()

    config = load_config(config_path)

    if email not in config.teammates_mail_list:
        click.echo(f"Email {email} is not in teammates list.")
        return

    # Remove from list
    config.teammates_mail_list.remove(email)

    # Save config
    import json
    with open(config_path, 'r') as f:
        data = json.load(f)
    data['teammates_mail_list'] = config.teammates_mail_list
    with open(config_path, 'w') as f:
        json.dump(data, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)

    click.echo(f"Removed {email} from teammates list.")


@teammates.command()
def list():
    """List all teammates in the mail list."""
    from .config import get_config_path

    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        raise click.Abort()

    config = load_config(config_path)

    if not config.teammates_mail_list:
        click.echo("No teammates configured.")
    else:
        click.echo("Teammates:")
        for i, tm_email in enumerate(config.teammates_mail_list, 1):
            click.echo(f"  {i}. {tm_email}")

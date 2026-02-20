"""CLI commands for teammates list management."""
import click
import json
import os
from .config import load_config


@click.group()
def teammates():
    """Manage teammates mail list.

    Examples:
        claude-remote-control teammates add alice@example.com --alias Alice
        claude-remote-control teammates remove bob@example.com
        claude-remote-control teammates remove Alice
        claude-remote-control teammates list
    """
    pass


@teammates.command()
@click.argument('email')
@click.option('--alias', '-a', default=None, help='Friendly name for the teammate')
def add(email: str, alias: str):
    """Add an email to teammates list.

    Optionally provide an alias for easier reference.
    """
    from .config import get_config_path

    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        raise click.Abort()

    config = load_config(config_path)

    # Check if email already exists
    if config.is_teammate_email_exists(email):
        click.echo(f"Error: Email '{email}' already exists in teammates list.")
        return

    # Check if alias already exists
    if alias and config.is_teammate_alias_exists(alias):
        click.echo(f"Error: Alias '{alias}' already exists in teammates list.")
        return

    # Add to list
    if alias:
        config.teammates_mail_list.append({"email": email, "alias": alias})
    else:
        config.teammates_mail_list.append(email)

    # Save config
    with open(config_path, 'r') as f:
        data = json.load(f)
    data['teammates_mail_list'] = config.teammates_mail_list
    with open(config_path, 'w') as f:
        json.dump(data, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)

    if alias:
        click.echo(f"Added '{alias}' ({email}) to teammates list.")
    else:
        click.echo(f"Added {email} to teammates list.")


@teammates.command()
@click.argument('identifier')
def remove(identifier: str):
    """Remove a teammate from list by email or alias."""
    from .config import get_config_path

    config_path = get_config_path()
    if not config_path.exists():
        click.echo("Error: Not configured. Run 'claude-remote-control setup' first.")
        raise click.Abort()

    config = load_config(config_path)

    # Find and remove by email or alias
    found = False
    removed_email = identifier
    removed_alias = ""
    for i, item in enumerate(config.teammates_mail_list):
        if isinstance(item, str):
            if item == identifier:
                config.teammates_mail_list.pop(i)
                removed_email = item
                found = True
                break
        elif isinstance(item, dict):
            if item.get("email") == identifier or item.get("alias") == identifier:
                removed_email = item.get("email", "")
                removed_alias = item.get("alias", "")
                config.teammates_mail_list.pop(i)
                found = True
                break

    if not found:
        click.echo(f"Error: '{identifier}' not found in teammates list.")
        return

    # Save config
    with open(config_path, 'r') as f:
        data = json.load(f)
    data['teammates_mail_list'] = config.teammates_mail_list
    with open(config_path, 'w') as f:
        json.dump(data, f, indent=2)

    # Set restrictive permissions
    os.chmod(config_path, 0o600)

    if removed_alias:
        click.echo(f"Removed '{removed_alias}' ({removed_email}) from teammates list.")
    else:
        click.echo(f"Removed {removed_email} from teammates list.")


@teammates.command('list')
def list_teammates():
    """List all teammates with their aliases."""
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
        for i, item in enumerate(config.teammates_mail_list, 1):
            if isinstance(item, str):
                click.echo(f"  {i}. {item}")
            elif isinstance(item, dict):
                email = item.get("email", "")
                alias = item.get("alias", "")
                if alias:
                    click.echo(f"  {i}. {alias} ({email})")
                else:
                    click.echo(f"  {i}. {email}")

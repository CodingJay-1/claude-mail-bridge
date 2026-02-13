import click


@click.group(invoke_without_command=True)
@click.version_option(version='0.1.0')
@click.pass_context
def main(ctx):
    """Claude Remote Control - Remote management for Claude Code."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@main.command()
def start():
    """Start the daemon."""
    click.echo("Starting daemon...")


@main.command()
def stop():
    """Stop the daemon."""
    click.echo("Stopping daemon...")


@main.command()
def status():
    """Show current status."""
    click.echo("Status: not implemented")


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

# src/claude_remote_control/templates/__init__.py
"""Template rendering for behavior guidelines."""
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape

# Template directory
TEMPLATE_DIR = Path(__file__).parent

# Create Jinja2 environment
env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(['html', 'xml'])
)


def render_behavior_guidelines(presence_mode: str) -> str:
    """Render behavior guidelines template with given presence mode.

    Args:
        presence_mode: 'online' or 'away'

    Returns:
        Rendered markdown string
    """
    template = env.get_template("behavior_guidelines.md.j2")
    return template.render(presence_mode=presence_mode)

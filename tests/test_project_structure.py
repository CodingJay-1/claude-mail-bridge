"""Tests for project structure initialization."""
from pathlib import Path


def test_pyproject_toml_exists():
    """Verify pyproject.toml exists at project root."""
    project_root = Path(__file__).parent.parent
    pyproject_toml = project_root / "pyproject.toml"
    assert pyproject_toml.exists(), "pyproject.toml must exist"


def test_package_dir_exists():
    """Verify src/claude_mail_bridge directory exists."""
    project_root = Path(__file__).parent.parent
    package_dir = project_root / "src" / "claude_mail_bridge"
    assert package_dir.exists(), "src/claude_mail_bridge must exist"


def test_package_init_exists():
    """Verify src/claude_mail_bridge/__init__.py exists."""
    project_root = Path(__file__).parent.parent
    init_file = project_root / "src" / "claude_mail_bridge" / "__init__.py"
    assert init_file.exists(), "src/claude_mail_bridge/__init__.py must exist"


def test_package_can_be_imported():
    """Verify package can be imported."""
    import claude_mail_bridge
    assert hasattr(claude_mail_bridge, "__version__") or True  # Just ensure import works


def test_gitignore_exists():
    """Verify .gitignore exists."""
    project_root = Path(__file__).parent.parent
    gitignore = project_root / ".gitignore"
    assert gitignore.exists(), ".gitignore must exist"

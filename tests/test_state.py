"""Tests for state management."""
from datetime import datetime, timezone


def test_session_to_dict():
    """Test Session serialization to dict."""
    from claude_remote_control.state import Session

    session = Session(
        id="session_001",
        status="active",
        project="test-project",
        branch="main",
        working_dir="/home/user/test",
        tmux_session="test-tmux",
        started_at=datetime(2025, 2, 13, 15, 0, 0, tzinfo=timezone.utc)
    )

    data = session.to_dict()

    assert data["id"] == "session_001"
    assert data["status"] == "active"
    assert data["started_at"] == "2025-02-13T15:00:00+00:00"


def test_permission_request_to_dict():
    """Test PermissionRequest serialization to dict."""
    from claude_remote_control.state import PermissionRequest

    request = PermissionRequest(
        id="perm_abc123",
        type="permission",
        status="pending",
        session_id="session_001",
        created_at=datetime(2025, 2, 13, 15, 30, 0, tzinfo=timezone.utc),
        expires_at=datetime(2025, 2, 13, 17, 30, 0, tzinfo=timezone.utc),
        screen_hash="abc123hash",
        request={"tool": "Bash", "command": "rm -rf /tmp/*.log", "description": "clean temp"}
    )

    data = request.to_dict()

    assert data["id"] == "perm_abc123"
    assert data["status"] == "pending"
    assert data["screen_hash"] == "abc123hash"
    assert data["request"]["tool"] == "Bash"


def test_permission_request_is_expired():
    """Test PermissionRequest expiration check."""
    from claude_remote_control.state import PermissionRequest

    # Expired request
    request = PermissionRequest(
        id="perm_001",
        type="permission",
        status="pending",
        session_id="session_001",
        created_at=datetime(2025, 2, 13, 10, 0, 0, tzinfo=timezone.utc),
        expires_at=datetime(2025, 2, 13, 11, 0, 0, tzinfo=timezone.utc),
        screen_hash="hash",
        request={"tool": "Bash", "command": "test"}
    )

    assert request.is_expired() is True

    # Not expired
    from datetime import timedelta
    future = datetime.now(timezone.utc) + timedelta(hours=2)
    request2 = PermissionRequest(
        id="perm_002",
        type="permission",
        status="pending",
        session_id="session_001",
        created_at=datetime.now(timezone.utc),
        expires_at=future,
        screen_hash="hash",
        request={"tool": "Bash", "command": "test"}
    )

    assert request2.is_expired() is False


def test_permission_request_is_pending():
    """Test PermissionRequest pending status check."""
    from claude_remote_control.state import PermissionRequest
    from datetime import timedelta

    # Pending and not expired
    future = datetime.now(timezone.utc) + timedelta(hours=2)
    request = PermissionRequest(
        id="perm_001",
        type="permission",
        status="pending",
        session_id="session_001",
        created_at=datetime.now(timezone.utc),
        expires_at=future,
        screen_hash="hash",
        request={"tool": "Bash", "command": "test"}
    )

    assert request.is_pending() is True

    # Expired pending should not be pending
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    request2 = PermissionRequest(
        id="perm_002",
        type="permission",
        status="pending",
        session_id="session_001",
        created_at=past - timedelta(hours=1),
        expires_at=past,
        screen_hash="hash",
        request={"tool": "Bash", "command": "test"}
    )

    assert request2.is_pending() is False


def test_state_manager_save_load_session():
    """Test StateManager saves and loads sessions."""
    import tempfile
    from pathlib import Path
    from claude_remote_control.state import StateManager, Session

    with tempfile.TemporaryDirectory() as tmpdir:
        manager = StateManager(Path(tmpdir))

        session = Session(
            id="session_001",
            status="active",
            project="test",
            branch="main",
            working_dir="/home/test",
            tmux_session="tmux",
            started_at=datetime(2025, 2, 13, 15, 0, 0, tzinfo=timezone.utc)
        )

        manager.save_session(session)
        loaded = manager.load_session("session_001")

        assert loaded is not None
        assert loaded.id == session.id
        assert loaded.project == session.project
        assert loaded.status == session.status


def test_state_manager_save_load_request():
    """Test StateManager saves and loads permission requests."""
    import tempfile
    from pathlib import Path
    from datetime import timedelta
    from claude_remote_control.state import StateManager, PermissionRequest

    with tempfile.TemporaryDirectory() as tmpdir:
        manager = StateManager(Path(tmpdir))

        future = datetime.now(timezone.utc) + timedelta(hours=2)
        request = PermissionRequest(
            id="perm_001",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=datetime.now(timezone.utc),
            expires_at=future,
            screen_hash="hash123",
            request={"tool": "Bash", "command": "test"}
        )

        manager.save_request(request)
        loaded = manager.load_request("perm_001")

        assert loaded is not None
        assert loaded.id == request.id
        assert loaded.status == request.status
        assert loaded.screen_hash == request.screen_hash


def test_state_manager_list_pending_requests():
    """Test StateManager lists pending requests."""
    import tempfile
    from pathlib import Path
    from datetime import timedelta
    from claude_remote_control.state import StateManager, PermissionRequest

    with tempfile.TemporaryDirectory() as tmpdir:
        manager = StateManager(Path(tmpdir))

        # Create pending request
        future = datetime.now(timezone.utc) + timedelta(hours=2)
        pending = PermissionRequest(
            id="perm_pending",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=datetime.now(timezone.utc),
            expires_at=future,
            screen_hash="hash1",
            request={"tool": "Bash", "command": "test"}
        )

        # Create approved request
        approved = PermissionRequest(
            id="perm_approved",
            type="permission",
            status="approved",
            session_id="session_001",
            created_at=datetime.now(timezone.utc),
            expires_at=future,
            screen_hash="hash2",
            request={"tool": "Bash", "command": "test"}
        )

        # Create expired request
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        expired = PermissionRequest(
            id="perm_expired",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=past - timedelta(hours=1),
            expires_at=past,
            screen_hash="hash3",
            request={"tool": "Bash", "command": "test"}
        )

        manager.save_request(pending)
        manager.save_request(approved)
        manager.save_request(expired)

        pending_list = manager.list_pending_requests()

        assert len(pending_list) == 1
        assert pending_list[0].id == "perm_pending"


def test_session_dnd_mode_default():
    """Test that new sessions default to 'off' mode."""
    from claude_remote_control.state import Session

    session = Session(
        id="session_test",
        status="active",
        project="test",
        branch="main",
        working_dir="/tmp",
        tmux_session="test",
        started_at=datetime.now(timezone.utc)
    )

    assert session.dnd_mode == "off"
    assert session.dnd_until is None


def test_session_dnd_modes():
    """Test all DND mode values."""
    from claude_remote_control.state import Session

    # Test "on" mode
    session_on = Session(
        id="session_test",
        status="active",
        project="test",
        branch="main",
        working_dir="/tmp",
        tmux_session="test",
        started_at=datetime.now(timezone.utc),
        dnd_mode="on"
    )
    assert session_on.dnd_mode == "on"
    assert session_on.dnd_until is None

    # Test "fixed" mode with expiry
    from datetime import timedelta
    dnd_until = datetime.now(timezone.utc) + timedelta(hours=1)
    session_fixed = Session(
        id="session_test",
        status="active",
        project="test",
        branch="main",
        working_dir="/tmp",
        tmux_session="test",
        started_at=datetime.now(timezone.utc),
        dnd_mode="fixed",
        dnd_until=dnd_until
    )
    assert session_fixed.dnd_mode == "fixed"
    assert session_fixed.dnd_until == dnd_until

    # Test "auto" mode
    session_auto = Session(
        id="session_test",
        status="active",
        project="test",
        branch="main",
        working_dir="/tmp",
        tmux_session="test",
        started_at=datetime.now(timezone.utc),
        dnd_mode="auto"
    )
    assert session_auto.dnd_mode == "auto"
    assert session_auto.dnd_until is None


def test_session_to_dict_with_dnd_mode():
    """Test that to_dict includes dnd_mode."""
    from claude_remote_control.state import Session
    from datetime import timedelta

    dnd_until = datetime.now(timezone.utc) + timedelta(hours=1)
    session = Session(
        id="session_test",
        status="active",
        project="test",
        branch="main",
        working_dir="/tmp",
        tmux_session="test",
        started_at=datetime.now(timezone.utc),
        dnd_mode="fixed",
        dnd_until=dnd_until
    )

    data = session.to_dict()
    assert data["dnd_mode"] == "fixed"
    assert data["dnd_until"] is not None


def test_session_from_dict_with_dnd_mode():
    """Test that from_dict loads dnd_mode correctly."""
    from claude_remote_control.state import Session

    data = {
        "id": "session_test",
        "status": "active",
        "project": "test",
        "branch": "main",
        "working_dir": "/tmp",
        "tmux_session": "test",
        "started_at": "2024-01-01T00:00:00+00:00",
        "dnd_mode": "auto",
        "dnd_until": None
    }

    session = Session.from_dict(data)
    assert session.dnd_mode == "auto"
    assert session.dnd_until is None

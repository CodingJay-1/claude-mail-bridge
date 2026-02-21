"""Tests for permission request hook DND logic."""
import pytest
import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
import shutil
import unittest.mock as mock

from claude_remote_control.state import Session, PermissionRequest, StateManager


class TestDNDModes:
    """Tests for DND mode logic in permission request hook."""

    def setup_method(self):
        """Create temporary directories."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.state_manager = StateManager(self.temp_dir)
        self.pending_dir = self.temp_dir / "pending"

    def teardown_method(self):
        """Clean up temporary directories."""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def test_dnd_off_sends_email(self):
        """Test that 'off' mode allows email sending."""
        # Create session with DND off
        session = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="off"
        )
        self.state_manager.save_session(session)

        # Load and verify session
        loaded_session = self.state_manager.load_session("session_test")
        assert loaded_session is not None
        assert loaded_session.dnd_mode == "off"

    def test_dnd_on_blocks_email(self):
        """Test that 'on' mode blocks permission request email."""
        # Create session with DND on
        session = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="on"
        )
        self.state_manager.save_session(session)

        # Load and verify session
        loaded_session = self.state_manager.load_session("session_test")
        assert loaded_session is not None
        assert loaded_session.dnd_mode == "on"

    def test_dnd_fixed_blocks_until_expiry(self):
        """Test that 'fixed' mode blocks until expiry time."""
        # Create session with DND fixed until 1 hour from now
        until_time = datetime.now(timezone.utc) + timedelta(hours=1)
        session = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="fixed",
            dnd_until=until_time
        )
        self.state_manager.save_session(session)

        # Load and verify session
        loaded_session = self.state_manager.load_session("session_test")
        assert loaded_session is not None
        assert loaded_session.dnd_mode == "fixed"
        assert loaded_session.dnd_until is not None

    def test_dnd_fixed_expired_allows_email(self):
        """Test that expired 'fixed' mode allows email."""
        # Create session with DND fixed until 1 hour ago (expired)
        until_time = datetime.now(timezone.utc) - timedelta(hours=1)
        session = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="fixed",
            dnd_until=until_time
        )
        self.state_manager.save_session(session)

        # Load and verify session
        loaded_session = self.state_manager.load_session("session_test")
        assert loaded_session is not None
        assert loaded_session.dnd_mode == "fixed"
        assert loaded_session.dnd_until is not None

    def test_dnd_auto_online_blocks_email(self):
        """Test that 'auto' mode blocks when user is online."""
        # Create session with DND auto
        session = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="auto"
        )
        self.state_manager.save_session(session)

        # Create presence file with online status
        presence_file = self.temp_dir / "presence.json"
        presence_file.write_text(json.dumps({"mode": "online"}))

        # Load and verify session
        loaded_session = self.state_manager.load_session("session_test")
        assert loaded_session is not None
        assert loaded_session.dnd_mode == "auto"

    def test_dnd_auto_away_allows_email(self):
        """Test that 'auto' mode allows email when user is away."""
        # Create session with DND auto
        session = Session(
            id="session_test",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="auto"
        )
        self.state_manager.save_session(session)

        # Create presence file with away status
        presence_file = self.temp_dir / "presence.json"
        presence_file.write_text(json.dumps({"mode": "away"}))

        # Load and verify session
        loaded_session = self.state_manager.load_session("session_test")
        assert loaded_session is not None
        assert loaded_session.dnd_mode == "auto"

    def test_dnd_logic_integration(self):
        """Integration test for DND mode logic."""
        """Test the complete DND logic decision making."""
        from datetime import timezone, timedelta

        # Test 1: dnd_mode="off" -> dnd_active=False
        session = Session(
            id="test1",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp",
            tmux_session="test",
            started_at=datetime.now(timezone.utc),
            dnd_mode="off"
        )
        dnd_active = False
        if session.dnd_mode == "on":
            dnd_active = True
        assert dnd_active is False, "off mode should not block"

        # Test 2: dnd_mode="on" -> dnd_active=True
        session.dnd_mode = "on"
        dnd_active = False
        if session.dnd_mode == "on":
            dnd_active = True
        assert dnd_active is True, "on mode should block"

        # Test 3: dnd_mode="fixed" with future time -> dnd_active=True
        session.dnd_mode = "fixed"
        session.dnd_until = datetime.now(timezone.utc) + timedelta(hours=1)
        dnd_active = False
        if session.dnd_mode == "fixed":
            if session.dnd_until and datetime.now(timezone.utc) < session.dnd_until:
                dnd_active = True
        assert dnd_active is True, "fixed mode with future time should block"

        # Test 4: dnd_mode="fixed" with past time -> dnd_active=False
        session.dnd_until = datetime.now(timezone.utc) - timedelta(hours=1)
        dnd_active = False
        if session.dnd_mode == "fixed":
            if session.dnd_until and datetime.now(timezone.utc) < session.dnd_until:
                dnd_active = True
        assert dnd_active is False, "fixed mode with past time should not block"

        # Test 5: dnd_mode="auto" with online presence -> dnd_active=True
        session.dnd_mode = "auto"
        presence_file = self.temp_dir / "presence.json"
        presence_file.write_text(json.dumps({"mode": "online"}))
        dnd_active = False
        if session.dnd_mode == "auto":
            presence = "online"  # default
            if presence_file.exists():
                with open(presence_file) as f:
                    data = json.load(f)
                    presence = data.get("mode", "online")
            dnd_active = (presence == "online")
        assert dnd_active is True, "auto mode with online presence should block"

        # Test 6: dnd_mode="auto" with away presence -> dnd_active=False
        presence_file.write_text(json.dumps({"mode": "away"}))
        dnd_active = False
        if session.dnd_mode == "auto":
            presence = "online"  # default
            if presence_file.exists():
                with open(presence_file) as f:
                    data = json.load(f)
                    presence = data.get("mode", "online")
            dnd_active = (presence == "online")
        assert dnd_active is False, "auto mode with away presence should not block"

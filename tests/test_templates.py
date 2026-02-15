# tests/test_templates.py
"""Tests for Jinja2 templates."""
import pytest
from pathlib import Path

from claude_remote_control.templates import render_behavior_guidelines


class TestBehaviorGuidelinesTemplate:
    def test_renders_online_mode(self):
        """Online mode should include online-specific guidelines."""
        result = render_behavior_guidelines("online")
        assert "当前用户状态: online" in result
        assert "在线行为准则" in result
        assert "可以直接与你交互" in result

    def test_renders_away_mode(self):
        """Away mode should include away-specific guidelines."""
        result = render_behavior_guidelines("away")
        assert "当前用户状态: away" in result
        assert "离线行为准则" in result
        assert "ask_user_and_wait" in result
        assert "禁止" in result and "终端等待" in result

    def test_includes_universal_guidelines(self):
        """All modes should include universal guidelines."""
        for mode in ["online", "away"]:
            result = render_behavior_guidelines(mode)
            assert "通用准则" in result
            assert "猜测输入" in result

    def test_includes_mail_me_trigger_instruction(self):
        """Away mode should include mail me trigger handling."""
        result = render_behavior_guidelines("away")
        assert "Remote System" in result
        assert "mail me" in result.lower() or "email communication" in result.lower()

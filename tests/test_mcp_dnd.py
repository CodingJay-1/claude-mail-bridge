"""Tests for set_dnd_mode MCP tool."""
import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import tempfile
import shutil
from unittest.mock import Mock, patch

from claude_mail_bridge.state import Session, StateManager



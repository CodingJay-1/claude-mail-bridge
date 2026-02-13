from claude_remote_control.whitelist import is_whitelisted


def test_read_tool_whitelisted():
    assert is_whitelisted("Read", {"file_path": "/tmp/test.txt"}) is True


def test_glob_tool_whitelisted():
    assert is_whitelisted("Glob", {"pattern": "*.py"}) is True


def test_grep_tool_whitelisted():
    assert is_whitelisted("Grep", {"pattern": "test"}) is True


def test_task_tool_whitelisted():
    assert is_whitelisted("Task", {"description": "test task"}) is True


def test_edit_tool_not_whitelisted():
    assert is_whitelisted("Edit", {"file_path": "/tmp/test.txt"}) is False


def test_write_tool_not_whitelisted():
    assert is_whitelisted("Write", {"file_path": "/tmp/test.txt"}) is False


def test_bash_git_status_whitelisted():
    assert is_whitelisted("Bash", {"command": "git status"}) is True


def test_bash_git_diff_whitelisted():
    assert is_whitelisted("Bash", {"command": "git diff"}) is True


def test_bash_git_log_whitelisted():
    assert is_whitelisted("Bash", {"command": "git log --oneline -10"}) is True


def test_bash_git_branch_whitelisted():
    assert is_whitelisted("Bash", {"command": "git branch"}) is True


def test_bash_ls_whitelisted():
    assert is_whitelisted("Bash", {"command": "ls -la"}) is True


def test_bash_tree_whitelisted():
    assert is_whitelisted("Bash", {"command": "tree -L 2"}) is True


def test_bash_pytest_whitelisted():
    assert is_whitelisted("Bash", {"command": "pytest tests/"}) is True


def test_bash_npm_test_whitelisted():
    assert is_whitelisted("Bash", {"command": "npm test"}) is True


def test_bash_make_test_whitelisted():
    assert is_whitelisted("Bash", {"command": "make test"}) is True


def test_bash_git_push_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "git push origin main"}) is False


def test_bash_rm_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "rm -rf /tmp"}) is False


def test_bash_rmdir_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "rmdir /tmp/test"}) is False


def test_bash_dangerous_rm_rf_root_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "rm -rf /"}) is False


def test_bash_dangerous_rm_rf_home_not_whitelisted():
    assert is_whitelisted("Bash", {"command": "rm -rf ~"}) is False

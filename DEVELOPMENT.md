# Claude Remote Control - 开发文档

本文档面向开发者，介绍项目架构、开发环境、测试和贡献指南。

## 架构设计

### 整体架构

```
┌─────────────────────────────────────────────────────────┐
│              claude-remote-control CLI                   │
│  Commands: start | stop | status | dnd <duration>       │
└─────────────────────────────────────────────────────────┘
                           │
                    Unix Socket IPC
                           ↓
┌─────────────────────────────────────────────────────────┐
│                    邮件审批服务 (daemon)                  │
│  - 前台运行，tmux 中可见日志                              │
│  - 每 1 分钟轮询 IMAP                                    │
│  - 处理邮件回复 → 更新状态文件 / 注入 tmux 命令           │
│  - 定时清理过期文件                                      │
│  - 从状态文件恢复未处理请求                              │
└─────────────────────────────────────────────────────────┘
                           ↑
                    读取/写入状态文件
                           ↓
┌─────────────────────────────────────────────────────────┐
│              ~/.claude-remote-control/                   │
│  - sessions/    会话状态                                 │
│  - requests/    权限请求                                 │
│  - config.json  配置文件                                 │
│  - daemon.log   日志文件                                 │
└─────────────────────────────────────────────────────────┘
                           ↑
                    Claude Code hooks 读写
                           ↓
┌─────────────────────────────────────────────────────────┐
│                    Claude Code Hooks                     │
│  - SessionStart  → 创建会话文件 + 发 Start 邮件          │
│  - PermissionRequest → 白名单判断 + 发审批邮件           │
│  - Stop  → 发完成邮件 + 更新会话状态                      │
│                                                          │
│  白名单逻辑在 hook 中实现，自动批准，不依赖 daemon        │
└─────────────────────────────────────────────────────────┘
```

### 核心设计原则

1. **错误输入的后果远比漏掉输入的后果严重**
   - 拒绝任何有可能的错误输入
   - 宁可漏掉（不处理），也不要产生错误的输入
   - 任何有歧义或不确定的情况，选择保守策略——不执行

2. **终端优先级更高**
   - 用户在终端的操作优先级高于邮件回复
   - 通过 screen hash 验证终端状态

3. **Fail Fast**
   - 错误立即暴露，不隐藏
   - 日志记录所有异常

4. **状态持久化**
   - 所有关键状态持久化到文件
   - daemon 重启后可从状态文件恢复

### 数据流

#### 权限审批流程

```
1. Claude 请求权限
   ↓
2. PermissionRequest hook 执行
   ├─ 检查白名单 → 返回 approve（自动批准）
   └─ 非白名单:
      ├─ 创建请求文件 (status: pending, expires_at: now+2h, screen_hash: xxx)
      ├─ 发送审批邮件
      └─ 立即退出 → 终端显示 [y/n/a] 提示

3. 用户操作（任一）:
   ├─ 终端按键 → Claude Code 处理 → 请求结束
   └─ 邮件回复 "approve/deny" → daemon:
      ├─ 检查 status == pending && expires_at > now
      ├─ 获取当前 tmux 屏幕 top10 行 hash
      ├─ 比较 hash vs 请求文件中的 screen_hash
      │  ├─ 相同 → 还在等待 → tmux send-keys 'y' 或 'n' → 审批通过/拒绝
      │  └─ 不同 → 用户已操作 → 忽略邮件，记录日志
      └─ 更新状态文件
```

## 项目结构

```
claude-remote-control/
├── src/claude_remote_control/
│   ├── __init__.py
│   ├── cli.py                    # CLI 入口（setup, start, stop, status, dnd）
│   ├── config.py                 # 配置管理（Config, EmailConfig, load_config）
│   ├── daemon.py                 # 守护进程主逻辑
│   ├── email_service.py          # 邮件服务（EmailSender, EmailReceiver）
│   ├── email_parser.py           # 邮件内容解析（parse_reply_content, extract_command）
│   ├── tmux_controller.py        # tmux 控制（send_keys, capture_pane, get_screen_hash）
│   ├── whitelist.py              # 白名单检查（is_whitelisted）
│   ├── state.py                  # 状态管理（Session, PermissionRequest, StateManager）
│   ├── logging_config.py         # 日志配置
│   └── hooks/                    # Claude Code hooks
│       ├── install.py            # hooks 安装器
│       ├── session_start.py      # SessionStart hook
│       ├── permission_request.py # PermissionRequest hook
│       └── stop.py               # Stop hook
├── tests/                        # 测试文件
│   ├── test_cli.py
│   ├── test_config.py
│   ├── test_daemon.py
│   ├── test_email_service.py
│   ├── test_email_parser.py
│   ├── test_tmux_controller.py
│   ├── test_whitelist.py
│   ├── test_state.py
│   ├── test_logging_config.py
│   ├── test_integration.py
│   └── test_project_structure.py
├── docs/
│   ├── design.md                 # 设计文档
│   └── plans/                    # 实现计划
├── pyproject.toml                # 项目配置
├── README.md                     # 用户文档
└── DEVELOPMENT.md                # 本文档
```

### 核心模块说明

#### 1. config.py - 配置管理

```python
@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str
    password: str

@dataclass
class Config:
    email: EmailConfig
    trusted_senders: list[str]
    poll_interval: int = 60
    log_file: str = "~/.claude-remote-control/daemon.log"
    log_max_size_mb: int = 10

def load_config(path: Path) -> Config
def get_config_path() -> Path
```

#### 2. state.py - 状态管理

```python
@dataclass
class Session:
    id: str
    status: str  # active, waiting_permission, stopped
    project: str
    branch: str
    working_dir: str
    tmux_session: str
    started_at: datetime
    stopped_at: Optional[datetime]
    dnd_until: Optional[datetime]
    email_thread_id: Optional[str]

@dataclass
class PermissionRequest:
    id: str
    type: str  # permission
    status: str  # pending, approved, denied
    session_id: str
    created_at: datetime
    expires_at: datetime
    screen_hash: str
    request: dict
    resolved_at: Optional[datetime]
    email_thread_id: Optional[str]

    def is_expired(self) -> bool
    def is_pending(self) -> bool

class StateManager:
    def save_session(self, session: Session) -> Path
    def load_session(self, session_id: str) -> Optional[Session]
    def save_request(self, request: PermissionRequest) -> Path
    def load_request(self, request_id: str) -> Optional[PermissionRequest]
    def list_pending_requests() -> list[PermissionRequest]
```

#### 3. email_service.py - 邮件服务

```python
class EmailSender:
    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        in_reply_to: Optional[str] = None
    ) -> str  # 返回 message_id

class EmailReceiver:
    def fetch_unread_replies(self, since_uid: Optional[str] = None) -> list[dict]
    # 返回格式：[{'from': str, 'subject': str, 'body': str, 'in_reply_to': str, 'message_id': str}]
```

#### 4. email_parser.py - 邮件解析

```python
def parse_reply_content(raw_body: str) -> str:
    """
    清理邮件回复内容：
    - 移除引用部分（On ... wrote:, > ...）
    - 移除签名（-- 之后的内容）
    - 返回纯文本
    """

def extract_command(content: str) -> Tuple[str, Optional[str]]:
    """
    提取命令：
    - ('always', request_id) - 批准并设置自动批准
    - ('approve', request_id) - 批准
    - ('deny', request_id) - 拒绝
    - ('status', None) - 状态查询
    - ('custom', command) - 自定义命令
    """
```

#### 5. tmux_controller.py - tmux 控制

```python
class TmuxController:
    def get_current_session(self) -> Optional[str]:
        """获取当前 tmux session 名称"""

    def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
        """向 tmux session 发送按键"""

    def capture_pane(self, session: str, lines: int = 10) -> str:
        """捕获 tmux pane 内容"""

    def get_screen_hash(self, session: str, lines: int = 10) -> str:
        """获取屏幕 hash（用于验证终端状态）"""
```

#### 6. whitelist.py - 白名单检查

```python
def is_whitelisted(tool: str, args: dict[str, Any]) -> bool:
    """
    检查工具/命令是否在白名单中：
    - Read, Glob, Grep, Task → True
    - git status/diff/log/branch → True
    - ls/tree/cat/head/tail → True
    - pytest/npm test/make test → True
    - Edit/Write → False
    - rm/mv/git push → False
    """
```

#### 7. daemon.py - 守护进程

```python
class Daemon:
    def start(self):
        """启动主循环"""

    def stop(self):
        """停止守护进程"""

    def _poll_and_process(self):
        """轮询邮件并处理"""

    def _process_reply(self, reply: dict):
        """处理单个邮件回复"""

    def _handle_approve(self, request_id: Optional[str]):
        """处理批准命令"""

    def _handle_deny(self, request_id: Optional[str]):
        """处理拒绝命令"""

    def _handle_status(self, reply: dict):
        """处理状态查询"""

    def _handle_custom_command(self, command: str):
        """处理自定义命令注入"""
```

#### 8. hooks/ - Claude Code Hooks

**session_start.py**:
- 读取 stdin 获取 hook 输入
- 获取环境信息（tmux session, git branch, 工作目录）
- 创建 Session 对象并保存
- 发送会话启动邮件

**permission_request.py**:
- 读取 stdin 获取 tool 和 args
- 检查白名单 → 自动批准
- 创建 PermissionRequest 对象并保存
- 发送审批邮件
- 不阻塞，立即退出（让终端显示审批提示）

**stop.py**:
- 读取 session_id
- 更新 Session 状态为 stopped
- 捕获终端输出
- 发送任务完成邮件

## 开发环境设置

### 1. 克隆仓库

```bash
git clone https://github.com/your-repo/claude-remote-control.git
cd claude-remote-control
```

### 2. 创建虚拟环境

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

### 3. 安装开发依赖

```bash
pip install -e ".[dev]"
```

### 4. 安装 pre-commit hooks（可选）

```bash
pip install pre-commit
pre-commit install
```

### 5. 运行测试

```bash
# 运行所有测试
pytest

# 运行特定测试
pytest tests/test_config.py

# 运行并查看覆盖率
pytest --cov=claude_remote_control

# 详细输出
pytest -v
```

### 6. 代码格式化

```bash
# 使用 black 格式化
black src/ tests/

# 使用 isort 排序导入
isort src/ tests/

# 检查代码风格
flake8 src/ tests/
```

## 测试指南

### 关键测试（必须通过）

> **⚠️ 重要：以下测试对系统稳定性至关重要，绝不能跳过或禁用！**

#### test_cli_start.py - Daemon 进程管理

**文件:** `tests/test_cli_start.py`

这个测试验证 `claude-remote-control start` 命令能够正确清理所有旧的 daemon 进程。

**为什么重要：**
1. **防止多个 daemon 同时运行** - 多个 daemon 会导致竞争条件
2. **避免邮件重复处理** - 每个 daemon 都会轮询邮件，可能导致同一邮件被处理多次
3. **确保系统可预测性** - 只有一个 daemon 才能保证行为一致

**测试内容：**
- 多次运行 start 命令后，应该只有 1 个 daemon
- 孤儿 daemon（从崩溃中恢复）能被正确清理

**如果此测试失败：**
- 检查 `cli.py` 中的进程清理逻辑
- 检查 `pgrep -f "claude-remote-control start"` 是否能正确匹配进程
- 不要发布代码，直到测试通过

### 测试结构

```
tests/
├── test_cli.py              # CLI 命令测试
├── test_config.py           # 配置加载测试
├── test_daemon.py           # 守护进程测试
├── test_email_service.py    # 邮件服务测试
├── test_email_parser.py     # 邮件解析测试
├── test_tmux_controller.py  # tmux 控制测试
├── test_whitelist.py        # 白名单测试
├── test_state.py            # 状态管理测试
├── test_logging_config.py   # 日志配置测试
├── test_integration.py      # 集成测试
└── test_project_structure.py # 项目结构测试
```

### 测试原则

1. **TDD（测试驱动开发）**：
   - 先写失败的测试
   - 实现功能使测试通过
   - 重构代码

2. **单元测试**：
   - 每个函数/方法都有对应的测试
   - 使用 mock 隔离外部依赖（SMTP, IMAP, tmux）

3. **集成测试**：
   - 测试完整的业务流程
   - 验证模块间的协作

4. **覆盖率**：
   - 目标：>90% 代码覆盖率
   - 关键路径：100% 覆盖

### 运行测试

```bash
# 运行所有测试
pytest

# 运行特定文件
pytest tests/test_email_service.py

# 运行特定测试函数
pytest tests/test_email_service.py::test_send_email

# 详细输出
pytest -v

# 显示 print 输出
pytest -s

# 覆盖率报告
pytest --cov=claude_remote_control --cov-report=html

# 只运行快速测试
pytest -m "not slow"
```

### 编写测试

#### 示例 1：单元测试

```python
# tests/test_whitelist.py
from claude_remote_control.whitelist import is_whitelisted

def test_read_tool_whitelisted():
    """测试 Read 工具在白名单中"""
    assert is_whitelisted("Read", {"file_path": "/tmp/test.txt"}) == True

def test_bash_git_push_not_whitelisted():
    """测试 git push 不在白名单中"""
    assert is_whitelisted("Bash", {"command": "git push"}) == False
```

#### 示例 2：使用 Mock

```python
# tests/test_email_service.py
from unittest.mock import MagicMock, patch
from claude_remote_control.email_service import EmailSender
from claude_remote_control.config import EmailConfig

def test_send_email():
    """测试邮件发送"""
    config = EmailConfig(
        smtp_host="smtp.test.com",
        smtp_port=465,
        imap_host="imap.test.com",
        imap_port=993,
        user="test@test.com",
        password="password"
    )

    with patch('smtplib.SMTP_SSL') as mock_smtp:
        mock_instance = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_instance

        sender = EmailSender(config)
        msg_id = sender.send_email(
            to="test@test.com",
            subject="Test Subject",
            body="Test Body"
        )

        # 验证 send_message 被调用
        mock_instance.send_message.assert_called_once()

        # 验证返回了 message_id
        assert msg_id is not None
```

#### 示例 3：集成测试

```python
# tests/test_integration.py
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from claude_remote_control.state import StateManager, Session, PermissionRequest

def test_full_permission_flow():
    """测试完整的权限审批流程"""
    with tempfile.TemporaryDirectory() as tmpdir:
        state_manager = StateManager(Path(tmpdir))

        # 1. 创建会话
        session = Session(
            id="session_001",
            status="active",
            project="test",
            branch="main",
            working_dir="/tmp/test",
            tmux_session="test-tmux",
            started_at=datetime.now(timezone.utc)
        )
        state_manager.save_session(session)

        # 2. 创建权限请求
        request = PermissionRequest(
            id="perm_001",
            type="permission",
            status="pending",
            session_id="session_001",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc),
            screen_hash="abc123",
            request={"tool": "Bash", "command": "rm test.txt"}
        )
        state_manager.save_request(request)

        # 3. 验证请求可加载
        loaded = state_manager.load_request("perm_001")
        assert loaded is not None
        assert loaded.status == "pending"

        # 4. 模拟批准
        loaded.status = "approved"
        state_manager.save_request(loaded)

        # 5. 验证状态更新
        approved = state_manager.load_request("perm_001")
        assert approved.status == "approved"
```

## 代码规范

### 代码风格

- 遵循 PEP 8
- 使用 Black 格式化（行长 88）
- 使用 isort 排序导入
- 使用 f-string 格式化字符串

### 类型注解

```python
# 推荐
def get_current_session(self) -> Optional[str]:
    ...

def send_keys(self, session: str, keys: str, enter: bool = True) -> bool:
    ...

# 不推荐
def get_current_session(self):
    ...
```

### 文档字符串

```python
def send_email(
    self,
    to: str,
    subject: str,
    body: str,
    in_reply_to: Optional[str] = None
) -> str:
    """
    发送邮件并返回 message ID。

    Args:
        to: 收件人邮箱地址
        subject: 邮件主题
        body: 邮件正文（纯文本）
        in_reply_to: 回复的邮件 ID（用于线程关联）

    Returns:
        str: 邮件的 Message-ID

    Raises:
        smtplib.SMTPException: 邮件发送失败
    """
    ...
```

### 错误处理

```python
# 推荐：明确捕获异常
try:
    config = load_config(config_path)
except FileNotFoundError:
    logger.error(f"Config file not found: {config_path}")
    sys.exit(1)
except json.JSONDecodeError as e:
    logger.error(f"Invalid JSON in config file: {e}")
    sys.exit(1)

# 不推荐：捕获所有异常
try:
    config = load_config(config_path)
except Exception:
    pass  # 静默失败
```

### 日志记录

```python
import logging

logger = logging.getLogger(__name__)

# 使用不同级别
logger.debug("详细调试信息")
logger.info("一般信息")
logger.warning("警告信息")
logger.error("错误信息")

# 包含上下文
logger.info(f"Session {session_id} started by {user}")
logger.error(f"Failed to send email: {e}", exc_info=True)
```

## 贡献指南

### 提交 Issue

1. 检查是否已有相同 Issue
2. 使用清晰的标题描述问题
3. 提供复现步骤
4. 提供环境信息（Python 版本、操作系统等）
5. 附上相关日志

### 提交 Pull Request

1. Fork 仓库
2. 创建功能分支：`git checkout -b feature/your-feature`
3. 编写代码和测试
4. 运行测试：`pytest`
5. 格式化代码：`black . && isort .`
6. 提交代码：`git commit -m "feat: add your feature"`
7. 推送分支：`git push origin feature/your-feature`
8. 创建 Pull Request

### 提交信息规范

使用 [Conventional Commits](https://www.conventionalcommits.org/)：

```
<type>(<scope>): <subject>

<body>

<footer>
```

**type**:
- `feat`: 新功能
- `fix`: 修复 bug
- `docs`: 文档更新
- `test`: 测试相关
- `refactor`: 重构
- `chore`: 构建/工具相关

**示例**:
```
feat(email): add support for Gmail OAuth2

- Add OAuth2 authentication for Gmail
- Update email_service.py to support both password and OAuth2
- Add tests for OAuth2 flow

Closes #123
```

### 代码审查

每个 PR 需要至少 1 个审查者批准。审查重点：

1. **功能正确性**：代码是否实现了预期功能
2. **测试覆盖率**：是否有足够的测试
3. **代码质量**：是否符合代码规范
4. **性能影响**：是否有性能问题
5. **安全性**：是否存在安全风险

## 发布流程

### 1. 版本号管理

遵循 [Semantic Versioning](https://semver.org/)：

- `MAJOR.MINOR.PATCH`
- `MAJOR`: 不兼容的 API 变更
- `MINOR`: 向后兼容的功能新增
- `PATCH`: 向后兼容的问题修复

### 2. 发布步骤

```bash
# 1. 更新版本号
# 编辑 pyproject.toml 中的 version

# 2. 更新 CHANGELOG.md
# 记录本次发布的变更

# 3. 创建标签
git tag -a v0.2.0 -m "Release v0.2.0"
git push origin v0.2.0

# 4. 构建分发包
python -m build

# 5. 上传到 PyPI
twine upload dist/*

# 6. 创建 GitHub Release
# 在 GitHub 界面创建 Release，附上 CHANGELOG
```

### 3. CHANGELOG.md 示例

```markdown
# Changelog

## [0.2.0] - 2025-02-13

### Added
- 支持勿扰模式
- 添加状态查询命令

### Fixed
- 修复邮件解析时签名未正确移除的问题
- 修复 daemon 重启后状态恢复失败的问题

### Changed
- 优化白名单检查性能
- 改进错误提示信息

## [0.1.0] - 2025-02-10

### Added
- 初始版本发布
- 支持基本的远程审批功能
- 支持 QQ 邮箱和 Gmail
```

## 调试技巧

### 1. 本地测试 Hooks

```bash
# 模拟 SessionStart hook 输入
echo '{"session_id": "test"}' | python src/claude_remote_control/hooks/session_start.py

# 模拟 PermissionRequest hook 输入
echo '{"tool": "Bash", "args": {"command": "rm test.txt"}, "session_id": "test"}' | \
  python src/claude_remote_control/hooks/permission_request.py
```

### 2. 调试 Daemon

```python
# 在 daemon.py 中添加断点
import pdb; pdb.set_trace()

# 或使用 ipdb
import ipdb; ipdb.set_trace()
```

### 3. 查看状态文件

```bash
# 查看会话状态
cat ~/.claude-remote-control/sessions/session_*.json | python -m json.tool

# 查看权限请求
cat ~/.claude-remote-control/requests/perm_*.json | python -m json.tool
```

### 4. 测试邮件发送

```python
# 创建测试脚本
from claude_remote_control.config import load_config, get_config_path
from claude_remote_control.email_service import EmailSender

config = load_config(get_config_path())
sender = EmailSender(config.email)

msg_id = sender.send_email(
    to=config.email.user,
    subject="Test Email",
    body="This is a test email from claude-remote-control"
)

print(f"Email sent with message ID: {msg_id}")
```

### 5. 测试 tmux 控制

```python
from claude_remote_control.tmux_controller import TmuxController

tmux = TmuxController()

# 获取当前 session
session = tmux.get_current_session()
print(f"Current session: {session}")

# 捕获屏幕
output = tmux.capture_pane(session, lines=10)
print(f"Screen output:\n{output}")

# 获取 hash
hash = tmux.get_screen_hash(session)
print(f"Screen hash: {hash}")
```

## 性能优化

### 1. 减少磁盘 I/O

```python
# 不推荐：频繁读取文件
for request_id in request_ids:
    request = self.state_manager.load_request(request_id)
    ...

# 推荐：批量加载
requests = [self.state_manager.load_request(rid) for rid in request_ids]
```

### 2. 缓存配置

```python
# 不推荐：每次都加载配置
def send_email(self):
    config = load_config(get_config_path())
    ...

# 推荐：初始化时加载一次
class EmailSender:
    def __init__(self, config: Config):
        self.config = config
```

### 3. 异步处理（未来优化）

```python
# 使用 asyncio 异步处理邮件
import asyncio

async def poll_emails(self):
    while self.running:
        replies = await self.email_receiver.fetch_unread_replies_async()
        for reply in replies:
            await self._process_reply_async(reply)
        await asyncio.sleep(self.config.poll_interval)
```

## 安全最佳实践

### 1. 敏感信息处理

```python
# 不要在日志中记录密码
logger.info(f"Connecting to SMTP server: {config.email.user}")  # OK
logger.info(f"Password: {config.email.password}")  # 危险！
```

### 2. 文件权限

```python
# 设置配置文件权限为 600
os.chmod(config_path, 0o600)

# 设置目录权限为 700
os.chmod(config_dir, 0o700)
```

### 3. 输入验证

```python
# 验证邮件发件人
if from_addr not in self.config.trusted_senders:
    logger.warning(f"Ignoring email from untrusted sender: {from_addr}")
    return
```

### 4. SQL 注入防护（如果使用数据库）

```python
# 使用参数化查询
cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))

# 不要使用字符串拼接
cursor.execute(f"SELECT * FROM sessions WHERE id = '{session_id}'")  # 危险！
```

## 常见问题

### 1. 如何添加新的邮件命令？

1. 在 `email_parser.py` 中添加命令提取逻辑
2. 在 `daemon.py` 中添加命令处理函数
3. 添加单元测试

### 2. 如何支持新的邮件服务商？

1. 在 `cli.py` 的 setup 命令中添加预设配置
2. 测试 SMTP/IMAP 连接

### 3. 如何自定义白名单？

1. 编辑 `whitelist.py` 中的 `WHITELISTED_COMMANDS` 和 `DANGEROUS_COMMANDS`
2. 添加测试验证新规则
3. 重新安装包

## 相关资源

- [Claude Code Documentation](https://docs.anthropic.com/claude/docs/claude-code)
- [Python Email Library](https://docs.python.org/3/library/email.html)
- [tmux Manual](https://man7.org/linux/man-pages/man1/tmux.1.html)
- [Click Documentation](https://click.palletsprojects.com/)

## 联系方式

- GitHub Issues: https://github.com/your-repo/claude-remote-control/issues
- Email: your-email@example.com

## Hooks 格式更新（2025-02-13）

### 新格式说明

Claude Code 已更新 hooks 配置格式，使用 `matchers` 来过滤工具触发。

#### 旧格式（已弃用）
```json
{
  "hooks": {
    "SessionStart": [
      {"command": "/path/to/session_start.py"}
    ],
    "PermissionRequest": [
      {"command": "/path/to/permission_request.py"}
    ],
    "Stop": [
      {"command": "/path/to/stop.py"}
    ]
  }
}
```

#### 新格式（当前）
```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {"type": "command", "command": "/path/to/session_start.py"}
        ]
      }
    ],
    "PermissionRequest": [
      {
        "matcher": ".*",  // 正则表达式，匹配所有工具
        "hooks": [
          {"type": "command", "command": "/path/to/permission_request.py"}
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {"type": "command", "command": "/path/to/stop.py"}
        ]
      }
    ]
  }
}
```

### Matcher 说明

- `matcher` 字段使用正则表达式来匹配工具名
- `".*"` 匹配所有工具（Bash, Edit, Write, Read 等）
- `"Bash|Write|Edit"` 只匹配这些工具
- 不需要 matcher 的事件：SessionStart, Stop

### 迁移指南

如果你使用了旧格式的 hooks，需要手动更新 `~/.claude/settings.json`：

1. 备份现有配置
   ```bash
   cp ~/.claude/settings.json ~/.claude/settings.json.bak
   ```

2. 运行修复脚本
   ```bash
   python src/claude_remote_control/hooks/install.py
   ```

3. 验证格式
   ```bash
   claude -c
   ```

### 参考

- [Claude Code Hooks Documentation](https://code.claude.com/docs/en/hooks)
- [Hooks Format Guide](https://claude.com/blog/how-to-configure-hooks)

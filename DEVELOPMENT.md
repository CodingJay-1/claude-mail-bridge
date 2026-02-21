# Claude Remote Control - 开发文档

本文档面向开发者，介绍项目架构、开发环境、测试和贡献指南。

## 架构设计

### 整体架构

```
┌─────────────────────────────────────────┐
│              claude-remote-control CLI                   │
│  Commands: start | stop | status | dnd <duration>       │
└─────────────────────────────────────────┘
                           │
                    Unix Socket IPC
                           ↓
┌─────────────────────────────────────────┐
│              邮件审批服务 (daemon)                  │
│  - 前台运行，tmux 中可见日志                              │
│  - 每 1 分钟轮询 IMAP                                    │
│  - 处理邮件回复 → 更新状态文件 / 注入 tmux 命令           │
│  - 定时清理过期文件                                      │
│  - 从状态文件恢复未处理请求                              │
└─────────────────────────────────────────┘
                           ↑
                    读取/写入状态文件
┌─────────────────────────────────────────┐
│              ~/.claude-remote-control/                   │
│  - sessions/    会话状态                                 │
│  - requests/    权限请求                                 │
│  - config.json  配置文件                                 │
│  - daemon.log   日志文件                                 │
└─────────────────────────────────────────┘
                           ↓
                    Claude Code hooks 读写
┌─────────────────────────────────────────┐
│                    Claude Code Hooks                     │
│  - SessionStart  → 创建会话文件 + 发 Start 邮件          │
│  - PermissionRequest → 危险命令检测 + 发审批邮件           │
│  - Stop  → 发完成邮件 + 更新会话状态                      │
└─────────────────────────────────────────┘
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

## 核心模块说明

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
    type: str  # permission, task_complete
    status: str  # pending, approved, denied
    session_id: str
    created_at: datetime
    expires_at: datetime
    screen_hash: str
    request: dict
    resolved_at: Optional[datetime]
    email_thread_id: Optional[str]
```

#### 3. daemon.py - 守护进程

主循环：
- 每 `poll_interval` 秒轮询 IMAP
- 获取未读邮件
- 解析邮件内容提取命令
- 更新状态文件或发送 tmux 命令
- 定期清理过期文件

#### 4. email_service.py - 邮件服务

EmailSender 类：
- `send_email()` - 发送邮件，返回 message_id
- 使用 SMTP SSL 加密连接

#### 5. email_parser.py - 邮件解析

`parse_reply_content()` - 清理邮件回复内容：
- 移除引用部分（`On ... wrote:`, `> ...`）
- 移除签名（`--` 之后的内容）
- 提取命令：`('approve', request_id)`, `('deny', request_id)`, `('status', None)`, `('custom', command)`

#### 6. tmux_controller.py - tmux 控制

TmuxController 类：
- `get_current_session()` - 获取当前 tmux session 名称
- `send_keys()` - 向 tmux session 发送按键
- `capture_pane()` - 捕获 tmux pane 内容（用于验证终端状态）
- `get_screen_hash()` - 计算屏幕内容 hash（用于验证）

#### 7. danger.py - 危险命令检测（v0.4.0 新增）

```python
# 危险命令模式（正则表达式）
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',     # 递归强制删除从根
    r'rm\s+-rf\s+~',     # 递归强制删除从家
    r'>\s*/dev/',        # 重定向到 /dev/ 设备
    r'mkfs',             # 文件系统格式化命令
    r'dd\s+if=',         # dd 命令读取输入文件（潜在危险）
]

def is_dangerous_command(command: str) -> bool:
    """检查命令是否为危险命令。

    Args:
        command: 要检查的命令字符串

    Returns:
        True: 命令匹配危险模式，False: 否
    """
    if not isinstance(command, str):
        return False

    if not command:
        return False

    for pattern in DANGEROUS_COMMANDS:
        try:
            if re.search(pattern, command, re.IGNORECASE):
                return True
        except re.error as e:
            logger.warning(f"Invalid regex pattern: {pattern}, error: {e}")

    return False
```

检测逻辑：
- 仅在 Bash 命令时检测危险模式
- 非危险命令返回 True
- 使用 `re.IGNORECASE` 实现大小写不敏感
- 空、None、非字符串输入返回 False
- 对无效的 regex 模式有错误处理（记录警告）

#### 8. permission_request.py - 权限请求 Hook

功能（从 v0.4.0 开始）：
1. **危险命令检测**：在 Bash 命令时调用 `is_dangerous_command()`
2. **邮件警告**：危险命令的邮件主题包含 "Note: ⚠️ High Risk" 标记
3. **简化流程**：不再有白名单检查逻辑

#### 9. batch_sender.py - 批量邮件发送

批量处理功能：
- 等待所有请求写入后批量发送一封邮件
- 检测批量请求中是否有危险命令
- 邮件主题包含警告标记

## 安全考虑

### 已实现的安全措施

1. **配置文件权限 600**：防止其他用户读取授权码
2. **发件人验证**：只接受 `trusted_senders` 中邮箱的回复
3. **请求验证**：
   - 请求必须处于 `pending` 状态
   - 请求未过期（2 小时有效期）
   - 屏幕 hash 匹配（确保终端仍在等待审批）
4. **SSL/TLS 加密**：SMTP/IMAP 使用加密连接
5. **输入净化**：邮件解析时的输入清理
6. **危险命令检测**：自动检测危险命令模式

### 安全最佳实践

1. **使用授权码**：不要使用邮箱登录密码
2. **设置权限**：确保 `~/.claude-remote-control/` 目录权限为 700
3. **定期检查**：定期查看 `daemon.log` 确认无异常活动

## 数据流

#### 权限审批流程

```
1. Claude 请求权限 (PermissionRequest hook)
   ↓
2. Hook 检查危险命令
   ↓
3. 创建请求文件 (status: pending, expires_at: now+2h)
   ↓
4. 发送审批邮件
   ↓
5. 用户终端显示 [y/n/a]
   ↓
6. 用户操作（任一）
   ↓
7. Hook 更新请求文件 (status: approved/denied)
   ↓
8. 用户邮件回复 "approve"/"deny"
   ↓
9. daemon 收到邮件
   ↓
10. daemon 解析命令 → tmux send-keys
   ↓
11. Hook 收到 tmux 命令
   ↓
12. Hook 执行命令 → 更新请求文件 (status: approved + resolved_at)
```

#### 任务完成通知流程

```
1. Claude 完成任务
   ↓
2. Hook 发送完成邮件（包含终端输出）
   ↓
3. daemon 收到邮件
   ↓
4. daemon 解析命令
   ↓
5. 用户邮件回复包含新命令
   ↓
6. daemon 发送 tmux 命令
```

## 项目结构

```
claude-remote-control/
├── src/claude_remote_control/
│   ├── __init__.py
│   ├── cli.py                    # CLI 入口（setup, start, stop, status, dnd）
│   ├── config.py                 # 配置管理（Config, EmailConfig, load_config）
│   ├── daemon.py                 # 守护进程主逻辑
│   ├── email_service.py          # 邮件服务（EmailSender）
│   ├── email_parser.py           # 邮件解析（parse_reply_content, extract_command）
│   ├── tmux_controller.py        # tmux 控制（TmuxController）
│   ├── danger.py                # 危险命令检测（v0.4.0 新增）
│   ├── state.py                  # 状态管理（Session, PermissionRequest, StateManager）
│   ├── logging_config.py         # 日志配置
│   └── hooks/                    # Claude Code hooks
│       ├── install.py            # hooks 安装器
│       ├── session_start.py      # SessionStart hook
│       ├── permission_request.py # PermissionRequest hook
│       └── stop.py               # Stop hook
├── tests/                        # 测试文件
├── docs/
│   ├── design.md                 # 设计文档
│   ├── plans/                    # 实现计划
│   ├── migration-to-v0.4.0.md # 迁移指南（v0.4.0 新增）
│   ├── README.md                 # 用户文档
│   ├── DEVELOPMENT.md            # 本文档
│   └── CHANGELOG.md             # 变更日志
├── pyproject.toml                # 项目配置
└── README.md                     # 用户文档
```

## 开发环境设置

### 1. 克隆仓库

```bash
git clone https://github.com/your-repo/claude-remote-control.git
cd claude-remote-control
```

### 2. 创建虚拟环境

```bash
# 使用 venv
python -m venv venv

# 或使用 virtualenv
python -m virtualenv venv

# 激活虚拟环境
# Linux/Mac
source venv/bin/activate

# Windows
venv\Scripts\activate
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

# 运行特定测试文件
pytest tests/test_danger.py

# 查看覆盖率
pytest --cov=claude_remote_control
```

## 测试指南

### 关键测试（必须通过）

⚠️ **重要**：以下测试对系统稳定性至关重要，绝不能跳过或禁用！

#### test_danger.py（危险命令检测）

```python
# 测试危险命令检测
pytest tests/test_danger.py -v

# 测试用例覆盖：
- 空字符串、None、非字符串输入
- 危险命令（rm -rf /, rm -rf ~, > /dev/, mkfs, dd if=）
- 安全命令（git status, ls -la, echo hello）
- 大小写不敏感匹配
- 部分匹配（sudo rm -rf /some/path 应该匹配）
```

#### test_integration.py（集成测试）

```python
# 测试完整的权限审批流程
pytest tests/test_integration.py -v
```

#### test_daemon.py（守护进程）

```python
# 测试守护进程启动和停止
pytest tests/test_daemon.py -v
```

### 测试覆盖率目标

- 目标：90% 代码覆盖率
- 当前状态：使用 `pytest --cov=claude_remote_control` 查看

### 运行特定文件

```bash
# 运行特定测试模块
pytest tests/test_danger.py tests/test_email_parser.py -v

# 查看特定测试函数
pytest tests/test_integration.py::test_full_permission_flow -v
```

## 代码规范

### 使用 Black 格式化

```bash
# 格式化所有代码
black src/ tests/

# 检查格式化结果
black --check src/ tests/

# 自动修复格式问题
black src/ tests/
```

### 使用 isort 排序导入

```bash
# 检查导入排序
isort --check-only src/ tests/

# 自动修复导入排序
isort src/ tests/
```

### 代码格式化

```python
# 推荐：使用 Black + isort
black src/ tests/ && isort src/ tests/

# 或使用 pre-commit 自动化（推荐）
pip install pre-commit black isort
pre-commit install
```

### PEP 8 遵循

- 使用类型提示（typing 模块）
- 遵循 Python 命名约定
- 文档字符串使用双引号
- 最大行长度不超过 100 字符
- 导入按标准库 → 第三方库 → 本地模块

## 危险命令检测测试（v0.4.0 新增）

### 测试危险命令检测模块

```python
# 确保 danger.py 模块正常工作
pytest tests/test_danger.py -v

# 测试所有危险模式
pytest tests/test_danger.py::TestDangerousCommands -v
```

### 调试危险命令检测

```python
# 如果测试失败，可以手动测试
python3 -c "
from claude_remote_control.danger import is_dangerous_command

# 测试危险命令
print('Test dangerous commands:')
print('  rm -rf / :', is_dangerous_command('rm -rf / '))
print('  rm -rf ~ :', is_dangerous_command('rm -rf ~ '))
print(' echo test > /dev/null :', is_dangerous_command('echo test > /dev/null '))
print(' mkfs.ext4 /dev/sda :', is_dangerous_command('mkfs.ext4 /dev/sda'))
print(' dd if=/dev/zero of=/dev/sda :', is_dangerous_command('dd if=/dev/zero of=/dev/sda'))

# 测试安全命令
print()
print('Test safe commands:')
print(' git status :', is_dangerous_command('git status'))
print(' ls -la :', is_dangerous_command('ls -la'))
print(' echo hello :', is_dangerous_command('echo hello'))
"
```

### 集成测试中的危险命令检测

```python
# 集成测试现在应该包含危险命令检测
pytest tests/test_integration.py -v

# 查看是否有相关的危险命令测试
grep -n "dangerous" tests/test_integration.py
```

## 白名单机制移除（v0.4.0）

### 重要变更

从 v0.4.0 开始，项目级白名单机制已移除：
- 删除了 `whitelist.py` 模块
- 删除了 `is_whitelisted()` 函数
- 权限请求 Hook 不再检查白名单
- 用户需要使用 Claude Code 原生的 `autoApproveTools` 配置

### 更新的权限流程（v0.4.0）

```
Claude 请求权限 (PermissionRequest hook)
   ↓
1. Hook 检查是否为 Bash 命令
   ↓
2. 调用 `is_dangerous_command(command)` 检测危险模式
   ↓
3. 创建请求文件
   ↓
4. 根据检测结果决定邮件主题：
      - 危险命令：添加 "Note: ⚠️ High Risk" 标记
      - 安全命令：正常主题
   ↓
5. 发送审批邮件
   ↓
6. 用户操作（终端/邮件）
```

### 迁移注意事项

如果有旧代码依赖白名单功能：
1. 更新 `permission_request.py` 移除 `is_whitelisted()` 调用
2. 更新 `batch_sender.py` 移除白名单相关逻辑
3. 更新 `tests/` 移除或更新白名单测试

## 相关资源

- [Claude Code Documentation](https://docs.anthropic.com/claude/docs/claude-code)
- [Python Email Library](https://docs.python.org/3/library/email.html)
- [tmux Manual](https://man7.org/linux/man-pages/man1/tmux.1.html)
- [Click Documentation](https://click.palletsprojects.com/)

## 代码规范

### 使用 Black 格式化

```bash
# 格式化所有代码
black src/ tests/

# 检查格式化结果
black --check src/ tests/

# 自动修复格式问题
black src/ tests/
```

### 使用 isort 排序导入

```bash
# 检查导入排序
isort --check-only src/ tests/

# 自动修复导入排序
isort src/ tests/
```

## 贡献指南

### 提交 Issue

1. 检查是否已有相同 Issue
2. 使用清晰的标题描述问题
3. 提供复现步骤（如果需要）
4. 包含环境信息（Python 版本、操作系统）

### 提交 Pull Request

1. Fork 仓库
2. 创建功能分支：`git checkout -b feature/your-feature`
3. 提交代码并推送：`git push origin feature/your-feature`
4. 在 GitHub 创建 Pull Request

### 代码审查原则

- 遵循现有代码风格
- 使用描述性变量名
- 添加必要的注释（不要过度注释）
- 考虑边界情况和错误处理

### 发布流程

1. 运行所有测试确保通过
2. 更新版本号
3. 创建 Git 标签
4. 合并到主分支
5. 更新 CHANGELOG.md

## 常见问题

### 1. 如何添加新的危险命令模式？

编辑 `src/claude_remote_control/danger.py`，在 `DANGEROUS_COMMANDS` 列表中添加新的正则表达式：

```python
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',
    r'rm\s+-rf\s+~',
    r'>\s*/dev/',
    r'mkfs',
    r'dd\s+if=',
    # 添加你的新模式
]
```

### 2. 邮件主题中的警告标记不显示？

检查：
1. 确认使用的是 v0.4.0 或更新版本
2. 检查 `permission_request.py` 中的邮件主题生成逻辑
3. 确认邮件客户端是否正确渲染特殊字符（⚠️）

### 3. 如何测试危险命令检测？

```bash
# 运行危险命令检测测试
pytest tests/test_danger.py -v

# 手动测试特定模式
python3 -c "
from claude_remote_control.danger import is_dangerous_command

# 测试你的新模式
result = is_dangerous_command('你的测试命令')
print(f'危险检测结果: {result}')
"
```

### 4. 集成测试失败？

检查：
1. 运行测试：`pytest tests/test_integration.py -v`
2. 查看具体失败的测试
3. 检查是否是危险命令检测相关的测试
4. 检查测试环境是否正确（Python 版本、依赖项）

## 性能优化

### 1. 减少磁盘 I/O

```python
# 当前实现
with open(request_file) as f:
    data = json.load(f)

# 优化建议（如果需要）
# - 使用 `json.load()` 一次性读取
# - 或使用流式处理大文件
```

### 2. 优化邮件轮询频率

默认配置 `poll_interval: 60` 秒，可以减少到 30 秒来加快响应速度，但会增加邮箱 API 调用频率。

### 3. 优化日志记录

确保日志文件大小适中，定期清理：
```bash
# 查看日志文件大小
ls -lh ~/.claude-remote-control/daemon.log

# 清理旧日志
tail -1000 ~/.claude-remote-control/daemon.log > ~/.claude-remote-control/daemon.log.tmp
mv ~/.claude-remote-control/daemon.log.tmp ~/.claude-remote-control/daemon.log
```

## 许可证

MIT License - see [LICENSE](LICENSE) for details.

## 致谢

- Inspired by [claude-code-remote](https://github.com/anthropics/claude-code-remote)
- Built with Python's standard library (smtplib, imaplib)
- CLI powered by [Click](https://click.palletsprojects.com/)

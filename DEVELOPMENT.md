# Claude Remote Control - 开发文档

本文档面向开发者，介绍项目架构、开发环境、测试和贡献指南。

## 架构设计

### 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    Claude Code (tmux/终端)                    │
│                                                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │
│  │   Skills    │  │  MCP Tools  │  │   Hooks     │          │
│  │  (行为指南)  │  │ (邮件/状态)  │  │ (事件钩子)  │          │
│  └─────────────┘  └─────────────┘  └─────────────┘          │
└─────────────────────────────────────────────────────────────┘
                           │
                    邮件通信 / 状态文件
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                   Daemon (后台守护进程)                       │
│  - 监听邮件回复，转发给 Claude                                 │
│  - 定时清理过期文件                                           │
└─────────────────────────────────────────────────────────────┘
                           │
                    读取/写入状态文件
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                 ~/.claude-remote-control/                    │
│  - config.json     配置文件                                   │
│  - presence.json   用户在线状态                               │
│  - sessions/       会话状态                                   │
│  - requests/       权限请求                                   │
│  - logs/           日志文件                                   │
└─────────────────────────────────────────────────────────────┘
```

### 核心组件

1. **Skills** - Claude 的行为指南
   - `claude-remote-control-init`: 初始化行为指南
   - `claude-remote-control-wakeup`: 唤醒响应处理
   - `claude-remote-control-team_rules`: 团队通信规则

2. **MCP Servers** - 模型上下文协议服务
   - `presence_system`: 用户在线状态管理
   - `email_system`: 邮件通信
   - `team_system`: 团队成员管理

3. **Hooks** - Claude Code 事件钩子
   - `SessionStart`: 会话启动时触发
   - `PermissionRequest`: 权限请求时触发
   - `Stop`: 会话结束时触发

4. **Daemon** - 后台守护进程
   - 监听 IMAP 邮件
   - 转发回复给 Claude

### 核心设计原则

1. **状态驱动** - Claude 根据用户在线状态采取不同行为
2. **邮件优先** - away 状态下通过邮件通信
3. **安全第一** - 密码通过环境变量配置，敏感信息不存储

## 项目结构

```
claude-remote-control/
├── src/claude_remote_control/
│   ├── __init__.py
│   ├── cli.py                    # CLI 入口
│   ├── cli_teammates.py          # teammates 子命令
│   ├── config.py                 # 配置管理
│   ├── daemon.py                 # 守护进程
│   ├── presence.py               # 状态管理
│   ├── state.py                  # 会话/请求状态
│   ├── email_service.py          # 邮件服务
│   ├── email_parser.py           # 邮件解析
│   ├── tmux_controller.py        # tmux 控制
│   ├── danger.py                 # 危险命令检测
│   ├── attachment_validator.py   # 附件验证
│   ├── paths.py                  # 路径管理
│   ├── constants.py              # 常量定义
│   ├── logging_config.py         # 日志配置
│   └── hooks/                    # Claude Code hooks
│       ├── install.py
│       ├── session_start.py
│       ├── permission_request.py
│       └── stop.py
├── src/claude_remote_control/assets/
│   ├── skills/                   # Claude Code Skills
│   │   ├── claude-remote-control-init/
│   │   ├── claude-remote-control-wakeup/
│   │   └── claude-remote-control-team_rules/
│   └── mcps/                     # MCP Servers
│       ├── presence_system/
│       ├── email_system/
│       └── team_system/
├── tests/                        # 测试文件
├── docs/                         # 文档
├── pyproject.toml
└── README.md
```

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
```

### 3. 安装开发依赖

```bash
pip install -e ".[dev]"
```

### 4. 设置环境变量

```bash
export CRC_SMTP_PASSWORD='your_smtp_password'
```

### 5. 运行测试

```bash
pytest
```

## 配置管理

### 配置文件格式

配置保存在 `~/.claude-remote-control/config.json`：

```json
{
  "crc_email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your_bot@qq.com"
  },
  "receiver_email": "your_personal@gmail.com",
  "receiver_alias": "你的名字",
  "machine_name": "workstation",
  "teammates_mail_list": []
}
```

**注意**：SMTP 密码通过 `CRC_SMTP_PASSWORD` 环境变量配置，不存储在配置文件中。

### Config 类

```python
@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    user: str

    @property
    def password(self) -> str:
        """从环境变量获取密码"""
        return os.environ.get('CRC_SMTP_PASSWORD')

@dataclass
class Config:
    email: EmailConfig
    receiver_email: str = ""
    receiver_alias: str = ""
    machine_name: str = ""
    poll_interval: int = 30
    teammates_mail_list: list = field(default_factory=list)
```

## MCP 服务器

### Presence System

用户在线状态管理：

```python
# mcp__presence_system__get_presence
# 返回 "online" 或 "away"

# mcp__presence_system__set_presence
# 设置 "online" 或 "away"

# mcp__presence_system__set_dnd_mode
# 设置免打扰模式: "off", "on", "fixed", "auto"
```

### Email System

邮件通信：

```python
# mcp__email_system__mail_user_and_wait
# 发送邮件给用户并等待回复

# mcp__email_system__mail_teammates
# 发送邮件给团队成员
```

### Team System

团队成员管理：

```python
# mcp__team_system__add_to_teammates
# mcp__team_system__get_teammates_list
# mcp__team_system__remove_from_teammates
```

## 测试指南

### 运行测试

```bash
# 运行所有测试
pytest

# 运行特定测试
pytest tests/test_danger.py -v

# 查看覆盖率
pytest --cov=claude_remote_control
```

### 关键测试

- `test_danger.py`: 危险命令检测
- `test_email_parser.py`: 邮件解析
- `test_integration.py`: 集成测试
- `test_mcp_*.py`: MCP 服务器测试

## 代码规范

### 格式化

```bash
# 使用 Black 格式化
black src/ tests/

# 使用 isort 排序导入
isort src/ tests/
```

### PEP 8

- 使用类型提示
- 最大行长度 100 字符
- 导入按标准库 → 第三方库 → 本地模块排序

## 危险命令检测

检测危险命令模式：

```python
DANGEROUS_COMMANDS = [
    r'rm\s+-rf\s+/',     # 从根目录删除
    r'rm\s+-rf\s+~',     # 从家目录删除
    r'>\s*/dev/',        # 重定向到设备
    r'mkfs',             # 格式化
    r'dd\s+if=',         # 磁盘写入
]

def is_dangerous_command(command: str) -> bool:
    ...
```

## 相关资源

- [Claude Code Documentation](https://docs.anthropic.com/claude/docs/claude-code)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Click Documentation](https://click.palletsprojects.com/)

## 许可证

MIT License

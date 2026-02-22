# Claude Remote Control

远程控制 Claude Code 的邮件审批服务。当你不在电脑前时，通过邮件批准/拒绝权限请求，远程发送命令，接收任务完成通知。

## 功能特性

- **远程权限审批**：不在电脑前时，通过邮件批准/拒绝 Claude 的权限请求
- **任务完成通知**：Claude 完成任务后发送邮件通知（包含终端输出）
- **双向控制**：回复邮件向 Claude 发送新命令
- **状态查询**：通过邮件查询当前会话状态
- **勿扰模式**：暂停邮件通知，终端手动处理
- **危险命令检测**：检测危险命令并在邮件主题中添加警告标记

## 环境要求

- Python 3.9+
- tmux（Claude Code 必须在 tmux 会话中运行）
- 邮箱账号（支持 QQ 邮箱、Gmail 或自定义 SMTP/IMAP）

## 快速开始

### 1. 安装

```bash
pip install claude-remote-control
```

### 2. 首次配置

运行配置向导：

```bash
claude-remote-control
```

按提示输入：
1. 邮箱地址（用于发送和接收邮件）
2. 选择邮件提供商（QQ 邮箱 / Gmail / 自定义）
3. 授权码或应用密码

配置完成后，hooks 会自动安装到 `~/.claude/settings.json`。

### 3. 启动守护进程

```bash
# 前台运行（推荐，方便查看日志）
claude-remote-control start

# 或后台运行（需要额外配置）
claude-remote-control start &
```

### 4. 在 tmux 中启动 Claude Code

```bash
# 创建 tmux 会话
tmux new -s claude

# 启动 Claude Code
claude
```

此时会收到一封"会话启动"邮件，表示配置成功！

## 使用指南

### 基本工作流程

```
1. Claude 执行安全命令（Read, Glob, git status 等）
   → 自动批准，无需邮件
2. Claude 执行危险命令（Write, Bash rm, git push 等）
   → 发送审批邮件
   → 你在终端看到 [y/n/a] 提示
   → 你可以选择：
      a) 在终端按 y/n 手动审批
      b) 回复邮件 "approve" 或 "deny"
3. Claude 完成任务
   → 发送完成邮件（包含终端输出）
   → 你可以回复邮件发送新命令
```

### 邮件命令

回复 Claude 的邮件时，可以使用以下命令：

| 命令 | 说明 | 示例 |
|------|------|------|
| `approve` | 批准最新的权限请求 | `approve` 或 `approve #perm_abc123` |
| `deny` | 拒绝最新的权限请求 | `deny` 或 `deny #perm_abc123` |
| `status` | 查询当前会话状态 | `status` |
| 其他内容 | 作为新命令发送给 Claude | `继续实现登录功能` |

**注意**：如果邮件包含多个关键词，会按以下优先级处理：
1. `always` - 批准并设置自动批准后续类似操作
2. `approve` - 批准
3. `deny` - 拒绝
4. `status` - 状态查询
5. 其他 - 作为命令注入

### 危险命令检测

**危险命令警告**：
- 当检测到危险命令时，权限请求邮件主题会包含 "Note: ⚠️ High Risk" 标记

**检测到的危险模式**：
- `rm -rf /` - 从根目录递归强制删除
- `rm -rf ~` - 从家目录递归强制删除
- `> /dev/` - 重定向输出到 `/dev/` 设备
- `mkfs` - 文件系统格式化命令
- `dd if=` - 磁盘写入命令

**安全命令**：
- 仍然会通过正常的审批流程处理，只是邮件中没有警告标记

### CLI 命令

```bash
# 交互式配置（首次使用）
claude-remote-control

# 启动守护进程
claude-remote-control start

# 停止守护进程
claude-remote-control stop

# 查看状态
claude-remote-control status

# 开启勿扰模式
claude-remote-control dnd 30m   # 30 分钟
claude-remote-control dnd 2h    # 2 小时

# 关闭勿扰模式
claude-remote-control dnd off
```

### 勿扰模式

开启勿扰模式后：
- **不发送邮件**：会话启动、权限请求、任务完成都不发邮件
- **终端仍可操作**：Claude 仍在终端等待你手动审批
- **适用场景**：在电脑前工作，不想被邮件打扰

```bash
# 开启 1 小时勿扰
claude-remote-control dnd 1h
```

## 配置文件

配置文件位于 `~/.claude-remote-control/config.json`，权限为 600。

```json
{
  "crc_email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your@qq.com",
    "password": "授权码"
  },
  "receiver_email": "your-personal@email.com",
  "poll_interval": 60
}
```

**字段说明**：
- `email`：系统邮箱配置（程序持有，用于发送请求和接收回复）
  - `smtp_host`: SMTP 服务器地址
  - `smtp_port`: SMTP 端口（SSL 通常为 465）
  - `imap_host`: IMAP 服务器地址
  - `imap_port`: IMAP 端口（SSL 通常为 993）
  - `user`: 系统邮箱地址
  - `password`: 授权码或应用密码
- `receiver_email`: 用户邮箱地址（接收请求、发送命令）
- `poll_interval`: 邮件轮询间隔（秒），默认 30

### 常用邮箱配置

**QQ 邮箱**：
```json
{
  "smtp_host": "smtp.qq.com",
  "smtp_port": 465,
  "imap_host": "imap.qq.com",
  "imap_port": 993
}
```

**Gmail**：
```json
{
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 465,
  "imap_host": "imap.gmail.com",
  "imap_port": 993
}
```

**获取授权码**：
- QQ 邮箱：设置 → 账户 → POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV服务 → 生成授权码
- Gmail：Google 账户 → 安全性 → 两步验证 → 应用专用密码

### 重要配置：保存已发送邮件

**QQ 邮箱必须配置**：
登录 QQ 邮箱网页版 → 设置 → 账户 → POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV服务 → **勾选"保存已发送邮件到服务器"**

> **为什么需要这个设置？**
> 程序通过 IMAP 读取已发送邮件的实际 Message-ID 来验证回复邮件的有效性。如果不开启此选项，通过 SMTP 发送的邮件不会同步到 IMAP 已发送文件夹，导致无法正确验证回复。

**其他邮箱**：大多数邮箱（如 Gmail）默认会保存已发送邮件，无需额外配置。

## 文件结构

```
~/.claude-remote-control/
├── config.json           # 配置文件（权限 600）
├── daemon.log            # 守护进程日志
├── sessions/             # 会话状态文件
│   └── session_xxx.json
└── requests/             # 权限请求文件
    └── perm_xxx.json
```

### 配置文件格式

```json
{
  "crc_email": {
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
    "imap_host": "imap.qq.com",
    "imap_port": 993,
    "user": "your@qq.com",
    "password": "authorization_code"
  },
  "receiver_email": "your@qq.com",
  "poll_interval": 60
}
```

### 支持的邮箱提供商

- QQ Mail (smtp.qq.com:465, imap.qq.com:993)
- Gmail (smtp.gmail.com:465, imap.gmail.com:993)
- 自定义 SMTP/IMAP 服务器

### 依赖项

- Python 3.9+
- click >= 8.0 (CLI 框架)
- 标准库：smtplib, imaplib, json, logging, subprocess

### 已知限制

1. **前台模式仅**：守护进程当前仅在前台运行（后台守护进程化计划中）
2. **Unix Socket IPC**：停止命令的 IPC 尚未实现
3. **单用户**：设计为单用户系统
4. **无附件支持**：邮件回复不支持附件
5. **纯文本仅**：邮件正文必须是纯文本（HTML 忽略）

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
4. **勿扰模式**：在电脑前工作时开启勿扰，避免邮件泄露

### 潜在风险

| 风险 | 级别 | 对策 |
|------|------|------|
| 邮件内容泄露 | 低 | 邮件本身不加密，敏感命令需自行判断 |
| 配置文件被读取 | 中 | 文件权限 600，目录权限 700 |
| tmux 会话劫持 | 低 | 需要系统访问权限，属于系统层面问题 |

## 常见问题

### 1. 收不到邮件？

**检查清单**：
- [ ] 守护进程是否启动：`claude-remote-control status`
- [ ] 配置文件是否正确：`cat ~/.claude-remote-control/config.json`
- [ ] 日志是否有错误：`tail -f ~/.claude-remote-control/daemon.log`
- [ ] 是否开启勿扰模式：`claude-remote-control status`
- [ ] 邮箱是否支持 SMTP/IMAP
- [ ] 授权码是否正确

**测试邮件发送**：
```python
# 创建测试脚本 test_email.py
import smtplib
from email.message import EmailMessage

msg = EmailMessage()
msg['From'] = 'your@qq.com'
msg['To'] = 'your@qq.com'
msg['Subject'] = 'Test'
msg.set_content('Test message')

with smtplib.SMTP_SSL('smtp.qq.com', 465) as server:
    server.login('your@qq.com', '授权码')
    server.send_message(msg)
    print('Email sent successfully')
```

### 2. 邮件审批无效？

**可能原因**：
- 请求已过期（超过 2 小时）
- 已经在终端手动审批（screen hash 不匹配）
- 发件人不在 `trusted_senders` 列表
- 邮件格式不正确（被客户端添加了签名/引用）

**解决方法**：
```bash
# 查看请求状态
cat ~/.claude-remote-control/requests/perm_*.json | python -m json.tool

# 查看守护进程日志
tail -20 ~/.claude-remote-control/daemon.log
```

### 3. Claude Code 没有触发 hooks？

**检查 hooks 安装**：
```bash
cat ~/.claude/settings.json | grep -A 10 "hooks"
```

应该看到：
```json
"hooks": {
  "SessionStart": [...],
  "PermissionRequest": [...],
  "Stop": [...]
}
```

**重新安装 hooks**：
```bash
# 重新运行 setup
claude-remote-control

# 选择 "Install Claude Code hooks? [Y/n]: y"
```

### 4. 如何在服务器后台运行？

**使用 systemd（推荐）**：
```bash
# 创建服务文件
sudo nano /etc/systemd/system/claude-remote.service

# 内容：
[Unit]
Description=Claude Remote Control Daemon
After=network.target

[Service]
Type=simple
User=your-username
ExecStart=/usr/bin/claude-remote-control start
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

# 启动服务
sudo systemctl daemon-reload
sudo systemctl enable claude-remote
sudo systemctl start claude-remote
```

**或使用 nohup**：
```bash
nohup claude-remote-control start > /dev/null 2>&1 &
```

### 5. 白名单功能已移除

从 v0.4.0 开始，项目级白名单机制已移除，改用 Claude Code 原生的 `autoApproveTools` 配置。

**需要配置自动批准**：
- 编辑 `~/.claude/settings.json` 添加 `autoApproveTools`：

```json
{
  "autoApproveTools": [
    "Read",
    "Glob",
    "Grep"
  ]
}
```

**可自动批准的工具**：
- `Read` - 读文件
- `Glob` - 文件模式匹配
- `Grep` - 搜索文件内容
- `Task` - 子任务

**仍然需要审批的**：
- `Write` - 写文件
- `Edit` - 编辑文件
- `Bash` - Shell 命令
- 任何匹配危险模式的命令

**详细迁移指南**：请参阅 [Migration Guide](docs/migration-to-v0.4.0.md) 了解如何从旧的白名单配置迁移到新的 `autoApproveTools` 配置。

## 故障排除

### 查看日志

```bash
# 实时查看守护进程日志
tail -f ~/.claude-remote-control/daemon.log

# 查看最近 50 行
tail -50 ~/.claude-remote-control/daemon.log

# 搜索错误
grep ERROR ~/.claude-remote-control/daemon.log
```

### 清理状态文件

```bash
# 清理所有会话和请求
rm -rf ~/.claude-remote-control/sessions/*
rm -rf ~/.claude-remote-control/requests/*

# 清理日志
> ~/.claude-remote-control/daemon.log
```

### 重置配置

```bash
# 删除配置文件
rm ~/.claude-remote-control/config.json

# 重新运行 setup
claude-remote-control
```

## 许可证

MIT License - see [LICENSE](LICENSE) for details.

## 致谢

- Inspired by [claude-code-remote](https://github.com/anthropics/claude-code-remote)
- Built with Python's standard library (smtplib, imaplib)
- CLI powered by [Click](https://click.palletsprojects.com/)

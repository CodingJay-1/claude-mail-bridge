# Bug 004: QQ邮箱 Message-ID 替换问题

**日期**: 2026-02-14
**严重程度**: 高
**状态**: 已修复

---

## 问题描述

用户回复邮件后，daemon 无法正确验证 In-Reply-To 头，导致所有回复被拒绝。

**日志错误**：
```
Ignoring reply to unknown email: <tencent_F5CD7F86F51ADB44E0ACF79692B74DAAD207@qq.c...
```

---

## 根本原因

### 1. Message-ID 不匹配

```
我们生成的 Message-ID:  <177103978302.309650.11054872788726670054@qq.com>
QQ邮箱实际使用的:        <tencent_F5CD7F86F51ADB44E0ACF79692B74DAAD207@qq.com>
用户回复的 In-Reply-To:  <tencent_F5CD7F86F51ADB44E0ACF79692B74DAAD207@qq.com>
```

**QQ 邮箱会替换我们生成的 Message-ID**，使用自己的 `tencent_` 开头的格式。

这是 QQ 邮箱的安全策略，用于防止邮件伪造。

### 2. IMAP Sent 文件夹未同步

即使修复了 Message-ID 获取逻辑，还发现：
- QQ 邮箱默认不会把 SMTP 发送的邮件同步到 IMAP 已发送文件夹
- 需要用户手动开启"保存已发送邮件到服务器"选项

---

## 解决方案

### 1. 从 IMAP Sent 文件夹获取实际 Message-ID

**修改文件**: `email_service.py`

**修改前**:
```python
def send_email(...):
    msg_id = make_msgid(domain=...)  # 自己生成
    msg['Message-ID'] = msg_id
    server.send_message(msg)
    return msg_id  # 返回自己生成的 ID
```

**修改后**:
```python
def send_email(...):
    # 不设置 Message-ID，让邮件服务商生成
    server.send_message(msg)
    # 从 IMAP Sent 文件夹获取实际的 Message-ID
    actual_msg_id = self._get_sent_message_id(subject)
    return actual_msg_id

def _get_sent_message_id(self, subject: str) -> str:
    """从 IMAP Sent 文件夹获取刚发送邮件的实际 Message-ID"""
    # 1. 连接 IMAP
    # 2. 选择 Sent/Sent Messages 文件夹
    # 3. 搜索最近邮件，通过主题匹配
    # 4. 返回实际的 Message-ID
```

### 2. 处理邮件同步延迟

QQ 邮箱同步到 IMAP 有延迟（约 2-5 秒），需要：
- 发送后等待 2 秒
- 重试 5 次，每次间隔 2 秒

### 3. 处理 IMAP 文件夹名称

QQ 邮箱的已发送文件夹名为 `Sent` 或 `Sent Messages`（有空格），需要加引号：
```python
imap.select('"Sent Messages"', readonly=True)
```

### 4. 处理主题编码

IMAP 返回的主题可能是编码格式：
```
Subject: [Claude Code] =?utf-8?b?5rWL6K+V6YKu5Lu2?=
```

需要用 `email.header.make_header` 解码：
```python
from email.header import decode_header, make_header
decoded = str(make_header(decode_header(raw_subject)))
```

---

## 用户配置要求

**QQ 邮箱必须配置**：
登录 QQ 邮箱网页版 → 设置 → 账户 → POP3/IMAP/SMTP 服务 → **勾选"保存已发送邮件到服务器"**

> 如果不开启此选项，SMTP 发送的邮件不会同步到 IMAP 已发送文件夹，导致无法获取 Message-ID。

---

## 测试方法

使用新增的 `test-email` 命令测试：
```bash
claude-remote-control test-email
```

这会：
1. 发送测试邮件到 receiver_email
2. 等待回复
3. 验证发件人和 In-Reply-To 是否正确

---

## 相关文件

- `src/claude_remote_control/email_service.py` - Message-ID 获取逻辑
- `src/claude_remote_control/cli.py` - test-email 命令
- `README.md` - QQ 邮箱配置说明

---

## 经验教训

1. **不要假设邮件头会保持不变** - 邮件服务商可能修改各种头字段
2. **IMAP 和 SMTP 是分离的** - 发送的邮件不一定出现在 IMAP 中
3. **需要考虑同步延迟** - 邮件服务不是实时的
4. **编码问题无处不在** - 主题、发件人等都可能有各种编码格式

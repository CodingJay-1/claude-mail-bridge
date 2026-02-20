# 设计：三个功能改进

**日期**: 2026-02-14
**状态**: 已确认

---

## 1. SINCE 搜索优化

**目标**: 减少 IMAP 搜索范围，只处理最近 1 天的未读邮件

**改动文件**: `email_service.py`

**当前代码** (`email_service.py:93`):
```python
status, messages = imap.search(None, 'UNSEEN')
```

**改进后**:
```python
from datetime import datetime, timedelta

# 计算搜索起始日期
since_date = (datetime.now() - timedelta(days=1)).strftime("%d-%b-%Y")
status, messages = imap.search(None, 'UNSEEN', f'SINCE {since_date}')
```

---

## 2. 双邮箱模式（系统邮箱 + Receiver）

**目标**: 简化配置，明确邮件流向，增强安全性

**邮件流向**:
```
系统邮箱 (SMTP/IMAP)  →  发送请求  →  Receiver 邮箱
        ↑                                   ↓
        └────── 用户回复回到系统邮箱 ←───────┘
```

**安全验证**:
- 只接受来自 `receiver_email` 的回复
- 必须是回复邮件（有 In-Reply-To）

### 2.1 配置结构变化

**config.py - 修改前**:
```python
@dataclass
class Config:
    email: EmailConfig
    trusted_senders: list[str] = field(default_factory=list)
    poll_interval: int = 60
```

**config.py - 修改后**:
```python
@dataclass
class Config:
    email: EmailConfig           # 系统邮箱（SMTP/IMAP）
    receiver_email: str          # 用户邮箱地址（接收请求、发送指令）
    poll_interval: int = 30      # 轮询间隔，改为 30 秒
```

### 2.2 验证逻辑变化

**daemon.py - 修改前**:
```python
if from_addr not in self.config.trusted_senders:
    logger.warning(f"Ignoring reply from untrusted sender: {from_addr}")
    return
```

**daemon.py - 修改后**:
```python
if from_addr != self.config.receiver_email:
    logger.warning(f"Ignoring reply from non-receiver: {from_addr}")
    return
```

### 2.3 CLI Setup 变化

- 移除 `trusted_senders` 列表
- 新增询问 `receiver_email`（用户邮箱地址）
- `poll_interval` 默认值改为 30 秒

---

## 3. Screen Hash 改进

**目标**: 跳过第一行动态内容，提高 hash 稳定性

**改动文件**: `tmux_controller.py`

**当前代码** (`tmux_controller.py:36-39`):
```python
def get_screen_hash(self, session: str, lines: int = 10) -> str:
    output = self.capture_pane(session, lines)
    top_lines = '\n'.join(output.strip().split('\n')[:lines])
    return hashlib.sha256(top_lines.encode()).hexdigest()
```

**改进后**:
```python
def get_screen_hash(self, session: str, lines: int = 11) -> str:
    """Get hash of screen content, skipping first line to avoid dynamic content."""
    output = self.capture_pane(session, lines)
    all_lines = output.strip().split('\n')
    # Skip first line, take next 10 lines (lines 2-11)
    content_lines = all_lines[1:11]
    return hashlib.sha256('\n'.join(content_lines).encode()).hexdigest()
```

---

## 改动文件清单

| 文件 | 改动类型 |
|------|---------|
| `email_service.py` | SINCE 搜索条件 |
| `config.py` | 配置结构（`trusted_senders` → `receiver_email`，`poll_interval` 默认值） |
| `daemon.py` | 发件人验证逻辑 |
| `cli.py` | Setup 命令询问 receiver_email |
| `tmux_controller.py` | Screen hash 计算逻辑 |

---

## 兼容性说明

**配置文件迁移**:
- 旧配置中的 `trusted_senders` 字段将被忽略
- 需要用户重新运行 `setup` 命令或手动添加 `receiver_email` 字段

**IMAP 轮询**:
- 默认间隔从 60s 改为 30s，更及时的响应
- 20s 也是安全范围内，用户可自行调整

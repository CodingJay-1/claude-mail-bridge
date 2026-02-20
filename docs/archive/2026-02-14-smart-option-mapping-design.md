# 设计：智能选项映射

**日期**: 2026-02-14
**状态**: 已确认

---

## 背景与问题

### 原有问题

1. **屏幕哈希检查过于严格**：任何屏幕输出变化都会导致邮件回复被拒绝
2. **固定按键不灵活**：发送固定的 `'1'` 或 `'y'` 无法适应动态选项
3. **tmux session 标识不准确**：使用 session name 可能不唯一

### 新问题

权限请求界面的选项是**动态的**：
- 有时是 "1. Yes, 2. No"
- 有时是 "1. Yes, 2. Yes, and don't ask again, 3. No"
- 选项顺序可能变化

简单地发送固定数字（如 `'1'`）可能选择错误的选项。

---

## 设计方案

### 核心思路

**关键字映射 + 智能查找**

1. 用户邮件回复关键字：`yes`, `no`, `always`
2. daemon 收到回复后，实时捕获屏幕
3. 在屏幕中查找关键字对应的数字（如找到 "2. Yes" 就知道要发送 '2'）
4. 发送对应数字（不加 Enter）

### 优先级

**no > yes > always**

用户回复中包含多个关键字时，按优先级只执行一个。

---

## 详细设计

### 1. 数据模型变更

**Session 模型** (`state.py`):
```python
@dataclass
class Session:
    # ... 原有字段
    tmux_session: str              # session name for debug
    tmux_session_id: Optional[str] # session id (e.g., $35) for internal use
```

**PermissionRequest 模型** (`state.py`):
```python
@dataclass
class PermissionRequest:
    # ... 原有字段
    tmux_session: Optional[str]     # session name for debug
    tmux_session_id: Optional[str]  # session id for internal use
```

### 2. 命令关键字变更

**修改前** (`email_parser.py`):
```python
def extract_command(content: str) -> tuple[str, Optional[str]]:
    if 'approve' in content.lower():
        return 'approve', None
    if 'deny' in content.lower():
        return 'deny', None
    # ...
```

**修改后**:
```python
def extract_command(content: str) -> tuple[str, Optional[str]]:
    content_lower = content.lower()

    # 优先级：no > yes > always
    if 'no' in content_lower:
        return 'no', None
    if 'yes' in content_lower:
        return 'yes', None
    if 'always' in content_lower:
        return 'always', None
    # ...
```

### 3. 智能映射逻辑

**daemon.py 新增方法**:
```python
def _find_option_number(self, screen_content: str, keyword: str) -> Optional[str]:
    """Find the number corresponding to a keyword in screen content.

    Example:
        screen_content contains "1. Yes" → returns '1'
        screen_content contains "2. No" → returns '2'
    """
    import re
    pattern = rf'(\d+)\.\s*{keyword}'
    match = re.search(pattern, screen_content, re.IGNORECASE)
    return match.group(1) if match else None

def _handle_yes(self):
    """Handle yes command with smart mapping."""
    request = self._get_pending_request()
    if not request:
        return

    session = self.state_manager.load_session(request.session_id)
    if not session or not session.tmux_session_id:
        logger.error(f"No tmux session for request {request.id}")
        return

    # 捕获屏幕，查找 "Yes" 对应的数字
    screen_content = self.tmux.capture_pane(session.tmux_session_id, lines=50)
    option_num = self._find_option_number(screen_content, "Yes")

    if not option_num:
        logger.warning(f"Cannot find 'Yes' option in screen")
        return

    # 发送数字（不加 Enter）
    logger.info(f"Found 'Yes' at option {option_num}, sending to {session.tmux_session_id}")
    self.tmux.send_keys(session.tmux_session_id, option_num, enter=False)

    request.status = 'approved'
    self.state_manager.save_request(request)
```

### 4. tmux_controller.py 变更

**新增方法**:
```python
def get_current_session_id(self) -> Optional[str]:
    """Get current tmux session id (e.g., $35)."""
    result = subprocess.run(
        ['tmux', 'display-message', '-p', '#{session_id}'],
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        return result.stdout.strip()
    return None
```

**send_keys 调用**:
```python
# 修改前：enter=True（默认）
self.tmux.send_keys(session, 'y')

# 修改后：enter=False
self.tmux.send_keys(session, option_num, enter=False)
```

### 5. 邮件模板变更

**修改前** (`permission_request.py`):
```
回复 "approve #perm_abc123" 批准
回复 "deny #perm_abc123" 拒绝
```

**修改后**:
```
回复 yes 批准
回复 no 拒绝
回复 always 总是批准（添加到白名单）
```

### 6. 移除屏幕哈希检查

**修改前** (`daemon.py`):
```python
current_hash = self.tmux.get_screen_hash(request.session_id)
if current_hash != request.screen_hash:
    logger.warning(f"Screen hash mismatch, user may have already responded")
    return
```

**修改后**:
```python
# 屏幕哈希检查已移除
# 依靠 is_pending() 和 processed_message_ids 防止重复处理
```

---

## 与原设计的冲突点

| 项目 | 原设计 | 新设计 |
|------|--------|--------|
| 命令关键字 | `approve`, `deny` | `yes`, `no` |
| 按键逻辑 | 固定发送 `'y'`/`'n'` + Enter | 智能查找数字，发送数字（无 Enter） |
| 屏幕哈希 | 必须检查 | 已移除 |
| tmux 标识 | session name | session id（$35） |
| 邮件说明 | "approve #perm_xxx" | "yes / no / always" |

---

## 错误处理

1. **找不到关键字**：记录警告日志，不做任何操作
2. **无法识别的命令**：忽略，记录日志
3. **tmux session 不存在**：记录错误日志

---

## TODO

1. ⚠️ **屏幕内容变化检测**：当用户回复时，权限请求可能已被手动处理，需要更可靠的检测机制
2. 📧 **邮件通知增强**：找不到选项时发送邮件通知用户
3. 🔍 **调试信息**：在日志中记录捕获的屏幕内容片段

---

## 测试计划

1. ✅ 测试 `yes` 命令 - 查找 "Yes" 并发送对应数字
2. ✅ 测试 `no` 命令 - 查找 "No" 并发送对应数字
3. ✅ 测试 `always` 命令 - 添加白名单
4. ✅ 测试优先级 - "no yes" 只执行 no
5. ✅ 测试找不到关键字 - 记录日志，不做操作

---

## 实现文件清单

| 文件 | 改动类型 |
|------|---------|
| `state.py` | 添加 `tmux_session_id` 字段 |
| `tmux_controller.py` | 添加 `get_current_session_id()` 方法 |
| `email_parser.py` | 修改命令提取逻辑（yes/no/always） |
| `daemon.py` | 添加智能映射逻辑，移除屏幕哈希检查 |
| `permission_request.py` | 修改邮件模板，保存 tmux_session_id |
| `session_start.py` | 保存 tmux_session_id |

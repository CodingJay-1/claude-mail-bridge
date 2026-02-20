# 设计方案：custom/status 机制下线

**日期**: 2026-02-16
**状态**: 已确认

## 背景

根据 TODO.md 的规划，需要下线 daemon 对 custom 和 status 两种消息的解析：
- custom 机制下线 - 转向让 claude 主动发邮件与用户沟通
- status 机制下线 - 被 mail me 兼容了

## 影响分析

### status 命令

| 方面 | 影响 |
|------|------|
| 代码逻辑 | **零影响** - `_handle_status` 本来就是空实现 (TODO) |
| 邮件提示 | session_start.py 需要移除该提示 |
| 测试用例 | test_email_parser.py 需要移除相关测试 |

**结论**：只是清理死代码，无实际功能影响。

### custom 命令

| 方面 | 影响 |
|------|------|
| 使用频率 | 几乎不用 - 用户主要用 yes/no/mail_me |
| daemon逻辑 | `_handle_custom_command` 移除 + 修改分支处理 |
| email_parser | 移除 fallback 逻辑，新增 "unknown" 处理 |
| 邮件提示 | session_start.py 需要移除 |

**新增需求**：回复指导邮件功能 - 当用户回复无法识别的内容时，发送邮件列出可用命令。

## 系统架构变化

```
之前:
  邮件回复 → extract_command → (yes/no/always/mail_me/status/custom)
                                          ↓
                                   custom → 直接注入tmux命令

之后:
  邮件回复 → extract_command → (yes/no/always/mail_me) + (unknown)
                                                   ↓              ↓
                                              正常执行      回复指导邮件
```

## 实现细节

### 1. email_parser.py 变更

**当前逻辑**:
```python
def extract_command(content: str) -> Tuple[str, Optional[str]]:
    if 'no' in content_lower:
        return 'no', None
    if 'yes' in content_lower:
        return 'yes', None
    if 'always' in content_lower:
        return 'always', None
    if 'mail me' in content_lower:
        return 'mail_me', None
    if content_lower == 'status':
        return 'status', None          # ← 移除
    return 'custom', content           # ← 改为 unknown
```

**变更后**:
```python
def extract_command(content: str) -> Tuple[str, Optional[str]]:
    if 'no' in content_lower:
        return 'no', None
    if 'yes' in content_lower:
        return 'yes', None
    if 'always' in content_lower:
        return 'always', None
    if 'mail me' in content_lower:
        return 'mail_me', None
    # 不再识别 status 和 custom
    return 'unknown', content
```

### 2. daemon.py 变更

**命令分发逻辑变更**:
```python
# 移除 status 和 custom 分支
if cmd_type == 'yes':
    self._handle_yes(matched_request_id)
elif cmd_type == 'no':
    self._handle_no(matched_request_id)
elif cmd_type == 'always':
    self._handle_always(matched_request_id)
elif cmd_type == 'mail_me':
    self._handle_mail_me(matched_request_id)
elif cmd_type == 'unknown':
    self._handle_unknown_command(reply, matched_request_id)  # 新增
```

**新增方法**:
```python
def _handle_unknown_command(self, reply: dict, request_id: str):
    """回复指导邮件，告知用户可用命令

    发送邮件说明可用命令: yes/no/always/mail_me
    """
```

**移除方法**:
- `_handle_status` (本来就是空的)
- `_handle_custom_command`

### 3. 邮件提示文本变更

**session_start.py 当前提示**:
```
回复 "status" 查询当前状态
回复任意内容发送命令给 Claude
回复 "mail me" 通过邮件与 Claude 沟通
```

**变更后**:
```
回复 "mail me" 通过邮件与 Claude 沟通
```

**permission_request.py** - 无需变更（本来就没提 custom/status）

### 4. 测试用例变更

**需要移除的用例**:
- `test_extract_command_status`

**需要修改的用例**:
- `test_extract_command_custom` → `test_extract_command_unknown`

**新增用例**:
```python
def test_extract_command_unknown():
    """Test that unrecognized content returns 'unknown'"""
    content = "好的，继续"
    cmd = extract_command(content)
    assert cmd == ("unknown", "好的，继续")

def test_extract_command_unknown_english():
    content = "looks good"
    cmd = extract_command(content)
    assert cmd == ("unknown", "looks good")
```

## 风险评估

| 风险 | 等级 | 缓解措施 |
|------|------|----------|
| 用户习惯旧命令 | 低 | 指导邮件会说明新用法 |
| 历史邮件匹配失败 | 无 | matched_request_id 匹配逻辑不变 |
| 遗漏清理代码 | 低 | 搜索 "custom"/"status" 关键字确保完整 |

**不受影响的部分**:
- 权限请求流程 (yes/no/always) - 核心功能
- mail_me 沟通机制 - 新推荐方式
- 邮件匹配逻辑 (`_is_our_email_by_*`) - 不变
- 状态管理 (requests/sessions) - 不变

**回滚策略**: 如果出现问题，只需恢复 email_parser 的 fallback 逻辑即可。

## 涉及文件清单

1. `src/claude_remote_control/email_parser.py` - 命令解析逻辑
2. `src/claude_remote_control/daemon.py` - 命令处理逻辑
3. `src/claude_remote_control/hooks/session_start.py` - 邮件提示文本
4. `tests/test_email_parser.py` - 测试用例

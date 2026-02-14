# 需求：处理多选项（非 Yes/No）的邮件命令

**日期**: 2026-02-14
**状态**: 待评估

---

## 背景

当前邮件命令系统仅支持简单的二元决策：
- `yes` / `no` - 允许/拒绝
- `always` - 允许并添加到白名单
- `status` - 查询状态
- `custom` - 自定义命令（已禁用）

但对于类似这样的场景：
```
❯ 1. writing-plans (推荐)
   2. executing-plans
   3. test-driven-development
   4. Type something
```

用户可能希望通过邮件回复数字（如 "1"）来选择对应选项。

---

## 问题描述

当前 `extract_command()` 函数无法处理数字选项：

```python
# 当前实现 - email_parser.py
def extract_command(content: str) -> Tuple[str, Optional[str]]:
    """Extract command type and argument from cleaned content.

    Priority: no > yes > always > status > custom
    """
    # 只识别文字命令，数字会被当作 custom
    return 'custom', content
```

当用户回复 "1"、"2" 等数字时，系统会将其识别为 `custom` 命令，然后尝试执行（可能导致问题）。

---

## 需求分析

### 场景示例

1. **Claude Code 权限请求**
   ```
   Choose an option:
   1. Allow with restrictions
   2. Allow always
   3. Deny
   ```
   用户回复 "1" 或 "2" 应该触发相应的行为。

2. **多选项配置**
   ```
   Select environment:
   1. Development
   2. Staging
   3. Production
   ```

3. **技能选择**
   ```
   ❯ 1. writing-plans (推荐)
      2. executing-plans
      3. test-driven-development
   ```

---

## 设计选项

### 选项 A: 数字命令类型

添加新的命令类型 `number`：

```python
def extract_command(content: str) -> Tuple[str, Optional[str]]:
    # ... existing checks ...

    # 新增：检查是否是纯数字
    if content.isdigit():
        return 'number', content

    return 'custom', content
```

在 daemon 中添加 `_handle_number_command()`，根据数字和上下文执行对应操作。

**优点**: 简单直接
**缺点**: 数字含义取决于上下文，daemon 需要解析屏幕内容来确定数字对应的操作

---

### 选项 B: 带前缀的数字

要求用户回复带前缀的数字，如 "option 1" 或 "#1"：

```python
if content.startswith('#') or content.startswith('option '):
    number = content.lstrip('#option ')
    if number.isdigit():
        return 'number', number
```

**优点**: 明确区分数字命令和其他内容
**缺点**: 增加用户输入负担

---

### 选项 C: 语义化命令

不使用数字，使用语义化的命令：

- `allow` / `approve` - 允许
- `deny` / `reject` - 拒绝
- `skip` - 跳过

**优点**: 清晰明确
**缺点**: 需要改造调用方的 UI

---

### 选项 D: 上下文感知

daemon 解析 tmux 屏幕内容，获取选项列表，然后映射用户输入的数字到对应选项：

```python
def _handle_number_command(self, number: str):
    """Handle numeric option selection."""
    # 1. 获取当前 tmux session 的屏幕内容
    screen = self.tmux.capture_pane(tmux_session, lines=50)

    # 2. 解析选项（格式：1. Option A, 2. Option B...）
    options = self._parse_options(screen)

    # 3. 映射数字到选项
    idx = int(number) - 1
    if 0 <= idx < len(options):
        option = options[idx]
        # 执行对应操作
        self._execute_option(option)
```

**优点**: 通用，适用于任何多选项场景
**缺点**: 实现复杂，屏幕解析可能不可靠

---

## 建议

### 短期方案

采用 **选项 A + 选项 C 的混合**：

1. 保留现有的 yes/no/always/status 命令
2. 添加数字识别，但仅用于特定场景
3. 对于新场景，优先使用语义化命令

### 长期方案

考虑实现 **选项 D**（上下文感知），但需要：
- 可靠的屏幕解析算法
- 回退机制（解析失败时提示用户使用语义命令）
- 测试覆盖各种 UI 格式

---

## 相关文件

- `src/claude_remote_control/email_parser.py` - 命令提取逻辑
- `src/claude_remote_control/daemon.py` - 命令处理逻辑
- `tests/test_email_parser.py` - 邮件解析测试

---

## 待办

- [ ] 确定最终设计方案
- [ ] 实现 `number` 命令类型
- [ ] 添加 `_handle_number_command()` 方法
- [ ] 编写测试用例
- [ ] 更新文档

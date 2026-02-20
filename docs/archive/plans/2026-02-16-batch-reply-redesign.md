# Daemon 邮件回复处理重构设计

## 问题分析

### 当前问题
1. **代码重复**: `_handle_yes`, `_handle_no`, `_handle_always` 都有相似的批量检测、请求加载、tmux 处理逻辑
2. **批量处理缺陷**: `_handle_batch_approve` 对所有请求应用相同操作，不支持 "yes yes no" 格式
3. **email_parser 限制**: 只能提取单个命令，无法解析批量命令

### 用户需求
1. 支持选择性批量批准: "yes yes no" 或 "yes,no,yes"
2. 支持空格、中文逗号（，）、英文逗号（,）分隔
3. 代码复用，简化处理流程

## 设计方案

### 1. email_parser.py 扩展

```python
def extract_batch_commands(content: str) -> list[str]:
    """解析批量命令，返回命令列表。

    "yes yes no" → ['yes', 'yes', 'no']
    "yes,no,yes" → ['yes', 'no', 'yes']
    "yes，no"    → ['yes', 'no']  # 中文逗号
    "yes"        → ['yes']        # 单命令也返回列表
    """
```

### 2. daemon.py 重构

**核心思路**: 统一操作执行，批量处理时按顺序分配命令

```
┌─────────────────────────────────────────────────────────────┐
│                     _process_reply                          │
│  1. 解析邮件，获取 matched_request_id                        │
│  2. extract_batch_commands() 获取命令列表                    │
│  3. 判断是否批量请求                                          │
│     ├── 是: 获取所有批量请求，按顺序分配命令                   │
│     └── 否: 单请求，命令列表第一项为操作                      │
│  4. for (request, action) in pairs:                         │
│         _execute_single_action(request, action)             │
└─────────────────────────────────────────────────────────────┘
```

**新增/修改方法:**

| 方法 | 职责 |
|------|------|
| `_execute_single_action(request, action)` | 执行单个请求的单一操作 |
| `_process_batch_with_actions(request_ids, actions)` | 批量处理，按顺序分配命令 |
| `_get_batch_info(request_id)` | 获取批量的所有请求ID (email_thread_id) |
| `extract_batch_commands()` | 在 email_parser.py 中，解析多命令 |

**删除的重复代码:**
- `_approve_single_request` → 合并到 `_execute_single_action`
- `_deny_single_request` → 合并到 `_execute_single_action`
- `_always_single_request` → 合并到 `_execute_single_action`

### 3. 处理流程

```
用户回复: "yes yes no"

1. extract_batch_commands → ['yes', 'yes', 'no']
2. 检测到 batch_id，获取 batch_requests: [req1, req2, req3]
3. 配对: [(req1, 'yes'), (req2, 'yes'), (req3, 'no')]
4. 依次执行:
   - req1: 捕获屏幕 → 找 "Yes" → 发送按键
   - req2: 捕获屏幕 → 找 "Yes" → 发送按键
   - req3: 捕获屏幕 → 找 "No"  → 发送按键
```

**边界情况:**
- 命令数 < 请求数: 只处理有命令的请求
- 命令数 > 请求数: 忽略多余命令
- 单命令 + 批量请求: 所有请求用同一命令（兼容旧行为）

## 实现步骤

### Step 1: email_parser.py
- 添加 `extract_batch_commands()` 函数
- 支持空格、中英文逗号分隔

### Step 2: daemon.py 核心重构
- 添加 `_execute_single_action()` 统一执行逻辑
- 添加 `_get_batch_info()` 获取批量信息
- 修改 `_process_reply()` 使用新的命令解析

### Step 3: 简化现有方法
- `_handle_yes/no/always` 简化为调用 `_execute_single_action`
- 移除重复的 `_approve_single_request` 等方法

## 文件变更清单

| 文件 | 变更 |
|------|------|
| `email_parser.py` | 添加 `extract_batch_commands()` |
| `daemon.py` | 重构处理流程，移除重复代码 |

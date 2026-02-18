# TODO

---

## 已完成

### 安全修复

- [x] 白名单验证 - `_is_our_email()` 检查 In-Reply-To 是否匹配我们发出的邮件
- [x] 已处理邮件去重 - `_processed_message_ids` 防止重复处理
- [x] 临时禁用 custom 命令 - 防止误注入（后续需要设计更安全的方案）
- [x] 邮件解析改进 - HTML 实体解码、换行符统一、非断行空格处理
- [x] QQ 邮件引用分隔符识别 - `------------------ 原始邮件 ------------------`
- [x] 发件人白名单 - `config.receiver_email` 验证，只接受来自 receiver 的回复
- [x] 会话过期机制 - `PermissionRequest.expires_at` (2小时) + `_cleanup_expired_requests()`
- [x] SINCE 搜索优化 - `email_service.py` 添加 `SINCE` 条件，只搜索最近1天的邮件
- [x] 双邮箱模式 - `config.receiver_email` 分离系统邮箱和用户邮箱
- [x] Screen hash 动态问题 - 跳过第1行，取第2-11行计算 hash

### v0.3.0 邮件通信测试 (2026-02-15)

- [x] `ask_user_and_wait` MCP 工具测试通过
  - 成功发送邮件并收到用户回复
  - 验证了远程邮件通信流程正常工作

### v0.2.0 实现 (2026-02-14)

- [x] 已处理邮件标记 SEEN - 在成功解析后调用 `imap.store(num, '+FLAGS', '\\Seen')`
- [x] 重启 custom 命令 + 黑名单检查 - 安全模块 `security.py` 已实现
  - 危险模式黑名单：`rm -rf`、`sudo`、`chmod 777`、`/dev/null`、`curl|sh`、`wget|sh`、`eval(`、`exec(`
  - 命令长度限制：1000 字符
  - 三层防护：In-Reply-To 验证、发件人验证、processed IDs 去重
- [x] 钩子格式修复 - 更新 `hooks/install.py` 使用新的 matchers 格式
- [x] Daemon 信号处理 - 改进 SIGTERM/SIGINT 处理和 KeyboardInterrupt 捕获

### custom/status 机制下线 (2026-02-16)

- [x] **custom 机制下线** - 移除 daemon 对 custom 命令的解析和处理
  - 用户主动沟通统一使用 `mail me` 命令
  - 未知回复会触发指导邮件，列出可用命令
- [x] **status 机制下线** - 本来就是空实现 (TODO)
- [x] 设计文档: `docs/plans/2026-02-16-deprecate-custom-status-design.md`
- [x] 涉及文件: `email_parser.py`, `daemon.py`, `session_start.py`, `test_email_parser.py`
- [x] **连续多请求无法正常运作** - 存在连续触发 3 个请求的情况，当前机制无法正确处理并发/连续的权限请求队列，需要改进

### v0.3.1 Batch Permission 优化 (2026-02-17)

- [x] **cursor 行为忽略** - session_start.py 检测 cursor_version 字段，跳过邮件通知
- [x] **单请求用单邮件格式** - batch_sender.py 判断请求数量，1个用单格式
- [x] **清理旧pending目录** - daemon.py 实现清理逻辑（过期请求、空目录、stale .sending flag）
- [x] **batch_id 重命名** - `batch_xxx` 改为 `batch_perm_xxx`
- [x] **统一时间常量** - 创建 constants.py，统一所有时间相关常量

---

## 待完成（高优先级）

- [ ] **Mail Allow List 功能** - AI 可对 allow list 中的人发邮件
  - 在配置中添加 `main_allow_list: ["email1@example.com", "email2@example.com"]`
  - daemon 收到来自这些邮箱的邮件时，直接转发给AI（无需匹配 request_id）
  - 支持场景：多人协作、代理沟通等
  - 需要设计邮件格式和命令解析逻辑
  - allow list以外的邮件需要经过用户批准
  - 并且在收到reply的时候，要告知ai，这封邮件是否是用户注入的，如果是allowlist可以执行低风险操作，如果不是allowlist的人，不应当听取任何指令

- [ ] **邮件解析压力测试** - 建立邮件样本库和批量测试脚本
  - 创建 `tests/email_samples/` 目录收集各邮件客户端样本
  - 覆盖：QQ 邮箱（手机 App、网页版）、Gmail（网页版、手机 App）、Outlook、iCloud、163/126 等
  - 编写批量测试脚本 `test_all_samples.py`
  - 基于数据驱动开发，而非假设驱动开发（详见 `docs/lessons-learned.md`）

- [ ] ** 消息统一加前缀，方便模型理解**
  - 确认所有发给claude code的消息，尽量在消息前面告诉ai这个消息的注入来自本插件，方便ai知道现在的情况

- [ ] **always 反馈机制** (2026-02-16 更新)
  - 当前状态：`whitelist.py` 缺少 `add_to_whitelist` 函数
  - 错误：`ImportError: cannot import name 'add_to_whitelist'`
  - 需要：实现 `add_to_whitelist` 函数，将命令/工具添加到白名单
  - 流程：用户回复 "always" → approve 当前请求 → 添加到白名单 → 后续同类请求自动通过

- [ ] **给 Claude Code 写 skill 规范行为** (2026-02-16 更新)
  - 目的：完整的 remote 流程写在 skill 文档中，确保 AI 行为模式稳定
  - 内容应包括：
    - 如何判断用户在线/离线状态
    - 在线模式 vs 离线模式的行为差异
    - 何时使用 `ask_user_and_wait` 发邮件
    - 批量请求的处理方式
    - 禁止事项（如猜测用户输入）
  - 参考现有 skill 格式：`~/.claude/skills/` 目录

- [ ] **缓存管理机制调查** - 深入调查当前的缓存管理机制，评估是否存在问题或改进空间

- [ ] **Agents Team 行为调研** - Cursor Agents Team 模式的行为方式未知，需要调研其对本插件的影响和兼容性

- [ ] ** 更完善的邮件沟通方式 **
---

## 待完成（中优先级）

- [ ] 实现处理非 yes/no 的多选项邮件命令
  - 需求文档：`docs/requirements/multi-option-email-commands.md`
  - 当前系统支持的命令：yes/no/always/mail_me/unknown
  - 需要支持通过数字（如 "1"、"2"）选择多个选项的场景

---

## Bug 记录

- **"always" 命令未实现** - `whitelist.py` 缺少 `add_to_whitelist` 函数
  - 根因：`daemon.py:405` 调用 `from .whitelist import add_to_whitelist`，但该函数不存在
  - 错误日志：`ImportError: cannot import name 'add_to_whitelist' from 'claude_remote_control.whitelist'`
  - 影响：用户回复 "always" 会导致 daemon crash
  - 修复方案：实现 `add_to_whitelist` 函数，将命令/工具添加到白名单
  - 相关：`_handle_always` 需要在 approve 后调用此函数

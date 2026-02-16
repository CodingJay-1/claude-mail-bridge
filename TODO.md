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

---

## 待完成（高优先级）

- [ ] **邮件解析压力测试** - 建立邮件样本库和批量测试脚本
  - 创建 `tests/email_samples/` 目录收集各邮件客户端样本
  - 覆盖：QQ 邮箱（手机 App、网页版）、Gmail（网页版、手机 App）、Outlook、iCloud、163/126 等
  - 编写批量测试脚本 `test_all_samples.py`
  - 基于数据驱动开发，而非假设驱动开发（详见 `docs/lessons-learned.md`）

- [ ] **Status 命令实现** - 补全 `_handle_status()` 空实现
  - 当前位置：`daemon.py:436-440`
  - 功能：查询活动会话状态、待处理权限请求
  - 发送状态报告邮件

- [ ] ** custom 机制下线**
  - 项目不再提供custom注入，转向让claude主动发邮件与用户沟通，评估下线影响，然后开始下线
  - 如果用户想主动沟通，可以发一条mail me给邮件，然后邮件告诉claude code，然后claude code主动调用mcp产生对话

- [ ] ** status 机制下线**
  - 也不需要了，被mail me兼容了

- [ ] ** 消息统一加前缀，方便模型理解**
  - 确认所有发给claude code的消息，尽量在消息前面告诉ai这个消息的注入来自本插件，方便ai知道现在的情况

- [ ] **连续多请求无法正常运作** - 存在连续触发 3 个请求的情况，当前机制无法正确处理并发/连续的权限请求队列，需要改进

- [ ] **缓存管理机制调查** - 深入调查当前的缓存管理机制，评估是否存在问题或改进空间

---

## 待完成（中优先级）

- [ ] 实现处理非 yes/no 的多选项邮件命令
  - 需求文档：`docs/requirements/multi-option-email-commands.md`
  - 当前系统仅支持简单二元命令（yes/no/always/status/custom）
  - 需要支持通过数字（如 "1"、"2"）选择多个选项的场景

---

## Bug 记录

- `docs/bugs/002-email-parser-qq-mail-quote.md` - QQ 邮件引用分隔符
- `docs/bugs/003-custom-command-injection.md` - 严重：无限注入循环
- `docs/bugs/2026-02-15-mail-me-not-working.md` - mail me 功能异常（已修复）
- **"always" 命令未实现** - `whitelist.py` 缺少 `add_to_whitelist` 函数
  - 根因：`daemon.py:405` 调用 `from .whitelist import add_to_whitelist`，但该函数不存在
  - 错误日志：`ImportError: cannot import name 'add_to_whitelist' from 'claude_remote_control.whitelist'`
  - 影响：用户回复 "always" 会导致 daemon crash
  - 修复方案：实现 `add_to_whitelist` 函数，将命令/工具添加到白名单
  - 相关：`_handle_always` 需要在 approve 后调用此函数

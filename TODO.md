# TODO

---

## 待完成 / 进行中

### 邮件命令系统

#### 多选项支持（非 Yes/No）

- [ ] 实现处理非 yes/no 的多选项邮件命令
  - 需求文档：`docs/requirements/multi-option-email-commands.md`
  - 当前系统仅支持简单二元命令（yes/no/always/status/custom）
  - 需要支持通过数字（如 "1"、"2"）选择多个选项的场景
  - 待确定：最终设计方案（从4个选项中选择或组合）

---

## 已完成

### 安全修复（来自 `docs/plans/todo-security-fixes.md`）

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

### v0.2.0 实现 (2026-02-14)

- [x] 已处理邮件标记 SEEN - 在成功解析后调用 `imap.store(num, '+FLAGS', '\\Seen')`
- [x] 重启 custom 命令 + 黑名单检查 - 安全模块 `security.py` 已实现
  - 危险模式黑名单：`rm -rf`、`sudo`、`chmod 777`、`/dev/null`、`curl|sh`、`wget|sh`、`eval(`、`exec(`
  - 命令长度限制：1000 字符
  - 三层防护：In-Reply-To 验证、发件人验证、processed IDs 去重
- [x] 钩子格式修复 - 更新 `hooks/install.py` 使用新的 matchers 格式
- [x] Daemon 信号处理 - 改进 SIGTERM/SIGINT 处理和 KeyboardInterrupt 捕获

---

## 待完成（中优先级）

- [ ] **多行命令发送** - 支持 custom 命令发送多行内容
  - 使用 `Ctrl+J`（C-j）在行间插入换行符
  - 最后一行才按 Enter 发送
  - 需在 custom 命令安全验证完成后启用

- [ ] **邮件解析测试样本** - 收集各邮件客户端的测试样本
  - QQ 邮箱（手机 App、网页版）
  - Gmail（网页版、手机 App）
  - Outlook、iCloud、163/126 等
  - 详见：`docs/lessons-learned.md`

---

## Bug 记录

- `docs/bugs/002-email-parser-qq-mail-quote.md` - QQ 邮件引用分隔符
- `docs/bugs/003-custom-command-injection.md` - 严重：无限注入循环

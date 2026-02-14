# TODO: 安全修复进度

## 已完成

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

## 待完成

### 中优先级

- [ ] **多行命令发送** - 支持 custom 命令发送多行内容：
  - 使用 `Ctrl+J`（C-j）在行间插入换行符
  - 最后一行才按 Enter 发送
  - 需在 custom 命令安全验证完成后启用
- [ ] **邮件解析测试样本** - 收集各邮件客户端的测试样本：
  - QQ 邮箱（手机 App、网页版）
  - Gmail（网页版、手机 App）
  - Outlook、iCloud、163/126 等
  - 详见：`docs/lessons-learned.md`
- [ ] **custom 命令防误判** - 设计更安全的方案：
  - 方案1: 显式前缀 `cmd:`
  - 方案2: 白名单命令
  - 方案3: 二次确认邮件

## Bug 记录

- `docs/bugs/002-email-parser-qq-mail-quote.md` - QQ 邮件引用分隔符
- `docs/bugs/003-custom-command-injection.md` - 严重：无限注入循环

# TODO: 安全修复进度

## 已完成

- [x] 白名单验证 - `_is_our_email()` 检查 In-Reply-To 是否匹配我们发出的邮件
- [x] 已处理邮件去重 - `_processed_message_ids` 防止重复处理
- [x] 临时禁用 custom 命令 - 防止误注入（后续需要设计更安全的方案）

## 待完成

- [ ] **邮件解析解码错误** - 当前 QQ 邮件解析仍有问题，需要继续调查
- [ ] **custom 命令防误判** - 设计更安全的方案：
  - 方案1: 显式前缀 `cmd:`
  - 方案2: 白名单命令
  - 方案3: 二次确认邮件
- [ ] Screen hash 动态问题 - tmux 上面的动画导致 hash 一直变化

## Bug 记录

- `docs/bugs/002-email-parser-qq-mail-quote.md` - QQ 邮件引用分隔符
- `docs/bugs/003-custom-command-injection.md` - 严重：无限注入循环

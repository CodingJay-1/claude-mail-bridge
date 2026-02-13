# TODO: 安全修复进度

## 已完成

- [x] 白名单验证 - `_is_our_email()` 检查 In-Reply-To 是否匹配我们发出的邮件
- [x] 已处理邮件去重 - `_processed_message_ids` 防止重复处理
- [x] 临时禁用 custom 命令 - 防止误注入（后续需要设计更安全的方案）
- [x] 邮件解析改进 - HTML 实体解码、换行符统一、非断行空格处理
- [x] QQ 邮件引用分隔符识别 - `------------------ 原始邮件 ------------------`

## 待完成

- [ ] **多行命令发送** - 支持 custom 命令发送多行内容：
  - 使用 `Ctrl+J`（C-j）在行间插入换行符
  - 最后一行才按 Enter 发送
  - 需在 custom 命令安全验证完成后启用
- [ ] **双邮箱模式** - 分离系统邮箱和用户邮箱：
  - 系统邮箱：用于发送权限请求、接收回复
  - 用户邮箱：接收权限请求、发送回复
  - 避免自己给自己发邮件的混淆问题
  - 需要更新配置文件结构、EmailSender/EmailReceiver 逻辑
- [ ] **邮件解析测试样本** - 收集各邮件客户端的测试样本：
  - QQ 邮箱（手机 App、网页版）
  - Gmail（网页版、手机 App）
  - Outlook、iCloud、163/126 等
  - 详见：`docs/lessons-learned.md`
- [ ] **飞书/钉钉替代方案** - 作为增强方案（非优先）：
  - 飞书机器人：服务端作为机器人与用户交流，限定特定窗口
  - 钉钉机器人：类似方案
  - 优势：消息格式统一、无需解析邮件引用
  - 详见：`docs/plans/feishu-dingding-analysis.md`
- [ ] **custom 命令防误判** - 设计更安全的方案：
  - 方案1: 显式前缀 `cmd:`
  - 方案2: 白名单命令
  - 方案3: 二次确认邮件
- [ ] Screen hash 动态问题 - tmux 上面的动画导致 hash 一直变化

## Bug 记录

- `docs/bugs/002-email-parser-qq-mail-quote.md` - QQ 邮件引用分隔符
- `docs/bugs/003-custom-command-injection.md` - 严重：无限注入循环

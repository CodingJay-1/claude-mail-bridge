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

- [x] `mail_user_and_wait` MCP 工具测试通过
  - 成功发送邮件并收到用户回复
  - 验证了远程邮件通信流程正常工作

### v0.2.0 实现 (2026-02-14)

- [x] 已处理邮件标记 SEEN - 在成功解析后调用 `imap.store(num, '+FLAGS', '\\Seen')`
- [x] 重启 custom 命令 + 黑名单检查 - 安全模块 `danger.py` 已实现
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

### v0.3.2 Skills 架构与优化 (2026-02-18)

- [x] **always 机制验证** - 验证通过，邮件提示已添加 always 选项说明
- [x] **消息统一前缀** - `[Remote System : type]` 格式，方便模型理解消息来源
- [x] **Skills 架构完成** - claude-remote-control-init, claude-remote-control-wakeup 两个核心 skill
- [x] **默认 timeout 延长** - ask_user_and_wait 默认 timeout 从 60 分钟改为 120 分钟
- [x] **邮件 context 强调** - 更新 skills 文档，强调邮件必须包含背景信息（context），不是可选的
- [x] **Agents Team 行为调研** - 先阶段claude code的agents team本来也就是实验性质，总体来说不成熟，成熟以后再开发

### v0.3.3 缓存管理机制调查 (2026-02-19)

- [x] **缓存管理机制调查** - 完成调查并创建文档 `docs/cache-management.md`
  - 目录结构：`~/.claude-remote-control/` 下的所有文件和子目录
  - 已有清理：`requests/` (24小时)、`pending/` (空目录/过期标志)、日志轮转 (10MB + 3备份)
  - 发现问题：`processed_emails.json` 和 `sessions/` 无清理机制

### v0.3.4 缓存管理机制完善 (2026-02-19)

- [x] **日志目录整合** - 所有日志文件移至 `logs/` 子目录
  - 创建 `paths.py` 统一管理路径
  - 修改 `config.py`, `batch_sender.py`, `hooks/stop.py`, `hooks/permission_request.py`, `hooks/session_start.py`
- [x] **清理机制完善** - daemon 启动时 + 每 24 小时执行清理
  - `processed_emails.json` - 限制最大 10000 条目
  - `sessions/` - 删除已停止且超过 30 天的会话
  - 新增常量：`PROCESSED_EMAILS_RETENTION_DAYS`, `SESSION_RETENTION_DAYS`, `CLEANUP_INTERVAL_HOURS`
- [x] **遗留文件识别** - 文档中列出可删除的旧版本文件
  - `daemon_stdout.log`, `debug_screen.txt`, `daemon`, `session_start_debug.log`, `processed_emails.json.bak`
- [x] **mail me 支持备注** - 用户回复 "mail me [备注]" 时传递备注给 Claude
  - 节省一次通信效率
  - 格式：`mail me 请继续处理XXX任务`
  - daemon 解析备注并注入到 wake-up 消息中
- [x] **stop prompt 简化** - 从 20+ 行简化为 22 字
  - 去除冗余提示，改为"参考 init skill 指导判断是否需发邮件汇报"
  - 减少 token 占用，依赖 init skill 提供完整指导

### v0.3.5 Teammates 简化与 Alias 支持 (2026-02-20)

- [x] **Teammates Mail-Only 模式** - 大幅简化 teammates 功能
  - 删除 mail_teammates_and_wait 和 check_teammates_mail
  - 删除 daemon 回复处理逻辑
  - 删除 teammates_conversation.py
  - 删除 teammates-reply skill
  - 删除 teammates 邮件解析
  - 删除 tests/security/ 目录
  - 邮件末尾明确说明"通知性质，无需回复"
- [x] **邮件标题格式** - AI 自己总结邮件标题
  - 格式：`🙏 [CRC Teammates] [machine] [tmux: session] "标题"`
- [x] **文档清理** - 29 个旧文档移到 docs/archive/
- [x] **Alias 支持** - teammates 支持友好名称
  - email 和 alias 唯一性校验
  - CLI 支持 --alias 选项
  - MCP 工具支持 alias
  - 支持通过邮箱或 alias 发送邮件
- [x] **测试验证** - 添加队友并成功发送测试邮件

- [x] **Prompts 英文化** - 将所有中文改成英文
  - 匹配 GitHub 开源需求
  - 英文对 Claude 理解更有帮助
  - 涉及：skills、hooks、MCP tool docstrings、邮件内容、CLI 输出等
  - 面向用户的输出也英化

- [x] **Subject 空格缺失 Bug 修复**
  - 问题：邮件 Subject 中 "Permission request" 等文字折行后空格被吞掉
  - 原因：Python EmailMessage 默认使用 email.policy.default（utf8=False），遇到非 ASCII 就走 RFC 2047 编码导致折行吞空格
  - 修复：改用 email.policy.SMTPUTF8 或设置 utf8=True，让 Subject 以 UTF-8 原文发送

### v0.3.6 完整性验证与优化 (2026-02-21)

- [x] **Teammates 完整逻辑人工检查**
  - CLI 命令流程（add/remove/list）验证通过
  - MCP 工具流程（add_to_teammates/remove_from_teammates/get_teammates_list）验证通过
  - 邮件发送流程（mail_teammates 用邮箱/alias）验证通过
  - 唯一性校验（email 重复、alias 重复）验证通过
  - 配置持久化（添加/删除后配置文件正确更新）验证通过
- [x] **远程模式 AskUserQuestion 拦截** - 双层防护方案实现完成
  - 设计文档：`docs/plans/2026-02-18-remote-ask-user-question-design.md`
  - Layer 1: Skill 指导 - `claude-remote-control-init/SKILL.md` 已更新，指导 AI 在 away 模式下使用邮件工具
  - Layer 2: PreToolUse Hook - `hooks/ask_user_question_guard.py` 已创建，拦截 AskUserQuestion 工具
  - 验证通过：AskUserQuestion 可被 PreToolUse hook 拦截
- [x] **权限管理回归 Claude Code 原生设置** - 移除项目内白名单机制
  - 移除 `whitelist.py`（只读操作的快速通道，非安全机制）
  - 更新文档说明如何使用 Claude Code 原生 permission (`~/.claude/settings.json` 中的 autoApproveTools)
  - 提供 `setup-permission.py` 快速配置脚本，自动添加低风险操作的 setting
  - 快速配置脚本默认不安装，用户通过 CLI 选择安装
- [x] **小bug修复**
  - 问题：subject = f"🔒 [CRC] [{machine_name}] [tmux: {tmux_session}] Permission request #{request.id}" 最终收到的邮件是 “🔒 [CRC] [jay@141] [tmux: skills] Permissionrequest #perm_37bd31eb
” 空格缺失问题
  - cursor 的回复：Python 的 EmailMessage 默认用 email.policy.default（utf8=False），遇到非 ASCII 就走 RFC 2047 编码导致折行吞空格。可以改用 email.policy.SMTPUTF8 或者手动设置 utf8=True，让 Subject 直接以 UTF-8 原文发送，不做 RFC 2047 编码：
- [x] **勿扰模式 MCP 工具** - 让 AI 可以设置勿扰模式
  - 提供 MCP 工具让 AI 控制 do-not-disturb 模式
  - 勿扰模式只控制 permission request（不做任何响应，不做任何批准）
  - session start 和 stop 不受勿扰模式影响

---

## 待完成（高优先级）

- [ ] **Skills 和 Prompts 持续优化**
  - 后续继续推敲所有 skills 和 prompts
  - 确保 AI 行为模式稳定可靠

- [ ] **邮件解析压力测试** - 建立邮件样本库和批量测试脚本
  - 创建 `tests/email_samples/` 目录收集各邮件客户端样本
  - 覆盖：QQ 邮箱（手机 App、网页版）、Gmail（网页版、手机 App）、Outlook、iCloud、163/126 等
  - 编写批量测试脚本 `test_all_samples.py`
  - 基于数据驱动开发，而非假设驱动开发（详见 `docs/lessons-learned.md`）

- [ ] **邮件附件功能**
  - 在mail teammate 和 mail user里面添加一个参数，用来添加附件
  - 对 附件做出 文件总大小 和 文件类型限制


---

## 待完成（中优先级）


---

## 待完成（低优先级）

- [ ] **GitHub 开源准备**
  - 整理 README.md（英文）
  - 添加 LICENSE 文件（MIT）
  - 添加 CONTRIBUTING.md
  - 清理敏感配置示例
  - 添加项目 logo/badge
  - 考虑是否改名（保持 claude-remote-control + 免责声明）
  - 创建 GitHub Release

---

## Bug 记录

（暂无活跃 bug）

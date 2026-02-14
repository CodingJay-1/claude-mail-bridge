# TODO

## 邮件命令系统

### 多选项（非 Yes/No）支持

- [ ] 实现处理非 yes/no 的多选项邮件命令
  - 需求文档：`docs/requirements/multi-option-email-commands.md`
  - 当前系统仅支持简单二元命令（yes/no/always/status/custom）
  - 需要支持通过数字（如 "1"、"2"）选择多个选项的场景
  - 待确定：最终设计方案（从4个选项中选择或组合）

### 邮件解析改进与 Custom 命令重启（进行中）

- [ ] 已处理邮件标记 SEEN - 在 fetch_and_mark_seen 后调用 imap.store()
- [ ] 重启 custom 命令 + 黑名单检查 - 在 extract_command() 返回 custom 时检查
  - 设计文档：`docs/plans/2026-02-14-email-parsing-and-custom-command.md`

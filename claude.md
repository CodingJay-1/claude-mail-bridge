# Claude Remote Control 开发笔记

## ⚠️ 重要：安装方式

**正式测试时必须使用 `rebuild.sh`，禁止使用 `pip install -e .`**

原因：
- `pip install -e .` 只是开发模式链接，不会触发 `install-hooks`
- 导致 `~/.claude/settings.json` 中的 hooks 路径指向旧位置
- Stop hook 等会报错：`/bin/sh:行1: ...`
- daemon 也不会自动重启

```bash
# ✅ 正确方式（包含构建、安装、hooks更新、daemon重启）
bash rebuild.sh

# ❌ 错误方式（hooks 路径不会更新，daemon 不会重启）
pip install -e .
pip install -e . --quiet 2>&1 | tail -5  # 同样禁止
```

## 重启测试流程

```bash
# 1. 重新构建并安装
bash rebuild.sh

# 2. 启动 daemon（会自动杀掉旧进程）
claude-remote-control start

# 3. 触发权限请求测试
# 在另一个终端执行需要权限的命令，或直接测试

# 4. 查看日志
tail -f ~/.claude-remote-control/daemon.log

# 5. 查看 hook 日志
tail -f ~/.claude-remote-control/hook.log
```

## 常用命令

```bash
# 查看状态
claude-remote-control status

# 发送测试邮件
claude-remote-control test-email

# 查看最近的权限请求
ls -lt ~/.claude-remote-control/requests/ | head -5

# 查看最新请求详情
cat ~/.claude-remote-control/requests/$(ls -t ~/.claude-remote-control/requests/ | head -1)

# 清除已处理邮件缓存（用于重新测试）
echo "[]" > ~/.claude-remote-control/processed_emails.json

# 检查 daemon 进程数量
ps aux | grep "claude-remote-control start" | grep -v grep
```

## 关键修复历史

### 2024-02-14: 修复多 daemon 进程问题
- **问题**：`pgrep -f "claude_remote_control.daemon"` 找不到进程，因为实际进程名是 `claude-remote-control start`
- **结果**：多次运行 start 会产生多个 daemon 进程
- **修复**：将 pgrep 模式改为 `claude-remote-control start`
- **文件**：`src/claude_remote_control/cli.py`

## Daemon 进程管理

- **一个用户只能有一个 daemon** - start 命令会自动杀掉旧进程
- **进程名**：`/usr/local/miniconda3/bin/python3.12 /home/yjsun/.local/bin/claude-remote-control start`
- **检查进程**：`ps aux | grep "claude-remote-control start" | grep -v grep`

## 已知问题

1. **QQ 邮箱 Message-ID 问题** - QQ 邮箱有时不返回正确的 Message-ID，现在通过自己生成 Message-ID 解决
2. **In-Reply-To 不匹配** - 某些邮件客户端可能不正确设置 In-Reply-To，现在同时检查标题中的 `#perm_xxx`
3. **processed_emails.json 缓存** - 邮件处理后即使失败也会被缓存，需要手动清除才能重试

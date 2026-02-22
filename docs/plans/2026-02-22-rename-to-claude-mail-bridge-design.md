# Claude Mail Bridge 重命名设计

## 概述

将 `claude-remote-control` 项目完全重命名为 `claude-mail-bridge`，并通过新的 git worktree 开源。

| 项目 | 旧名称 | 新名称 |
|------|---------|---------|
| Python 包 | `claude_remote_control` | `claude_mail_bridge` |
| CLI 命令 | `claude-remote-control` | `claude-mail-bridge` |
| Skills 前缀 | `claude-remote-control-*` | `claude-mail-bridge-*` |
| 配置目录 | `~/.claude-remote-control` | `~/.claude-mail-bridge` |
| 配置文件 | `claude-remote-control` | `claude-mail-bridge` |
| 简称 | CRC | CMB |

## 架构设计

重命名将分为三个阶段：

### 阶段 1: 创建新的 git worktree

使用 `git worktree` 创建一个干净的工作区，从原始仓库共享 .git 对象数据库：

```bash
# 在原始仓库根目录
git worktree add -b bridge ../claude-mail-bridge
cd ../claude-mail-bridge
```

这样做的好处：
- 两个工作区共享 git 历史（可以对比）
- 新 worktree 是干净的起点
- 原始仓库不受影响

### 阶段 2: 执行重命名

重命名操作按优先级分为五类：

| 优先级 | 类别 | 涉及文件数 | 复杂度 |
|--------|------|-----------|--------|
| 1 | pyproject.toml | 1 | 低 |
| 2 | Python 包结构 | 15 | 中 |
| 3 | CLI 命令 | 1 | 低 |
| 4 | Skills 目录 | 3 | 低 |
| 5 | 配置相关代码 | 5 | 中 |
| 6 | 代码内引用 | 20+ | 高 |

### 阶段 3: 清理和测试

清理不需要迁移的文档，更新 .gitignore，然后进行全面测试。

## 执行顺序

| 阶段 | 步骤 | 说明 |
|--------|------|------|
| 0 | **提交当前工作区** | 保存状态作为回滚点 |
| 1 | **创建新 worktree** | `bridge` 分支 |
| 2 | **迁移和清理** | 只保留需要的文件，删除内部文档 |
| 3 | **列出重命名清单** | 系统化列出所有需要改的文件 |
| 4 | **执行重命名** | 按清单逐个执行 |
| 5 | **更新配置和文档** | 更新 .gitignore、README 等 |
| 6 | **全面测试** | 测试所有功能 |
| 7 | **提交并推送到 GitHub** | 开源 |

## 详细的执行计划

### 阶段 1: 提交当前状态

```bash
git add -A
git commit -m "Pre-rename snapshot"
```

### 阶段 2: 创建新 worktree

```bash
git worktree add -b bridge ../claude-mail-bridge
cd ../claude-mail-bridge
```

### 阶段 3: 迁移和清理

**保留的文件/目录：**
```
src/                      # 源代码
tests/                    # 测试代码
pyproject.toml             # 项目配置
README.md                  # 主文档
LICENSE                   # 开源协议
docs/migration-to-v0.4.0.md  # 迁移指南
docs/designs/design_overview.md  # 架构概览
```

**删除的文件/目录：**
```
TODO.md                           # 内部 TODO
claude.md                         # 内部笔记
rebuild.sh                        # 内部构建脚本
RELEASE_NOTES_v0.4.0.md          # 发布笔记
docs/bugs/                        # 10 个 bug 记录
docs/plans/                       # 9 个计划文档
docs/archive/                      # 29 个历史文档
build/                            # 构建产物
dist/                             # 分发包
```

### 阶段 4: 重命名清单

**pyproject.toml**
- `name`: `claude-remote-control` → `claude-mail-bridge`
- `claude-remote-control = "claude_remote_control.cli:main"` → `claude-mail-bridge = "claude_mail_bridge.cli:main"`

**包目录重命名**
```
src/claude_remote_control/ → src/claude_mail_bridge/
```

**Skills 目录重命名**
```
assets/skills/claude-remote-control-init/ → assets/skills/claude-mail-bridge-init/
assets/skills/claude-remote-control-wakeup/ → assets/skills/claude-mail-bridge-wakeup/
assets/skills/claude-remote-control-team_rules/ → assets/skills/claude-mail-bridge-team_rules/
```

**所有 Python 文件中的 import**
- `from claude_remote_control import` → `from claude_mail_bridge import`
- `import claude_remote_control.*` → `import claude_mail_bridge.*`

**配置相关代码**
- `paths.py`: `CLAUDE_REMOTE_CONTROL_DIR` → `CLAUDE_MAIL_BRIDGE_DIR`
- `cli.py`: 所有 `claude-remote-control` → `claude-mail-bridge`
- `config.py`: 配置目录路径更新

**文档更新**
- README.md: 所有 `claude-remote-control` → `claude-mail-bridge`，所有 `CRC` → `CMB`
- .gitignore: 添加 `TODO.md`, `claude.md`, `rebuild.sh`, `docs/bugs/`, `docs/plans/`, `docs/archive/`, `build/`, `dist/`

### 阶段 5: 测试计划

**CLI 基本命令**
```bash
claude-mail-bridge setup           # 交互式配置
claude-mail-bridge start            # 启动 daemon
claude-mail-bridge stop             # 停止 daemon
claude-mail-bridge status           # 查看状态
```

**Setup 和安装**
```bash
claude-mail-bridge install-claude-plugin  # 安装插件
# 验证 hooks 安装
# 验证 MCP 服务器注册
# 验证 Skills 安装
```

**MCP 工具功能**
```bash
# 测试 presence system
claude-mail-bridge presence set online
claude-mail-bridge presence get

# 测试 MCP 工具（通过 Claude）
# mcp__presence_system__get_presence
# mcp__email_system__mail_user_and_wait
# mcp__team_system__get_teammates_list
```

**Daemon 通信**
```bash
claude-mail-bridge test-email  # 测试邮件发送和接收
```

### 阶段 6: 提交和推送

```bash
# 初始化新仓库
git init
git add -A
git commit -m "Initial release: claude-mail-bridge"

# 推送到 GitHub
git remote add origin git@github.com:your-name/claude-mail-bridge.git
git push -u origin main
```

### 阶段 7: 原仓库归档

```bash
# 回到原仓库
cd ../claude-remote-control

# 创建归档分支
git tag -a v0.5.0-final -m "Final release before rename"
git push origin v0.5.0-final
```

## 风险和缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| import 错误 | 代码无法运行 | 先重命名包目录，再修改文件 |
| 遗漏重命名 | 部分代码仍用旧名 | 使用 grep 搜索旧包名 |
| 测试不通过 | 功能失效 | 每个测试阶段验证再下一步 |
| git 冲突 | worktree 同步问题 | worktree 共享 .git 对象，冲突可解决 |


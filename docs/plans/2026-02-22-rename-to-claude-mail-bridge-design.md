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

见下一部分...

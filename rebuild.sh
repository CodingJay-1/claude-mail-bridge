#!/bin/bash
# Claude Remote Control - Rebuild Script
# 快速卸载并重新安装项目

set -e  # 遇到错误立即退出

# 解析参数
VERBOSE=false
while [[ $# -gt 0 ]]; do
    case $1 in
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -q|--quiet)
            VERBOSE=false
            shift
            ;;
        *)
            shift
            ;;
    esac
done

# 颜色输出
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}         Claude Remote Control - Rebuild${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# 1. 检查是否在项目根目录
if [ ! -f "pyproject.toml" ]; then
    echo -e "${RED}错误: 请在项目根目录运行此脚本${NC}"
    exit 1
fi

# 2. 停止正在运行的 daemon
echo -e "${YELLOW}[1/7] 停止正在运行的 daemon...${NC}"
if pgrep -f "claude-remote-control" > /dev/null; then
    echo "  查找到运行中的 daemon 进程"
    # 先尝试 SIGTERM，再强制 SIGKILL
    pkill -f "claude-remote-control" 2>/dev/null || true
    sleep 1
    if pgrep -f "claude-remote-control" > /dev/null; then
        echo "  进程未响应，强制终止..."
        pkill -9 -f "claude-remote-control" 2>/dev/null || true
        sleep 1
    fi
    if pgrep -f "claude-remote-control" > /dev/null; then
        echo -e "${RED}  警告: daemon 仍在运行，请手动停止${NC}"
    else
        echo -e "${GREEN}  ✓ Daemon 已停止${NC}"
    fi
else
    echo "  ✓ 没有运行中的 daemon"
fi
echo ""

# 3. 清理并构建 wheel
echo -e "${YELLOW}[2/7] 清理并构建 wheel...${NC}"
rm -rf build/ dist/ *.egg-info/ 2>/dev/null || true
echo -e "${GREEN}  ✓ 缓存已清理${NC}"

echo "  正在构建 wheel..."
if [ "$VERBOSE" = true ]; then
    python -m build --wheel
else
    python -m build --wheel 2>&1 | grep -E "(Successfully|Building|Creating|error|ERROR)" | head -10
fi

if [ $? -eq 0 ] && [ -d "dist" ] && [ "$(ls -A dist/*.whl 2>/dev/null)" ]; then
    WHEEL_FILE=$(ls dist/*.whl | head -1)
    echo -e "${GREEN}  ✓ Wheel 构建成功: $WHEEL_FILE${NC}"
else
    echo -e "${RED}  ✗ Wheel 构建失败${NC}"
    exit 1
fi
echo ""

# 4. 卸载旧版本
echo -e "${YELLOW}[3/7] 卸载旧版本...${NC}"
if pip show claude-remote-control > /dev/null 2>&1; then
    echo "  正在卸载..."
    pip uninstall claude-remote-control -y > /dev/null 2>&1
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}  ✓ 旧版本已卸载${NC}"
    else
        echo -e "${RED}  ✗ 卸载失败${NC}"
        exit 1
    fi
else
    echo "  ✓ 没有安装旧版本"
fi
echo ""

# 5. 安装 wheel
echo -e "${YELLOW}[4/7] 安装 wheel...${NC}"
WHEEL_FILE=$(ls dist/*.whl | head -1)

# 使用临时文件避免管道中断 pip 安装 (SIGPIPE issue)
INSTALL_LOG=$(mktemp)
pip install "$WHEEL_FILE" > "$INSTALL_LOG" 2>&1
INSTALL_EXIT=$?

if [ "$VERBOSE" = true ]; then
    cat "$INSTALL_LOG"
else
    cat "$INSTALL_LOG" | grep -E "(Successfully|Installing|Requirement|error|ERROR)" | head -10
fi
rm -f "$INSTALL_LOG"

if pip show claude-remote-control > /dev/null 2>&1; then
    echo -e "${GREEN}  ✓ 安装成功${NC}"
else
    echo -e "${RED}  ✗ 安装失败${NC}"
    echo -e "${YELLOW}  尝试手动安装: pip install $WHEEL_FILE${NC}"
    exit 1
fi
echo ""

# 6. 验证安装
echo -e "${YELLOW}[5/7] 验证安装...${NC}"
if pip show claude-remote-control > /dev/null 2>&1; then
    VERSION=$(pip show claude-remote-control | grep Version | awk '{print $2}')
    LOCATION=$(pip show claude-remote-control | grep Location | awk '{print $2}')
    echo -e "${GREEN}  ✓ 版本: $VERSION${NC}"
    echo -e "${GREEN}  ✓ 位置: $LOCATION${NC}"

    # Fix hooks execution permissions
    HOOKS_DIR="$LOCATION/claude_remote_control/hooks"
    if [ -d "$HOOKS_DIR" ]; then
        chmod +x "$HOOKS_DIR"/*.py 2>/dev/null
        echo -e "${GREEN}  ✓ Hooks 权限已修复${NC}"
    fi
else
    echo -e "${RED}  ✗ 安装验证失败${NC}"
    exit 1
fi
echo ""

# 7. 安装 Claude Code 插件
echo -e "${YELLOW}[6/7] 安装 Claude Code 插件...${NC}"
claude-remote-control install-claude-plugin 2>&1 | grep -E "(Installing|✓|✗|Error)" || true
echo ""

# 7. 启动 daemon
echo -e "${YELLOW}[7/7] 启动 daemon...${NC}"
claude-remote-control start
echo ""

# 完成
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}              ✅ Rebuild 完成！${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${YELLOW}下一步操作：${NC}"
echo "  1. 验证状态:  claude-remote-control status"
echo "  2. 查看 hooks:  cat ~/.claude/settings.json | grep -A 10 hooks"
echo ""

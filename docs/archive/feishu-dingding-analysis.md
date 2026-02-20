# 飞书/钉钉替代邮件方案可行性分析

**日期**: 2026-02-13
**目的**: 解决邮件解析复杂、引用内容污染等问题

---

## 一、当前邮件方案的问题

| 问题 | 严重程度 | 说明 |
|------|----------|------|
| 邮件格式不统一 | 高 | QQ邮箱、Gmail、Outlook 等引用格式各不相同 |
| 引用内容污染 | 高 | 用户回复内容与原始邮件混合，解析困难 |
| 解码错误 | 中 | HTML实体、编码问题（如 `&nbsp;`）|
| 误判命令 | 高 | 引用内容中包含 `approve`、`always` 等关键词 |
| 延迟 | 低 | 邮件到达可能有延迟 |

---

## 二、飞书机器人方案

### 2.1 技术架构

```
Claude Code → 本地 Daemon → 飞书开放平台 API → 用户飞书客户端
                    ↑                              ↓
                    └──── 事件回调 (POST) ←────────┘
```

### 2.2 所需权限

| 权限 | 用途 |
|------|------|
| `读取用户发给机器人的单聊消息` | 接收用户私聊命令 |
| `接收群聊中@机器人消息事件` | 接收群聊中@机器人的命令 |
| `以应用身份发消息` | 发送权限请求通知 |

### 2.3 消息流程

1. **发送通知**: Daemon 调用飞书 API 发送消息卡片（包含 approve/deny 按钮）
2. **用户操作**: 用户点击按钮或回复文本命令
3. **接收回调**: 飞书通过事件订阅 POST 回调到 Daemon 的 HTTP 服务
4. **执行命令**: Daemon 解析回调内容，执行对应操作

### 2.4 优势

- **消息格式统一**: JSON 格式，无需解析邮件
- **即时送达**: 毫秒级延迟
- **交互卡片**: 可使用按钮、下拉框等交互组件
- **无引用污染**: 用户输入就是纯命令

### 2.5 劣势

- **需要公网 IP**: 事件回调需要公网可访问的 URL
- **企业认证**: 需要飞书企业账号
- **额外依赖**: 需要运行 HTTP 服务接收回调

### 2.6 参考文档

- [飞书机器人发消息](https://www.feishu.cn/hc/zh-CN/articles/348229340087)
- [事件订阅](https://open.feishu.cn/document/ukTMukTMukTM/uUTNz4SN1MjL1UzM)
- [FastGPT 飞书接入教程](https://doc.fastgpt.io/docs/use-cases/external-integration/feishu)

---

## 三、钉钉机器人方案

### 3.1 技术架构

```
Claude Code → 本地 Daemon → 钉钉开放平台 API → 用户钉钉客户端
                    ↑                              ↓
                    └──── Outgoing 回调 (POST) ←───┘
```

### 3.2 所需配置

| 配置项 | 说明 |
|--------|------|
| 企业内部机器人 | **必须**，自定义机器人不支持 outgoing |
| 消息接收地址 | HTTPS 公网地址，用于接收回调 |
| 机器人权限 | 消息发送、接收权限 |

### 3.3 Outgoing 机制

当用户：
- 在**单聊**中发消息给机器人
- 在**群聊**中 @机器人

钉钉会将消息 POST 到开发者配置的回调地址。

### 3.4 优势

- **成熟稳定**: 企业广泛使用
- **Outgoing 机制**: 原生支持双向通信
- **互动卡片**: 支持按钮等交互组件

### 3.5 劣势

- **需要公网 IP**: 同飞书
- **企业认证**: 需要钉钉企业账号
- **自定义机器人限制**: 不支持 outgoing，必须用企业内部机器人

### 3.6 参考文档

- [机器人接收消息](https://open.dingtalk.com/document/orgapp/receive-message)
- [企业内部开发机器人](https://open.dingtalk.com/document/robots/enterprise-created-chatbot)
- [钉钉企业机器人outgoing实现](https://www.cnblogs.com/hahaha111122222/p/17706913.html)

---

## 四、方案对比

| 维度 | 邮件 | 飞书 | 钉钉 |
|------|------|------|------|
| 消息解析 | 复杂 | 简单 | 简单 |
| 延迟 | 分钟级 | 毫秒级 | 毫秒级 |
| 公网服务 | 不需要 | **需要** | **需要** |
| 企业账号 | 不需要 | **需要** | **需要** |
| 交互组件 | 无 | 按钮卡片 | 按钮卡片 |
| 可靠性 | 中 | 高 | 高 |
| 开发成本 | 低 | 中 | 中 |

---

## 五、实施建议

### 方案 A: 保留邮件 + 添加飞书/钉钉（推荐）

- 邮件作为备选通道
- 飞书/钉钉作为主要通道
- 代码抽象为统一的消息通道接口

### 方案 B: 完全替换为飞书/钉钉

- 移除邮件相关代码
- 简化代码逻辑
- 风险：单点故障

### 方案 C: 保持现状，优化邮件解析

- 修复现有解析问题
- 成本低，但问题可能持续存在

---

## 六、技术要点

### 公网服务方案

如果本地没有公网 IP，可以使用：

1. **ngrok / frp** - 内网穿透
2. **云服务器** - 部署回调服务
3. **Serverless** - 如阿里云函数计算、腾讯云 SCF

### 消息卡片示例（飞书）

```json
{
  "msg_type": "interactive",
  "card": {
    "elements": [
      {
        "tag": "div",
        "text": { "tag": "lark_md", "content": "**权限请求** #perm_abc123" }
      },
      {
        "tag": "action",
        "actions": [
          {
            "tag": "button",
            "text": { "tag": "plain_text", "content": "批准" },
            "value": { "action": "approve", "request_id": "perm_abc123" }
          },
          {
            "tag": "button",
            "text": { "tag": "plain_text", "content": "拒绝" },
            "value": { "action": "deny", "request_id": "perm_abc123" }
          }
        ]
      }
    ]
  }
}
```

用户点击按钮后，飞书会回调并携带 `value` 内容，无需解析文本。

---

## 七、结论与建议

### 优先级排序

1. **优先完善邮件方案**（当前）
   - 无外部依赖，通用性强
   - 问题在于测试样本不足，而非技术难度
   - 建立样本库后应该能解决大部分问题

2. **钉钉作为备选方案**（中长期）
   - Outgoing 机制简单直接
   - 免费额度（5000-10000次/月）够用
   - 配置相对飞书更简单

3. **飞书作为最后选项**
   - 权限配置复杂
   - 免费额度（10000次/月）更高，但个人场景差异不大

### 开发心得

详见 `docs/lessons-learned.md`：
- 样本驱动开发，而非假设驱动
- 建立完善的测试样本库
- 危险操作必须有多重验证

---

## 参考链接

### 飞书
- [飞书开放平台](https://open.feishu.cn/)
- [机器人发消息](https://www.feishu.cn/hc/zh-CN/articles/348229340087)
- [事件订阅](https://open.feishu.cn/document/ukTMukTMukTM/uUTNz4SN1MjL1UzM)
- [API权限列表](https://open.feishu.cn/document/ukTMukTMukTM/uYTM5UjL2ETO14iNxkTN/scope-list)

### 钉钉
- [钉钉开放平台](https://open.dingtalk.com/)
- [机器人概述](https://open.dingtalk.com/document/group/robot-overview)
- [机器人接收消息](https://open.dingtalk.com/document/orgapp/receive-message)
- [企业内部机器人](https://open.dingtalk.com/document/robots/enterprise-created-chatbot)

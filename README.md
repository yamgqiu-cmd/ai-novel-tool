# 小说转视频分镜工作台

将小说文本自动转换为AI视频生成提示词的工作流应用。

[免上传体验《这颗算试吃》](https://ai-novel-tool.vercel.app/demo.html) · 从三段原创文字读到六个分镜，对照 DeepSeek 当次输出，查看两处镜头修订。也可以离线打开 [案例文件](frontend/demo.html)。

## ✨ 功能

- **两步工作流**：上传小说 → 提炼人物/场景资产 → 生成视频分镜提示词
- **多模型支持**：Claude / DeepSeek / Gemini / GPT，每步可选不同模型
- **提示词保护**：所有提示词模板存储在后端，用户完全无法查看
- **一键导出**：将所有分镜提示词导出为 txt 文件

## 📁 项目结构

```
novel-storyboard-app/
├── api/
│   └── index.py          # 🔒 后端 API（提示词模板在这里，用户看不到）
├── frontend/
│   ├── index.html         # 上传与生成工作台
│   └── demo.html          # 可离线阅读的案例，含实际生成结果
├── requirements.txt       # Python 依赖
├── vercel.json            # Vercel 部署配置
└── README.md
```

## 🚀 部署到 Vercel（5 分钟搞定）

### 第一步：准备代码

1. 在 GitHub 创建一个新仓库
2. 把整个 `novel-storyboard-app` 文件夹内容上传到仓库

### 第二步：部署到 Vercel

1. 打开 [vercel.com](https://vercel.com)，用 GitHub 账号登录
2. 点击 "New Project"
3. 选择你刚才创建的 GitHub 仓库
4. 点击 "Deploy"

### 第三步：配置 API 密钥（关键！）

部署完成后，在 Vercel 项目的 **Settings → Environment Variables** 中添加：

| 变量名              | 值                        | 说明          |
|---------------------|---------------------------|---------------|
| `ANTHROPIC_API_KEY` | `sk-ant-api03-...`        | Claude 密钥   |
| `DEEPSEEK_API_KEY`  | `sk-...`                  | DeepSeek 密钥 |
| `GEMINI_API_KEY`    | `AIza...`                 | Gemini 密钥   |
| `OPENAI_API_KEY`    | `sk-proj-...`             | OpenAI 密钥   |

> ⚠️ 只需配置你实际要用的模型的密钥，不必全部配置。

添加完成后，点击 **Redeploy** 使配置生效。

### 第四步：访问你的应用

部署成功后，Vercel 会给你一个域名如 `https://你的项目.vercel.app`，直接分享给用户即可！

## 🔒 安全说明

### 提示词保护机制

```
用户浏览器（前端）                你的服务器（后端）
    │                                   │
    │  POST /api/extract                │
    │  { novel_text, model }  ────────▶ │
    │                                   │ ← 在这里拼接隐藏的提示词模板
    │                                   │ ← 调用 LLM API
    │  ◀──────── { characters, scenes } │
    │                                   │
```

- 提示词模板只存在于 `api/index.py` 中
- 前端代码中没有任何模板内容
- 用户打开浏览器开发者工具，也只能看到发送了小说文本
- API 密钥存储在 Vercel 环境变量中，不会出现在任何代码中

### 进一步加固（可选）

1. **加登录认证**：在前端加一个密码/邀请码，防止随意访问
2. **限流**：在后端加请求频率限制，防止滥用
3. **域名白名单**：把 `allow_origins` 从 `*` 改为你的实际域名

## 🔧 修改提示词模板

打开 `api/index.py`，找到 `PROMPT_EXTRACT` 和 `PROMPT_STORYBOARD`，修改后重新部署即可。

## 💰 费用说明

- **Vercel**：免费套餐足够个人使用（每月 100GB 带宽）
- **LLM API**：按各家模型的调用计费，费用取决于小说长度和使用频率

"""
小说转视频分镜 - 后端 API
部署在 Vercel Serverless Functions
提示词模板完全隐藏在后端，用户无法看到
"""

import os
import re
import json
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

app = FastAPI()

# 允许前端跨域访问（部署时改为你的实际域名）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境改为 ["https://你的域名.vercel.app"]
    allow_methods=["POST"],
    allow_headers=["*"],
)


# ============================================================
# 🔒 核心机密：提示词模板（用户永远看不到这些内容）
# ============================================================

PROMPT_EXTRACT = """你是一个专业的小说分析师。请仔细阅读以下小说内容，提炼出所有关键资产。

请严格按以下JSON格式输出（不要输出任何其他内容，不要用markdown代码块包裹）：
{
  "characters": [
    {
      "name": "角色名",
      "appearance": "外貌描述（发型、体型、穿着等视觉特征）",
      "personality": "性格特点",
      "role": "在故事中的角色定位"
    }
  ],
  "scenes": [
    {
      "name": "场景名称",
      "description": "场景的视觉描述（环境、光线、氛围等）",
      "mood": "场景情绪基调"
    }
  ],
  "style": "整体故事的视觉风格建议"
}

小说内容：
"""

PROMPT_STORYBOARD = """你是一个专业的影视分镜师和AI视频提示词专家。
基于小说内容和已提炼的资产信息，将故事拆分为连续的视频分镜，
每个分镜生成可直接用于AI视频生成工具（如Sora、Runway、可灵等）的英文提示词。

已提炼的资产：
{assets}

请严格按以下JSON格式输出（不要输出任何其他内容，不要用markdown代码块包裹）：
{{
  "storyboard": [
    {{
      "shot_number": 1,
      "shot_type": "镜头类型（如：全景/中景/特写/俯拍等）",
      "description_cn": "中文镜头描述",
      "prompt_en": "English video generation prompt, cinematic, detailed, include camera movement, lighting, atmosphere",
      "duration": "建议时长（秒）",
      "transition": "转场方式"
    }}
  ]
}}

小说内容：
"""


# ============================================================
# 模型路由器：统一调用不同 LLM 提供商
# ============================================================

# API 密钥从环境变量读取（在 Vercel 后台设置，安全不暴露）
def get_key(model_id: str) -> str:
    key_map = {
        "claude":   "ANTHROPIC_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
        "gemini":   "GEMINI_API_KEY",
        "openai":   "OPENAI_API_KEY",
    }
    env_name = key_map.get(model_id)
    if not env_name:
        raise HTTPException(400, f"不支持的模型: {model_id}")
    key = os.environ.get(env_name)
    if not key:
        raise HTTPException(500, f"服务端未配置 {model_id} 的 API 密钥，请联系管理员")
    return key


async def call_claude(api_key: str, prompt: str) -> str:
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        data = r.json()
        if "error" in data:
            raise HTTPException(502, f"Claude 错误: {data['error']['message']}")
        return "".join(block.get("text", "") for block in data.get("content", []))


async def call_openai_compatible(base_url: str, api_key: str, model: str, prompt: str) -> str:
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            base_url,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 4096,
                "temperature": 0.7,
            },
        )
        data = r.json()
        if "error" in data:
            raise HTTPException(502, f"模型错误: {data['error']}")
        return data["choices"][0]["message"]["content"]


async def call_gemini(api_key: str, prompt: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent?key={api_key}"
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            url,
            headers={"Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": 4096, "temperature": 0.7},
            },
        )
        data = r.json()
        if "error" in data:
            raise HTTPException(502, f"Gemini 错误: {data['error']['message']}")
        return "".join(
            part.get("text", "")
            for part in data["candidates"][0]["content"]["parts"]
        )


async def call_model(model_id: str, full_prompt: str) -> dict:
    """统一入口：根据 model_id 路由到对应的 API"""
    api_key = get_key(model_id)

    if model_id == "claude":
        raw = await call_claude(api_key, full_prompt)
    elif model_id == "deepseek":
        raw = await call_openai_compatible(
            "https://api.deepseek.com/v1/chat/completions",
            api_key, "deepseek-chat", full_prompt,
        )
    elif model_id == "gemini":
        raw = await call_gemini(api_key, full_prompt)
    elif model_id == "openai":
        raw = await call_openai_compatible(
            "https://api.openai.com/v1/chat/completions",
            api_key, "gpt-4o", full_prompt,
        )
    else:
        raise HTTPException(400, "未知模型")

    # 提取 JSON
    match = re.search(r"\{[\s\S]*\}", raw)
    if not match:
        raise HTTPException(502, "模型返回内容无法解析为 JSON")
    return json.loads(match.group())


# ============================================================
# API 接口（用户能看到的只有这些接口，看不到提示词）
# ============================================================

class ExtractRequest(BaseModel):
    novel_text: str          # 小说文本
    model: str = "claude"    # 选用的模型

class StoryboardRequest(BaseModel):
    novel_text: str          # 小说文本
    assets: dict             # 第一步提炼出的资产
    model: str = "claude"    # 选用的模型


@app.post("/api/extract")
async def extract_assets(req: ExtractRequest):
    """第一步：提炼人物和场景资产"""
    # 截取前 12000 字，避免超出上下文限制
    text = req.novel_text[:12000]
    # 🔒 在服务端拼接隐藏的提示词模板
    full_prompt = PROMPT_EXTRACT + text
    result = await call_model(req.model, full_prompt)
    return {"success": True, "data": result}


@app.post("/api/storyboard")
async def generate_storyboard(req: StoryboardRequest):
    """第二步：生成视频分镜提示词"""
    text = req.novel_text[:10000]
    # 🔒 在服务端拼接隐藏的提示词模板
    full_prompt = PROMPT_STORYBOARD.format(assets=json.dumps(req.assets, ensure_ascii=False)) + text
    result = await call_model(req.model, full_prompt)
    return {"success": True, "data": result}


@app.get("/api/health")
async def health():
    """健康检查"""
    return {"status": "ok", "models": ["claude", "deepseek", "gemini", "openai"]}

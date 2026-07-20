"""
Phase 4b - API接口层

用FastAPI把Agent包装成HTTP接口，前端（Streamlit）只通过这一层接口获取数据，
不直接访问数据库/向量库/Agent逻辑。这一层还负责CORS配置，让本地跑在不同端口的
Streamlit前端能正常调用。
"""

from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agent import run as agent_run

app = FastAPI(title="财经新闻分析Agent API")

# 本地开发环境CORS配置：允许所有来源，生产环境需要收紧为具体的前端域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str


class Source(BaseModel):
    title: Optional[str] = None
    source: Optional[str] = None
    url: Optional[str] = None


class AskResponse(BaseModel):
    question: str
    route: str
    reasoning: Optional[str] = None
    company: Optional[str] = None
    sentiment: Optional[str] = None
    answer: str
    sources: list[Source] = []
    timing: dict = {}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    result = agent_run(req.question)
    return result

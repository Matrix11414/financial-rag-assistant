"""
FastAPI主入口 - RAG问答系统API服务
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import query, admin, health
from .middleware.audit import AuditMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="财务智能报表助手 API",
        description="基于混合RAG的报表知识问答系统",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(AuditMiddleware)

    app.include_router(health.router, prefix="/health", tags=["健康检查"])
    app.include_router(query.router, prefix="/api", tags=["问答"])
    app.include_router(admin.router, prefix="/api/admin", tags=["管理"])

    return app


app = create_app()
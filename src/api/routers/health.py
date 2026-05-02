"""
健康检查路由
"""
from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def health_check():
    return {"status": "healthy", "service": "financial-rag-assistant"}


@router.get("/ping")
async def ping():
    return {"message": "pong"}
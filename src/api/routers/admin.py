"""
管理路由 - 报表管理、指标库维护等
"""
from fastapi import APIRouter, Depends

router = APIRouter()


@router.get("/reports")
async def list_reports():
    return {"message": "报表列表接口（待实现）"}


@router.get("/stats")
async def get_stats():
    return {"message": "统计信息接口（待实现）"}
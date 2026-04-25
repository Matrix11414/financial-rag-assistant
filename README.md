# financial-rag-assistant

财务智能报表助手 - 基于混合RAG的报表知识问答系统

## 环境要求

- Windows 11 + WSL2
- Docker Desktop
- Python 3.11+

## 快速启动

1. 复制环境变量模板
```bash
cp .env.example .env
# 编辑 .env 填入你的 API Key
```

2. 启动基础设施
```bash
docker-compose up -d
```

3. 验证服务
```bash
make ps
```

## 项目结构

- `src/` - 核心业务代码
- `infra/` - 基础设施配置
- `storage/` - 本地存储（开发用）
- `tests/` - 测试代码

## 开发文档

详见 `docs/` 目录

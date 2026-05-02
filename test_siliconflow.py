import os
from dotenv import load_dotenv
load_dotenv()

print("=== 检查Embedding方案 ===")

siliconflow_key = os.environ.get('SILICONFLOW_API_KEY', '')
print(f"SILICONFLOW_API_KEY: {'已配置' if siliconflow_key else 'NOT SET'}")

import requests

if siliconflow_key:
    print("\n=== 测试SiliconFlow BGE Embedding API ===")
    headers = {
        'Authorization': f'Bearer {siliconflow_key}',
        'Content-Type': 'application/json'
    }
    payload = {
        'model': 'BAAI/bge-large-zh-v1.5',
        'input': '测试文本'
    }
    try:
        resp = requests.post(
            'https://api.siliconflow.cn/v1/embeddings',
            headers=headers,
            json=payload,
            timeout=30
        )
        print(f"状态码: {resp.status_code}")
        if resp.status_code == 200:
            result = resp.json()
            embedding = result["data"][0]["embedding"]
            print(f"Embedding维度: {len(embedding)}")
            print(f"前5个值: {embedding[:5]}")
            print("SiliconFlow API可用!")
        else:
            print(f"错误: {resp.text[:200]}")
    except Exception as e:
        print(f"请求失败: {e}")
else:
    print("\n需要配置SILICONFLOW_API_KEY")
    print("方案: 访问 https://cloud.siliconflow.cn 注册申请")

print("\n=== 备选方案: 本地Embedding模型 ===")
print("如果API不可用，可使用 sentence-transformers 本地模型")
print("命令: pip install sentence-transformers")

import os
from dotenv import load_dotenv
load_dotenv()

import requests

key = os.environ.get('SILICONFLOW_API_KEY', '')
print(f"API Key: {'已配置 (' + key[:10] + '...)' if key else 'NOT SET'}")

if key:
    print("\n=== 测试SiliconFlow BGE Embedding API ===")
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json'
    }
    payload = {
        'model': 'BAAI/bge-large-zh-v1.5',
        'input': '财务报告利润计算方法'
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
            print("\nSiliconFlow API配置正确，可正常使用!")
        else:
            print(f"错误: {resp.text[:200]}")
    except Exception as e:
        print(f"请求失败: {e}")

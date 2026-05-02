import os
from dotenv import load_dotenv
load_dotenv()

print("=== 环境变量检查 ===")
deepseek_key = os.environ.get('DEEPSEEK_API_KEY', '')
print(f"DEEPSEEK_API_KEY: {'已配置 (' + deepseek_key[:10] + '...)' if deepseek_key else 'NOT SET'}")

siliconflow_key = os.environ.get('SILICONFLOW_API_KEY', '')
print(f"SILICONFLOW_API_KEY: {'已配置' if siliconflow_key else 'NOT SET'}")

# 测试DeepSeek API连接
import requests
if deepseek_key:
    print("\n=== 测试DeepSeek Chat API (验证key是否有效) ===")
    headers = {
        'Authorization': f'Bearer {deepseek_key}',
        'Content-Type': 'application/json'
    }
    payload = {
        'model': 'deepseek-chat',
        'messages': [{'role': 'user', 'content': '你好'}],
        'max_tokens': 10
    }
    try:
        resp = requests.post(
            'https://api.deepseek.com/v1/chat/completions',
            headers=headers,
            json=payload,
            timeout=30
        )
        print(f"Chat API状态码: {resp.status_code}")
        if resp.status_code == 200:
            print("✓ DeepSeek Chat API可用 (KEY有效)")
        else:
            print(f"错误响应: {resp.text[:300]}")
    except Exception as e:
        print(f"Chat请求失败: {e}")

    print("\n=== 测试DeepSeek Embedding API ===")
    embedding_models = ['deepseek-embeddings', 'text-embedding-3-small']
    for model in embedding_models:
        payload = {
            'model': model,
            'input': '测试文本'
        }
        try:
            resp = requests.post(
                'https://api.deepseek.com/v1/embeddings',
                headers=headers,
                json=payload,
                timeout=30
            )
            print(f"模型 {model}: 状态码 {resp.status_code}")
            if resp.status_code == 200:
                result = resp.json()
                embedding = result["data"][0]["embedding"]
                print(f"  Embedding维度: {len(embedding)}")
                print(f"  前5个值: {embedding[:5]}")
                print("✓ Embedding API可用!")
                break
            else:
                print(f"  错误: {resp.text[:150]}")
        except Exception as e:
            print(f"  请求失败: {e}")
else:
    print("\n无法测试: DEEPSEEK_API_KEY未配置")

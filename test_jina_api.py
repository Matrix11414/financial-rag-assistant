import requests

print("=== 测试Jina AI Embedding API (免费, 国内可访问) ===")

jina_key = input("请输入Jina AI API Key (或直接回车跳过): ").strip()

if not jina_key:
    print("未提供Key，跳过测试")
    exit(0)

headers = {
    'Authorization': f'Bearer {jina_key}',
    'Content-Type': 'application/json'
}

test_texts = ['测试文本', '利润怎么算', '财务报表']

for model in ['jina-embeddings-v3', 'jina-clip']:
    print(f"\n测试模型: {model}")
    payload = {
        'model': model,
        'input': test_texts
    }
    try:
        resp = requests.post(
            'https://api.jina.ai/v1/embeddings',
            headers=headers,
            json=payload,
            timeout=30
        )
        print(f"  状态码: {resp.status_code}")
        if resp.status_code == 200:
            result = resp.json()
            embedding = result["data"][0]["embedding"]
            print(f"  Embedding维度: {len(embedding)}")
            print(f"  前3个值: {embedding[:3]}")
            print("  Jina API可用!")
            break
        else:
            print(f"  错误: {resp.text[:100]}")
    except Exception as e:
        print(f"  请求失败: {e}")

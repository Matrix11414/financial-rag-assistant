import os
from dotenv import load_dotenv
load_dotenv()

print("=== 测试本地Embedding模型 (sentence-transformers) ===")

try:
    from sentence_transformers import SentenceTransformer
    print("sentence-transformers 已安装")

    print("\n加载模型: all-MiniLM-L6-v2 (英文为主, 快速测试)")
    model = SentenceTransformer('all-MiniLM-L6-v2')

    test_texts = ['测试文本', '利润怎么算', '财务报表']
    embeddings = model.encode(test_texts)

    print(f"Embedding维度: {embeddings[0].shape[0]}")
    print(f"测试文本数量: {len(test_texts)}")
    print("本地模型可用!")

except ImportError:
    print("sentence-transformers 未安装")
    print("安装命令: pip install sentence-transformers")
except Exception as e:
    print(f"模型加载失败: {e}")

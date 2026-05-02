import chromadb

print("=== 测试Chroma查询返回结构 ===")

client = chromadb.PersistentClient(path="./storage/chroma")
collection = client.get_or_create_collection(name="test_check")

print(f"Collection: {collection.name}")
print(f"Count: {collection.count()}")

# 添加测试数据
collection.add(
    ids=["test1"],
    documents=["测试文档"],
    embeddings=[[0.1] * 10],
    metadatas=[{"type": "test"}]
)

# 查询
result = collection.query(
    query_embeddings=[[0.1] * 10],
    n_results=1
)

print("\n=== Chroma查询返回结构 ===")
print(f"Keys: {result.keys()}")
for key, value in result.items():
    print(f"{key}: {type(value)} = {value}")

print("\n=== 测试不同情况 ===")
# 测试空结果
result_empty = collection.query(
    query_embeddings=[[0.1] * 10],
    n_results=5
)
print(f"空查询IDs: {result_empty.get('ids', [])}")
print(f"空查询结果数: {len(result_empty.get('ids', [[]])[0]) if result_empty.get('ids') else 0}")

"""
Phase 3a - 建立向量索引

从 raw_news + news_analysis 联表读取所有 content_type='normal_text' 的新闻，
用 bge-small-zh 模型编码成向量，存入本地持久化的 Chroma 向量库。

用 upsert（不是insert），保证脚本可以重复运行：新增新闻会补充索引，
已有新闻会覆盖更新，不会产生重复向量。
"""

import chromadb
from chromadb.utils import embedding_functions

from storage.db import get_connection

CHROMA_PATH = "data/chroma_db"
COLLECTION_NAME = "finance_news"


_collection = None


def get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="BAAI/bge-small-zh-v1.5"
        )
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_fn,
        )
    return _collection


def fetch_indexable_news(conn) -> list:
    cursor = conn.execute(
        """
        SELECT r.id, r.symbol, r.title, r.source, r.url, r.publish_time,
               a.cleaned_content, a.companies, a.sentiment_llm_label
        FROM raw_news r
        JOIN news_analysis a ON r.id = a.news_id
        WHERE a.content_type = 'normal_text'
        """
    )
    return cursor.fetchall()


def main():
    conn = get_connection()
    rows = fetch_indexable_news(conn)
    conn.close()

    print(f"待索引新闻: {len(rows)}条")

    if not rows:
        print("没有可索引的新闻，请先确认Phase 2处理层已经跑过。")
        return

    collection = get_collection()

    ids = []
    documents = []
    metadatas = []

    for row in rows:
        news_id, symbol, title, source, url, publish_time, cleaned_content, companies, sentiment = row
        # 标题+正文一起编码，语义信息更完整
        document_text = f"{title}\n{cleaned_content}"

        ids.append(str(news_id))
        documents.append(document_text)
        metadatas.append({
            "symbol": symbol or "",
            "title": title or "",
            "source": source or "",
            "url": url or "",
            "publish_time": publish_time or "",
            "companies": companies or "",
            "sentiment_llm_label": sentiment or "",
        })

    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    print(f"✓ 已索引 {len(ids)} 条新闻到 Chroma（collection: {COLLECTION_NAME}）")


if __name__ == "__main__":
    main()

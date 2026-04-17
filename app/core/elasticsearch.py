from elasticsearch import AsyncElasticsearch
from app.core.config import settings

_es_client: AsyncElasticsearch | None = None


def get_es_client() -> AsyncElasticsearch:
    """获取 Elasticsearch 客户端单例"""
    global _es_client
    if _es_client is None:
        kwargs = {"hosts": [settings.ELASTICSEARCH_URL]}
        if settings.ELASTICSEARCH_USERNAME and settings.ELASTICSEARCH_PASSWORD:
            kwargs["basic_auth"] = (
                settings.ELASTICSEARCH_USERNAME,
                settings.ELASTICSEARCH_PASSWORD,
            )
        _es_client = AsyncElasticsearch(**kwargs)
    return _es_client


async def close_es_client():
    """关闭 Elasticsearch 连接"""
    global _es_client
    if _es_client is not None:
        await _es_client.close()
        _es_client = None


async def ensure_index_template():
    """创建索引模板，自动管理日志索引的 mapping"""
    es = get_es_client()
    template_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-template"

    template_body = {
        "index_patterns": [f"{settings.ELASTICSEARCH_INDEX_PREFIX}-*"],
        "template": {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
            },
            "mappings": {
                "properties": {
                    "timestamp": {"type": "date"},
                    "method": {"type": "keyword"},
                    "path": {"type": "keyword"},
                    "full_url": {"type": "text"},
                    "query_params": {"type": "text"},
                    "request_body": {"type": "text"},
                    "status_code": {"type": "integer"},
                    "response_body": {"type": "text"},
                    "duration_ms": {"type": "float"},
                    "client_ip": {"type": "keyword"},
                    "user_agent": {"type": "text"},
                    "request_id": {"type": "keyword"},
                }
            },
        },
    }

    await es.indices.put_index_template(name=template_name, body=template_body)

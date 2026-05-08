from elasticsearch import AsyncElasticsearch
from app.core.config import settings

_es_client: AsyncElasticsearch = None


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
    """创建索引模板 + ILM 策略，自动管理日志索引的生命周期
    
    P2 #35 修复：
    - 创建 ILM 策略：热数据 7 天 → 删除 30 天
    - 索引模板绑定 ILM 策略，自动滚动到新索引
    - 审计日志索引与访问日志索引分别管理
    """
    es = get_es_client()

    # ==================== 1. 创建 ILM 策略 ====================
    # 访问日志：热阶段 7 天（频繁查询），30 天后删除
    ilm_policy_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-ilm-policy"
    ilm_policy_body = {
        "policy": {
            "phases": {
                "hot": {
                    "min_age": "0ms",
                    "actions": {
                        "rollover": {
                            "max_age": "1d",       # 每天滚动一次
                            "max_primary_shard_size": "50gb",
                        },
                        "set_priority": {"priority": 100},
                    },
                },
                "warm": {
                    "min_age": "7d",
                    "actions": {
                        "shrink": {"number_of_shards": 1},
                        "forcemerge": {"max_num_segments": 1},
                        "set_priority": {"priority": 50},
                    },
                },
                "delete": {
                    "min_age": "30d",
                    "actions": {
                        "delete": {},
                    },
                },
            }
        }
    }

    try:
        await es.ilm.put_lifecycle(name=ilm_policy_name, body=ilm_policy_body)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to create ILM policy: {e}")

    # 审计日志 ILM：热阶段 7 天，删除 180 天
    audit_ilm_policy_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-ilm-policy"
    audit_ilm_policy_body = {
        "policy": {
            "phases": {
                "hot": {
                    "min_age": "0ms",
                    "actions": {
                        "rollover": {
                            "max_age": "1d",
                            "max_primary_shard_size": "50gb",
                        },
                        "set_priority": {"priority": 100},
                    },
                },
                "warm": {
                    "min_age": "7d",
                    "actions": {
                        "shrink": {"number_of_shards": 1},
                        "forcemerge": {"max_num_segments": 1},
                        "set_priority": {"priority": 50},
                    },
                },
                "cold": {
                    "min_age": "30d",
                    "actions": {
                        "set_priority": {"priority": 0},
                    },
                },
                "delete": {
                    "min_age": "180d",
                    "actions": {
                        "delete": {},
                    },
                },
            }
        }
    }

    try:
        await es.ilm.put_lifecycle(name=audit_ilm_policy_name, body=audit_ilm_policy_body)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to create audit ILM policy: {e}")

    # ==================== 2. 创建访问日志索引模板 ====================
    template_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-template"

    template_body = {
        "index_patterns": [f"{settings.ELASTICSEARCH_INDEX_PREFIX}-*"],
        "priority": 0,  # 通用模板优先级低，更具体的模板会覆盖
        "template": {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
                "lifecycle.name": ilm_policy_name,
                "lifecycle.rollover_alias": settings.ELASTICSEARCH_INDEX_PREFIX,
            },
            "mappings": {
                "properties": {
                    "timestamp": {"type": "date"},
                    "request_id": {"type": "keyword"},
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
                    "user_id": {"type": "keyword"},
                    "username": {"type": "keyword"},
                }
            },
        },
    }

    await es.indices.put_index_template(name=template_name, body=template_body)

    # ==================== 3. 创建审计日志索引模板 ====================
    audit_template_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-template"

    audit_template_body = {
        "index_patterns": [f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*"],
        "priority": 100,  # 审计模板更具体，需要比通用模板优先级更高
        "template": {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
                "lifecycle.name": audit_ilm_policy_name,
                "lifecycle.rollover_alias": f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit",
            },
            "mappings": {
                "properties": {
                    "timestamp": {"type": "date"},
                    "request_id": {"type": "keyword"},
                    "method": {"type": "keyword"},
                    "path": {"type": "keyword"},
                    "full_url": {"type": "text"},
                    "query_params": {"type": "text"},
                    "request_body": {"type": "text"},
                    "status_code": {"type": "integer"},
                    "duration_ms": {"type": "float"},
                    "client_ip": {"type": "keyword"},
                    "user_agent": {"type": "text"},
                    "user_id": {"type": "keyword"},
                    "username": {"type": "keyword"},
                    "auth_type": {"type": "keyword"},
                    "phase": {"type": "keyword"},
                    "module": {"type": "keyword"},
                }
            },
        },
    }

    try:
        await es.indices.put_index_template(name=audit_template_name, body=audit_template_body)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to create audit index template: {e}")

    # ==================== 4. 创建初始索引（如果不存在）====================
    initial_index = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-000001"
    if not await es.indices.exists(index=initial_index):
        await es.indices.create(
            index=initial_index,
            body={
                "aliases": {
                    settings.ELASTICSEARCH_INDEX_PREFIX: {"is_write_index": True}
                }
            },
        )

    audit_initial_index = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-000001"
    if not await es.indices.exists(index=audit_initial_index):
        try:
            await es.indices.create(
                index=audit_initial_index,
                body={
                    "aliases": {
                        f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit": {"is_write_index": True}
                    }
                },
            )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Failed to create initial audit index: {e}")

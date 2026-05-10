import os

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "your-key")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")
GROBID_URL = os.getenv("GROBID_URL", "http://localhost:8070")
CELERY_BROKER = os.getenv("CELERY_BROKER", "redis://localhost:6379/0")
LLM_API_KEY = os.getenv("LLM_API_KEY", "your-key")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://uni-api.cstcloud.cn/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-v4-flash")   # 或 glm-4-flash
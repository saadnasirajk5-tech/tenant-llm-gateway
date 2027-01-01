# tests/conftest.py — teaching pattern
import os

os.environ.setdefault("PRIMARY_LLM_API_KEY", "test-primary-key")
os.environ.setdefault("PRIMARY_LLM_BASE_URL", "https://api.groq.com/openai/v1")
os.environ.setdefault("PRIMARY_LLM_MODEL", "qwen/qwen3.8-27b")

os.environ.setdefault("FALLBACK_LLM_API_KEY", "test-fallback-key")
os.environ.setdefault(
    "FALLBACK_LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"
)
os.environ.setdefault("FALLBACK_LLM_MODEL", "gemini-2.5-flash")

os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/testdb")
os.environ.setdefault("WEBHOOK_SECRET", "test-webhook-secret")

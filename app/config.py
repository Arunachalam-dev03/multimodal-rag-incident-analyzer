"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from .env file or environment variables."""

    # OpenAI
    openai_api_key: str = Field(default="", description="OpenAI API key")
    llm_model: str = Field(default="gpt-4o-mini", description="LLM model name")

    # Qdrant
    qdrant_host: str = Field(default="localhost", description="Qdrant host")
    qdrant_port: int = Field(default=6333, description="Qdrant port")
    collection_name: str = Field(default="infra_docs", description="Qdrant collection name")

    # Embedding Models
    text_model: str = Field(default="all-MiniLM-L6-v2", description="SentenceTransformer model")
    clip_model: str = Field(default="ViT-B/32", description="CLIP model name")

    # App
    app_host: str = Field(default="0.0.0.0", description="App host")
    app_port: int = Field(default=8000, description="App port")
    debug: bool = Field(default=True, description="Debug mode")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()

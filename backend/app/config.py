from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "glean-replacement"
    database_url: str = Field(default="postgresql+psycopg2://postgres:postgres@db:5432/glean")
    opensearch_url: str = Field(default="http://search:9200")
    opensearch_index: str = Field(default="indexed_documents")
    api_token: str = Field(default="")
    index_batch_size: int = Field(default=200)
    sync_interval_hours: int = Field(default=24)
    workers_sync_batch: int = Field(default=200)

    class Config:
        env_file = ".env"
        env_prefix = "GLEAN_"


settings = Settings()

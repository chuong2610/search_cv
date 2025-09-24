from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    COSMOS_ENDPOINT: str = "COSMOS_ENDPOINT"
    COSMOS_KEY: str = "COSMOS_KEY"
    COSMOS_DB_NAME: str = "authdb"
    COSMOS_CONTAINER_NAME: str = "cv"

    AZURE_SEARCH_ENDPOINT: str
    AZURE_SEARCH_KEY: str
    SEARCH_CV_INDEX_NAME: str

    WEIGHT_SEMANTIC: float
    WEIGHT_BM25: float
    WEIGHT_VECTOR: float
    WEIGHT_BUSINESS: float

    AUTHORS_WEIGHT_SEMANTIC: float
    AUTHORS_WEIGHT_BM25: float
    AUTHORS_WEIGHT_VECTOR: float
    AUTHORS_WEIGHT_BUSINESS: float

    FRESHNESS_HALFLIFE_DAYS: int
    FRESHNESS_WINDOW_DAYS: int

    LLM_PROVIDER: str
    AZURE_OPENAI_CHAT_MODEL: str
    AZURE_OPENAI_EMBED_MODEL: str
    EMBED_MODEL_DIMENSION: int
    AZURE_OPENAI_API_KEY: str
    AZURE_OPENAI_ENDPOINT: str
    AZURE_OPENAI_API_VERSION: str


    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
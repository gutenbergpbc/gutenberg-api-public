from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://gutenberg:gutenberg@localhost:5432/gutenberg"

    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    s3_bucket: str = "gutenbergdev"
    s3_region: str = "us-west-1"

    openrouter_api_key: str = ""
    hf_token: str = ""
    internal_webhook_secret: str = "changeme"
    api_base_url: str = ""
    modal_endpoint_url: str = ""
    modal_auth_secret: str = ""

    # Cloud-only features (billing, premium autointerp, rate limiting)
    gutenberg_cloud: bool = False
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

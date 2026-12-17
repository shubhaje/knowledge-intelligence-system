"""Document storage. Uses Amazon S3 when AWS settings are present, otherwise ./uploads."""
import logging
from pathlib import Path

from app import config

logger = logging.getLogger(__name__)


class StorageService:
    def __init__(self):
        self.use_s3 = config.s3_enabled()
        if self.use_s3:
            import boto3

            self.client = boto3.client(
                "s3",
                aws_access_key_id=config.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=config.AWS_SECRET_ACCESS_KEY,
                region_name=config.AWS_REGION,
            )
            logger.info("Storage: S3 bucket %s", config.S3_BUCKET_NAME)
        else:
            config.LOCAL_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            logger.info("Storage: local folder %s", config.LOCAL_UPLOAD_DIR)

    def _local_path(self, key: str) -> Path:
        root = config.LOCAL_UPLOAD_DIR.resolve()
        path = (root / key).resolve()
        if root not in path.parents:  # block path traversal
            raise ValueError("Invalid storage key")
        return path

    def upload_bytes(self, data: bytes, key: str) -> str:
        """Store a file under `key` (for example users/<id>/report.pdf)."""
        if self.use_s3:
            self.client.put_object(Bucket=config.S3_BUCKET_NAME, Key=key, Body=data)
            return f"s3://{config.S3_BUCKET_NAME}/{key}"
        path = self._local_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def get_file(self, key: str) -> bytes:
        if self.use_s3:
            obj = self.client.get_object(Bucket=config.S3_BUCKET_NAME, Key=key)
            return obj["Body"].read()
        return self._local_path(key).read_bytes()

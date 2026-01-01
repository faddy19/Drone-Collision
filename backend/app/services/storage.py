"""Object storage service for MinIO/S3."""

from datetime import timedelta
from typing import Optional, BinaryIO
from functools import lru_cache

from minio import Minio
from minio.error import S3Error

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageService:
    """S3-compatible storage service using MinIO."""

    def __init__(self):
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        self._ensure_buckets()

    def _ensure_buckets(self):
        """Ensure required buckets exist."""
        buckets = [
            settings.ARTIFACTS_BUCKET,
            settings.MODELS_BUCKET,
            settings.REPORTS_BUCKET,
        ]
        for bucket in buckets:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info("bucket_created", bucket=bucket)
            except S3Error as e:
                logger.error("bucket_creation_error", bucket=bucket, error=str(e))

    def upload_file(
        self,
        bucket: str,
        object_name: str,
        file_path: str,
        content_type: Optional[str] = None,
    ) -> str:
        """Upload a file to storage."""
        try:
            self.client.fput_object(
                bucket,
                object_name,
                file_path,
                content_type=content_type,
            )
            return f"{bucket}/{object_name}"
        except S3Error as e:
            logger.error(
                "upload_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    def upload_data(
        self,
        bucket: str,
        object_name: str,
        data: BinaryIO,
        length: int,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload binary data to storage."""
        try:
            self.client.put_object(
                bucket,
                object_name,
                data,
                length,
                content_type=content_type,
            )
            return f"{bucket}/{object_name}"
        except S3Error as e:
            logger.error(
                "upload_data_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    def download_file(
        self,
        bucket: str,
        object_name: str,
        file_path: str,
    ) -> None:
        """Download a file from storage."""
        try:
            self.client.fget_object(bucket, object_name, file_path)
        except S3Error as e:
            logger.error(
                "download_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    def get_object(self, bucket: str, object_name: str) -> bytes:
        """Get object data as bytes."""
        try:
            response = self.client.get_object(bucket, object_name)
            return response.read()
        except S3Error as e:
            logger.error(
                "get_object_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise
        finally:
            response.close()
            response.release_conn()

    def delete_object(self, bucket: str, object_name: str) -> None:
        """Delete an object from storage."""
        try:
            self.client.remove_object(bucket, object_name)
        except S3Error as e:
            logger.error(
                "delete_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    def generate_presigned_upload_url(
        self,
        object_name: str,
        bucket: Optional[str] = None,
        expires_in: int = 3600,
    ) -> str:
        """Generate a pre-signed URL for uploading."""
        bucket = bucket or settings.ARTIFACTS_BUCKET
        try:
            url = self.client.presigned_put_object(
                bucket,
                object_name,
                expires=timedelta(seconds=expires_in),
            )
            return url
        except S3Error as e:
            logger.error(
                "presigned_upload_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    def generate_presigned_download_url(
        self,
        object_name: str,
        bucket: Optional[str] = None,
        expires_in: int = 3600,
    ) -> str:
        """Generate a pre-signed URL for downloading."""
        bucket = bucket or settings.ARTIFACTS_BUCKET
        try:
            url = self.client.presigned_get_object(
                bucket,
                object_name,
                expires=timedelta(seconds=expires_in),
            )
            return url
        except S3Error as e:
            logger.error(
                "presigned_download_error",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    def list_objects(
        self,
        bucket: str,
        prefix: Optional[str] = None,
        recursive: bool = True,
    ) -> list[dict]:
        """List objects in a bucket."""
        try:
            objects = self.client.list_objects(
                bucket,
                prefix=prefix,
                recursive=recursive,
            )
            return [
                {
                    "name": obj.object_name,
                    "size": obj.size,
                    "last_modified": obj.last_modified,
                    "etag": obj.etag,
                }
                for obj in objects
            ]
        except S3Error as e:
            logger.error(
                "list_objects_error",
                bucket=bucket,
                prefix=prefix,
                error=str(e),
            )
            raise

    def object_exists(self, bucket: str, object_name: str) -> bool:
        """Check if an object exists."""
        try:
            self.client.stat_object(bucket, object_name)
            return True
        except S3Error:
            return False


@lru_cache()
def get_storage_service() -> StorageService:
    """Get cached storage service instance."""
    return StorageService()

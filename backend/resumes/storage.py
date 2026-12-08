from pathlib import Path
from typing import Protocol

from django.conf import settings


class FileStorage(Protocol):
    """Where resume files are kept: local disk with Docker Compose, private S3 on AWS (ADR-0008)."""

    def save(self, key: str, content: bytes) -> None: ...

    def open(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...


class LocalFileStorage:
    """Keeps files in a folder no URL serves, so only the backend can read them."""

    def __init__(self, root_path):
        self.root_path = Path(root_path)

    def save(self, key, content):
        self.root_path.mkdir(parents=True, exist_ok=True)
        # 'xb' refuses to overwrite, so a repeated key can never replace another student's file.
        with open(self._path(key), 'xb') as file:
            file.write(content)

    def open(self, key):
        return self._path(key).read_bytes()

    def delete(self, key):
        self._path(key).unlink(missing_ok=True)

    def _path(self, key):
        return self.root_path / _checked(key)


class S3FileStorage:
    """Keeps files in a private S3 bucket. The bucket blocks all public access (backend README).

    boto3 finds credentials the usual way: the ECS task role on AWS, or a local AWS profile.
    """

    PREFIX = 'resumes/'

    def __init__(self, bucket, client=None):
        self.bucket = bucket
        if client is None:
            import boto3

            client = boto3.client('s3')
        self.client = client

    def save(self, key, content):
        # IfNoneMatch refuses to overwrite, as 'xb' does on disk.
        self.client.put_object(
            Bucket=self.bucket,
            Key=self._object_key(key),
            Body=content,
            IfNoneMatch='*',
            ServerSideEncryption='AES256',
        )

    def open(self, key):
        return self.client.get_object(Bucket=self.bucket, Key=self._object_key(key))['Body'].read()

    def delete(self, key):
        self.client.delete_object(Bucket=self.bucket, Key=self._object_key(key))

    def _object_key(self, key):
        return self.PREFIX + _checked(key)


def _checked(key):
    # Keys come from the service, never from the request; this guards against a bad caller.
    if Path(key).name != key or '\\' in key:
        raise ValueError(f'Not a storage key: {key!r}')
    return key


def default_storage():
    if settings.RESUME_STORAGE == 's3':
        return S3FileStorage(settings.RESUME_S3_BUCKET)
    return LocalFileStorage(settings.RESUME_FILES_DIR)

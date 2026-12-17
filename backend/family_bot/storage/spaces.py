from datetime import timedelta

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from family_bot.config import MediaStorage
from family_bot.storage.ports import StoreFailed


class SpacesMediaStore:
    """Adapter: the MediaStore port on a DigitalOcean Spaces bucket, through its S3 API. The only file that imports
    boto3. The bucket is private and its key may use only that bucket (docs/runbooks/deploy.md).
    """

    def __init__(self, storage: MediaStorage) -> None:
        self._bucket = storage.bucket
        self._client = boto3.client(
            "s3",
            region_name=storage.region,
            endpoint_url=f"https://{storage.region}.digitaloceanspaces.com",
            aws_access_key_id=storage.access_key_id,
            aws_secret_access_key=storage.secret_access_key,
            # The bot waits on each call, so a store that is down must fail fast; the nightly job tries again.
            # A 20 MB video still has a minute to upload.
            config=Config(
                signature_version="s3v4",
                connect_timeout=5,
                read_timeout=60,
                retries={"mode": "standard", "max_attempts": 2},
            ),
        )

    def put(self, key: str, data: bytes, media_type: str) -> None:
        try:
            self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=media_type)
        except (BotoCoreError, ClientError) as error:
            raise StoreFailed(str(error)) from error

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as error:
            raise StoreFailed(str(error)) from error

    def link(self, key: str, expires_in: timedelta) -> str:
        # Signed here, with no request to the store, so it cannot fail on the network.
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=int(expires_in.total_seconds()),
        )

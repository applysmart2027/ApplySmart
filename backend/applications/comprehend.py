import boto3
from botocore.exceptions import BotoCoreError, ClientError

from .domain import PostingExtractionError


class ComprehendClient:
    """The only code that calls Amazon Comprehend. Tests give the service a test double instead."""

    def detect_entities(self, text):
        try:
            # The ApplySmart AWS account denies regional services outside us-east-2.
            comprehend = boto3.client('comprehend', region_name='us-east-2')
            return comprehend.detect_entities(Text=text, LanguageCode='en')['Entities']
        except (BotoCoreError, ClientError) as error:
            raise PostingExtractionError('service unavailable') from error

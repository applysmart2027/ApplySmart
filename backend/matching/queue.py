import json
import logging
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import close_old_connections

from .worker import process_comparison

logger = logging.getLogger(__name__)
VISIBILITY_TIMEOUT = 120
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='matching-worker')


def enqueue_comparison(comparison_id):
    if settings.MATCHING_QUEUE_BACKEND == 'local':
        _executor.submit(_process_local, comparison_id)
    elif settings.MATCHING_QUEUE_BACKEND == 'sqs':
        SqsQueue.from_settings().send(comparison_id)
    else:
        raise ImproperlyConfigured('MATCHING_QUEUE_BACKEND must be local or sqs.')


def _process_local(comparison_id):
    close_old_connections()
    try:
        process_comparison(comparison_id, VISIBILITY_TIMEOUT)
    except Exception as error:
        logger.error('Local comparison %s could not run (%s)', comparison_id, type(error).__name__)
    finally:
        close_old_connections()


class SqsQueue:
    def __init__(self, client, url):
        self.client = client
        self.url = url

    @classmethod
    def from_settings(cls):
        url = settings.MATCHING_SQS_QUEUE_URL
        if not url:
            raise ImproperlyConfigured('MATCHING_SQS_QUEUE_URL is required for SQS.')
        client = boto3.client(
            'sqs',
            region_name=settings.MATCHING_AWS_REGION,
            config=Config(connect_timeout=5, read_timeout=25, retries={'mode': 'standard'}),
        )
        return cls(client, url)

    def send(self, comparison_id):
        self.client.send_message(
            QueueUrl=self.url, MessageBody=json.dumps({'comparisonId': comparison_id}),
        )

    def poll_once(self):
        # Fetch a single message so its visibility window covers its own processing time.
        response = self.client.receive_message(
            QueueUrl=self.url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
            VisibilityTimeout=VISIBILITY_TIMEOUT,
        )
        for message in response.get('Messages', []):
            try:
                payload = json.loads(message.get('Body', ''))
                identifier = payload.get('comparisonId') if isinstance(payload, dict) else None
            except (ValueError, TypeError, RecursionError):
                identifier = None

            valid = type(identifier) is int and 0 < identifier <= (2**63 - 1)
            if not valid:
                logger.warning('Discarding an invalid matching queue message')

            if not valid or process_comparison(identifier, VISIBILITY_TIMEOUT):
                self.client.delete_message(QueueUrl=self.url, ReceiptHandle=message['ReceiptHandle'])

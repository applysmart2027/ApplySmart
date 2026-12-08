from time import sleep

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections

from matching.queue import SqsQueue


class Command(BaseCommand):
    help = 'Poll SQS for matching comparison jobs.'

    def handle(self, *args, **options):
        if settings.MATCHING_QUEUE_BACKEND != 'sqs':
            raise CommandError('Set MATCHING_QUEUE_BACKEND=sqs to run the SQS worker.')
        try:
            queue = SqsQueue.from_settings()
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from error

        self.stdout.write('Matching worker is polling SQS.')
        try:
            while True:
                close_old_connections()
                try:
                    queue.poll_once()
                except (BotoCoreError, ClientError, DatabaseError) as error:
                    self.stderr.write(f'Matching worker will retry polling ({type(error).__name__}).')
                    sleep(5)
        except KeyboardInterrupt:
            self.stdout.write('Matching worker stopped.')
        finally:
            close_old_connections()

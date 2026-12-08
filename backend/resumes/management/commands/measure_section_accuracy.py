from django.core.management.base import BaseCommand

from resumes.accuracy import SAMPLES_DIR, measure, report


class Command(BaseCommand):
    help = (
        'Parses each sample resume PDF and compares its sections with the JSON file of the same '
        'name. Prints the results as Markdown tables.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--samples', default=str(SAMPLES_DIR), help='Folder of PDF and JSON pairs.'
        )

    def handle(self, *args, samples, **options):
        results = measure(samples)
        if not results:
            self.stderr.write(f'No PDF files in {samples}.')
            return
        self.stdout.write(report(results))

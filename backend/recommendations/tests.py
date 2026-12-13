from datetime import date
from unittest import mock
from django.test import SimpleTestCase, TestCase
from django.contrib.auth.models import User
from applications.domain import ApplicationRecord, Contact
from . import services
from .domain import calculate_progress


def record(**changes):
    fields = {
        'id': 1,
        'owner_id': 1,
        'job_title': 'Junior Cloud Developer',
        'employer': 'Northwind Logistics',
        'posting_url': '',
        'status': 'Applied',
        'deadline': None,
        'contact': Contact(name='', email=''),
        'resume_id': '',
        'resume_name': '',
        'notes': '',
        'location': '',
        'posting_text': '',
        'skills': [],
    }

    return ApplicationRecord(**(fields | changes))


class ProgressRulesTests(SimpleTestCase):
    def test_no_records_returns_empty_progress(self):
        progress = calculate_progress([], date(2026, 12, 8))

        self.assertEqual(
            progress.counts_by_stage,
            {
                'Saved': 0,
                'Applied': 0,
                'Interview': 0,
                'Offer': 0,
                'Rejected': 0,
                'Withdrawn': 0,
            },
        )
        self.assertEqual(progress.response_rate, 0.0)
        self.assertEqual(progress.upcoming_deadlines, [])


    def test_records_are_counted_by_stage(self):
        records = [
            record(id=1, status='Saved'),
            record(id=2, status='Applied'),
            record(id=3, status='Applied'),
            record(id=4, status='Interview'),
            record(id=5, status='Offer'),
            record(id=6, status='Rejected'),
            record(id=7, status='Withdrawn'),
        ]

        progress = calculate_progress(records, date(2026, 12, 8))

        self.assertEqual(progress.counts_by_stage['Saved'], 1)
        self.assertEqual(progress.counts_by_stage['Applied'], 2)
        self.assertEqual(progress.counts_by_stage['Interview'], 1)
        self.assertEqual(progress.counts_by_stage['Offer'], 1)
        self.assertEqual(progress.counts_by_stage['Rejected'], 1)
        self.assertEqual(progress.counts_by_stage['Withdrawn'], 1)


    def test_response_rate_uses_submitted_applications(self):
        records = [
            record(id=1, status='Applied'),
            record(id=2, status='Applied'),
            record(id=3, status='Interview'),
            record(id=4, status='Offer'),
            record(id=5, status='Rejected'),
        ]

        progress = calculate_progress(records, date(2026, 12, 8))

        self.assertEqual(progress.response_rate, 60.0)


    def test_upcoming_deadlines_are_sorted_and_filtered(self):
        records = [
            record(
                id=1,
                status='Applied',
                job_title='Cloud Developer',
                deadline=date(2026, 12, 15),
            ),
            record(
                id=2,
                status='Interview',
                job_title='Software Developer',
                deadline=date(2026, 12, 10),
            ),
            record(
                id=3,
                status='Rejected',
                deadline=date(2026, 12, 9),
            ),
            record(
                id=4,
                status='Withdrawn',
                deadline=date(2026, 12, 11),
            ),
            record(
                id=5,
                status='Applied',
                deadline=date(2026, 12, 7),
            ),
        ]

        progress = calculate_progress(records, date(2026, 12, 8))

        self.assertEqual(
            [item.application_id for item in progress.upcoming_deadlines],
            [2, 1],
        )


class ProgressServiceTests(SimpleTestCase):
    @mock.patch('recommendations.services.applications.list_application_records')
    def test_progress_reads_records_through_applications_service(self, list_records):
        student = mock.Mock()
        list_records.return_value = [
            record(status='Applied'),
        ]

        progress = services.get_progress(
            student,
            today=date(2026, 12, 8),
        )

        list_records.assert_called_once_with(student)
        self.assertEqual(progress.counts_by_stage['Applied'], 1)


class ProgressSummaryApiTests(TestCase):

    def setUp(self):
        self.student = User.objects.create_user('student')
        self.other = User.objects.create_user('other')

    def create_record(self, user, title, stage, deadline=''):
        self.client.force_login(user)

        response = self.client.post(
            '/api/applications/',
            {
                'jobTitle': title,
                'employer': 'Deloitte',
                'status': stage,
                'deadline': deadline,
            },
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 201)

    def test_progress_requires_sign_in(self):
        response = self.client.get('/api/recommendations/progress/')

        self.assertEqual(response.status_code, 403)

    def test_empty_progress(self):
        self.client.force_login(self.student)

        response = self.client.get('/api/recommendations/progress/')
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(sum(data['countsByStage'].values()), 0)
        self.assertEqual(data['responseRate'], 0.0)
        self.assertEqual(data['upcomingDeadlines'], [])

    def test_progress_only_includes_students_records(self):
        self.create_record(
            self.student,
            'Cloud Developer Intern',
            'Applied',
            '2099-01-15',
        )

        self.create_record(self.student, 'Software Developer', 'Interview')
        self.create_record(self.other, 'Private Job', 'Offer')

        self.client.force_login(self.student)

        response = self.client.get('/api/recommendations/progress/')
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['countsByStage']['Applied'], 1)
        self.assertEqual(data['countsByStage']['Interview'], 1)
        self.assertEqual(data['countsByStage']['Offer'], 0)
        self.assertEqual(data['responseRate'], 50.0)
        self.assertEqual(len(data['upcomingDeadlines']), 1)
        self.assertEqual(
            data['upcomingDeadlines'][0]['jobTitle'],
            'Cloud Developer Intern',
        )
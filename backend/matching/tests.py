import io
import json
from dataclasses import replace
from datetime import timedelta
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock, skipUnless
from xml.sax.saxutils import escape
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from resumes import services as resume_services

from . import queue, repository, worker
from .analysis import analyze_comparison, extract_job_qualifications, similarity_score
from .domain import MatchStatus, QualificationPriority
from .models import ComparisonModel

COMPARISONS_URL = '/api/matching/comparisons/'
POSTING = 'Required qualifications:\n- Python and SQL\nPreferred: Docker.'
RESUME = 'Built data reports with Python. Tested pipelines with SQL.'
CONFIRMED_SERVICE = 'resumes.services.get_resume_for_matching'
HAS_RESUME_PARSING = hasattr(resume_services, 'get_resume_for_matching')
DOCX_TYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def synthetic_docx():
    """A real DOCX package containing only text authored for the integration tests."""
    word_namespace = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    paragraphs = ''.join(
        f'<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>'
        for line in ('Experience', RESUME, 'Skills', 'Python, SQL')
    )
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as package:
        package.writestr(
            '[Content_Types].xml',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/word/document.xml" ContentType="{DOCX_TYPE.removesuffix(".document")}.document.main+xml"/>'
            '</Types>',
        )
        package.writestr(
            '_rels/.rels',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="word/document.xml" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
            '</Relationships>',
        )
        package.writestr(
            'word/document.xml',
            f'<w:document xmlns:w="{word_namespace}"><w:body>{paragraphs}</w:body></w:document>',
        )
    return buffer.getvalue()


class MissingResumeFixture(Exception):
    pass


class UnconfirmedResumeFixture(Exception):
    pass


class AnalysisTests(SimpleTestCase):
    def test_extracts_priorities_aliases_and_original_evidence(self):
        posting = 'Required skills:\n• C＋＋ and .NET\nPreferred: Kubernetes; SQL is required.\nSkills:\nGit.'
        analysis = analyze_comparison('Coursework: C plus plus, ASP.NET and K8s.', posting)
        matches = {match.qualification.id: match for match in analysis.matched_qualifications}
        gaps = {gap.qualification.id: gap for gap in analysis.qualification_gaps}
        self.assertEqual(set(matches), {'cpp', 'dotnet', 'kubernetes'})
        self.assertEqual(set(gaps), {'sql', 'git'})
        self.assertEqual(matches['dotnet'].qualification.priority, QualificationPriority.REQUIRED)
        self.assertEqual(matches['cpp'].qualification.job_evidence, '• C＋＋ and .NET')
        self.assertEqual(matches['kubernetes'].qualification.priority, QualificationPriority.PREFERRED)
        self.assertEqual(matches['kubernetes'].resume_evidence, 'Coursework: C plus plus, ASP.NET and K8s.')
        self.assertEqual(gaps['sql'].qualification.priority, QualificationPriority.REQUIRED)
        self.assertEqual(gaps['git'].qualification.priority, QualificationPriority.UNSPECIFIED)

    def test_technical_names_and_word_boundaries(self):
        posting = (
            'React to alerts and go on calls. Excel under pressure and deliver a swift response. '
            'Use JavaScript, PostgreSQL, C#, Node.js and .NET.'
        )
        actual = {qualification.id for qualification in extract_job_qualifications(posting)}
        self.assertEqual(actual, {'javascript', 'postgresql', 'csharp', 'nodejs', 'dotnet'})
        analysis = analyze_comparison('Played C#; no experience with Kubernetes.', 'C++ and K8s.')
        self.assertEqual(analysis.matched_qualifications, [])
        self.assertEqual({gap.qualification.id for gap in analysis.qualification_gaps}, {'cpp', 'kubernetes'})

    def test_stronger_duplicate_priority_retains_the_relevant_excerpt(self):
        result = extract_job_qualifications('Python is a plus.\nMust have Python.')
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].priority, QualificationPriority.REQUIRED)
        self.assertEqual(result[0].job_evidence, 'Must have Python.')

    def test_fit_scores_on_known_examples(self):
        self.assertEqual(similarity_score('Python C++ C# .NET', 'python c++ c# .net'), 100.0)
        self.assertEqual(similarity_score('Python SQL', 'Python Docker'), 33.6)
        self.assertEqual(similarity_score('Python SQL', 'Orchard bicycle'), 0.0)
        self.assertEqual(similarity_score('C++', 'C#'), 0.0)
        self.assertEqual(similarity_score('SQL PYTHON', 'Python Docker'), 33.6)
        self.assertEqual(analyze_comparison(RESUME, POSTING), analyze_comparison(RESUME, POSTING))

    def test_invalid_documents(self):
        for invalid in (None, b'Python', '', ' \n\t ', '• ---'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                analyze_comparison(invalid, POSTING)
            with self.subTest(posting=invalid), self.assertRaises(ValueError):
                analyze_comparison(RESUME, invalid)


class ComparisonFixtures:
    def setUp(self):
        super().setUp()
        storage = TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        self.enterContext(override_settings(RESUME_STORAGE='local', RESUME_FILES_DIR=storage.name))
        self.student = get_user_model().objects.create_user('maya')
        self.other_student = get_user_model().objects.create_user('daniel')
        self.client.force_login(self.student)
        self.resume_id = self.upload_resume()
        self.posting_id = self.save_posting()

    def upload_resume(self):
        upload = SimpleUploadedFile('fixture.docx', synthetic_docx(), content_type=DOCX_TYPE)
        response = self.client.post('/api/resumes/', {'file': upload, 'versionName': 'Cloud resume'})
        self.assertEqual(response.status_code, 201, response.content)
        return str(response.json()['id'])

    def save_posting(self, text=POSTING):
        response = self.client.post('/api/applications/', {
            'jobTitle': 'Cloud support',
            'employer': 'Example Employer',
            'status': 'Saved',
            'postingText': text,
            'skills': ['Terraform'],
        }, content_type='application/json')
        self.assertEqual(response.status_code, 201, response.content)
        return str(response.json()['id'])

    def create_comparison(self, **selections):
        return self.client.post(COMPARISONS_URL, {
            'resumeId': self.resume_id, 'jobPostingId': self.posting_id, **selections,
        }, content_type='application/json')

    def result(self, identifier):
        return self.client.get(f'{COMPARISONS_URL}{identifier}/')

    def retry(self, identifier):
        return self.client.post(f'{COMPARISONS_URL}{identifier}/retry/')


class ComparisonApiTests(ComparisonFixtures, TestCase):
    def setUp(self):
        super().setUp()
        for name, fallback in (
            ('ResumeNotFoundError', MissingResumeFixture),
            ('ResumeNotConfirmedError', UnconfirmedResumeFixture),
        ):
            self.enterContext(mock.patch.object(
                resume_services, name, getattr(resume_services, name, fallback), create=True,
            ))
        self.get_confirmed_resume = self.enterContext(mock.patch(
            CONFIRMED_SERVICE, side_effect=self.confirmed_resume_fixture, create=True,
        ))

    def confirmed_resume_fixture(self, student, resume_id):
        if (student.id, resume_id) != (self.student.id, int(self.resume_id)):
            raise resume_services.ResumeNotFoundError()
        return SimpleNamespace(text=RESUME, skills=('Python', 'SQL'))

    def queue_job(self):
        with mock.patch('matching.queue.enqueue_comparison') as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.create_comparison()
            self.assertEqual(response.status_code, 202, response.content)
            queued = response.json()
            self.assertEqual(queued['status'], 'Queued')
            self.assertIsNone(queued['fitScore'])
            self.assertEqual(queued['matchedQualifications'], [])
            self.assertEqual(queued['qualificationGaps'], [])
            enqueue.assert_called_once_with(queued['id'])
        return queued['id']

    def test_queue_process_review_and_persist_real_result(self):
        identifier = self.queue_job()

        def parsed_text(student, resume_id):
            self.assertEqual(student.id, self.student.id)
            self.assertEqual(resume_id, int(self.resume_id))
            self.assertEqual(self.result(identifier).json()['status'], 'Processing')
            return self.confirmed_resume_fixture(student, resume_id)

        with mock.patch(CONFIRMED_SERVICE, side_effect=parsed_text) as lookup:
            self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
            self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
            lookup.assert_called_once()

        response = self.result(identifier)
        result = response.json()
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertEqual(result['status'], 'Completed')
        self.assertEqual(result['resumeId'], self.resume_id)
        self.assertEqual(result['jobPostingId'], self.posting_id)
        self.assertEqual(result['fitScore'], similarity_score(RESUME, POSTING))
        self.assertEqual(ComparisonModel.objects.get(pk=identifier).result_data['fitScore'], result['fitScore'])
        self.assertEqual(
            {item['qualification']['title'] for item in result['matchedQualifications']}, {'Python', 'SQL'},
        )
        python = next(item for item in result['matchedQualifications'] if item['qualification']['id'] == 'python')
        self.assertEqual(python['qualification']['priority'], 'Required')
        self.assertEqual(python['qualification']['jobEvidence'], '- Python and SQL')
        self.assertEqual(python['resumeEvidence'], 'Built data reports with Python.')
        self.assertEqual([item['qualification']['id'] for item in result['qualificationGaps']], ['docker'])
        self.assertEqual(result['qualificationGaps'][0]['qualification']['priority'], 'Preferred')

    def test_missing_selections(self):
        response = self.create_comparison(resumeId='', jobPostingId=' ')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {
            'resumeId': 'Choose a resume to compare.',
            'jobPostingId': 'Choose a job posting to compare.',
        })
        self.assertEqual(self.client.post(COMPARISONS_URL, {}, content_type='application/json').status_code, 400)
        self.assertFalse(ComparisonModel.objects.exists())

    def test_unavailable_or_foreign_inputs(self):
        self.client.force_login(self.other_student)
        other_resume = self.upload_resume()
        other_posting = self.save_posting()
        self.client.force_login(self.student)
        for resume, posting in [(other_resume, other_posting), ('99999', 'old-sample'), ('99999', '²')]:
            with self.subTest(resume=resume, posting=posting):
                response = self.create_comparison(resumeId=resume, jobPostingId=posting)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(set(response.json()), {'resumeId', 'jobPostingId'})
        self.assertFalse(ComparisonModel.objects.exists())

    def test_own_posting_requires_text(self):
        response = self.create_comparison(jobPostingId=self.save_posting('...'))
        self.assertEqual(response.status_code, 400)
        self.assertIn('includes the posting text', response.json()['jobPostingId'])

    def test_missing_resume_integration_and_unparsed_resume(self):
        identifier = self.queue_job()
        with mock.patch(CONFIRMED_SERVICE, new=None):
            response = self.create_comparison()
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json(), {'resumeId': 'Resume matching is temporarily unavailable.'})
            self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        self.assertEqual(self.result(identifier).json()['failureReason'], 'Resume matching is temporarily unavailable.')

        identifier = self.queue_job()
        with mock.patch(CONFIRMED_SERVICE, return_value=SimpleNamespace(text=' ')):
            self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        result = self.result(identifier).json()
        self.assertEqual(result['status'], 'Failed')
        self.assertIn('no readable text', result['failureReason'])
        self.assertIsNone(result['fitScore'])

    def test_worker_revalidates_confirmation_and_ownership(self):
        for failure, message in (
            (resume_services.ResumeNotConfirmedError, 'Review and confirm the selected resume before comparing.'),
            (resume_services.ResumeNotFoundError, 'Choose one of your resumes to compare.'),
        ):
            with self.subTest(failure=failure):
                identifier = self.queue_job()
                with mock.patch(CONFIRMED_SERVICE, side_effect=failure):
                    self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
                result = self.result(identifier).json()
                self.assertEqual(result['status'], 'Failed')
                self.assertEqual(result['failureReason'], message)

    def test_posting_unavailable_when_the_worker_runs(self):
        identifier = self.queue_job()
        with mock.patch('applications.services.get_posting_details', return_value=None):
            self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        self.assertIn('posting text is unavailable', self.result(identifier).json()['failureReason'])

    def test_processing_failure_and_retry_then_success(self):
        identifier = self.queue_job()
        with self.assertLogs('matching.worker', level='ERROR') as logs:
            with mock.patch('matching.worker.analyze_comparison', side_effect=RuntimeError('private text')):
                self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        failed = self.result(identifier).json()
        self.assertNotIn('private text', str(logs.output))
        self.assertEqual(failed['failureReason'], 'Comparison could not be completed.')
        self.assertEqual(failed['status'], 'Failed')

        with mock.patch('matching.queue.enqueue_comparison') as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.retry(identifier)
        self.assertEqual(response.status_code, 202)
        retried = response.json()
        self.assertNotEqual(retried['id'], identifier)
        self.assertEqual(retried['resumeId'], self.resume_id)
        self.assertEqual(retried['jobPostingId'], self.posting_id)
        enqueue.assert_called_once_with(retried['id'])
        self.assertEqual(self.retry(retried['id']).json()['id'], retried['id'])
        self.assertTrue(worker.process_comparison(retried['id'], queue.VISIBILITY_TIMEOUT))
        self.assertEqual(self.result(retried['id']).json()['status'], 'Completed')
        self.assertEqual(self.result(identifier).json()['status'], 'Failed')

    def test_queue_submission_failure_is_visible_and_retry_revalidates_inputs(self):
        with mock.patch('matching.queue.enqueue_comparison', side_effect=RuntimeError):
            with self.assertLogs('matching.services', level='ERROR'):
                with self.captureOnCommitCallbacks(execute=True):
                    created = self.create_comparison()
        identifier = created.json()['id']
        failed = self.result(identifier).json()
        self.assertEqual(failed['status'], 'Failed')
        self.assertIn('could not be queued', failed['failureReason'])
        with mock.patch('applications.services.get_posting_details', return_value=None):
            response = self.retry(identifier)
        self.assertEqual(response.status_code, 400)
        self.assertIn('jobPostingId', response.json())
        self.assertEqual(ComparisonModel.objects.count(), 1)

    def test_comparison_privacy_and_unavailable_result(self):
        identifier = self.queue_job()
        self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        self.client.force_login(self.other_student)
        for response in (self.result(identifier), self.retry(identifier), self.result(999999)):
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json(), {'detail': 'Comparison not found.'})
        self.client.logout()
        for response in (self.create_comparison(), self.result(identifier), self.retry(identifier)):
            self.assertEqual(response.status_code, 403)

    def test_legacy_results_without_score_are_safe(self):
        identifier = self.queue_job()
        ComparisonModel.objects.filter(pk=identifier).update(status='Completed', result_data={
            'matchedQualifications': [{
                'qualification': {'id': 'old', 'title': 'AWS', 'priority': 'Required', 'jobEvidence': 'Example'},
                'resumeEvidence': 'Example',
            }],
        })
        result = self.result(identifier).json()
        self.assertEqual(result['status'], 'Completed')
        self.assertIsNone(result['fitScore'])
        self.assertEqual(result['matchedQualifications'], [])

    def test_duplicate_delivery_waits_and_expired_claim_can_be_reclaimed(self):
        identifier = self.queue_job()
        result, abandoned_claim = repository.claim_comparison(identifier, queue.VISIBILITY_TIMEOUT)
        self.get_confirmed_resume.reset_mock()
        self.assertFalse(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        self.get_confirmed_resume.assert_not_called()
        ComparisonModel.objects.filter(pk=identifier).update(updated_at=timezone.now() - timedelta(minutes=5))
        self.assertTrue(worker.process_comparison(identifier, queue.VISIBILITY_TIMEOUT))
        stale = replace(result, status=MatchStatus.FAILED, failure_reason='Late failure')
        self.assertFalse(repository.finish_comparison(stale, abandoned_claim))
        self.assertEqual(self.result(identifier).json()['status'], 'Completed')
        self.assertTrue(worker.process_comparison(999999, queue.VISIBILITY_TIMEOUT))


@skipUnless(HAS_RESUME_PARSING, 'Requires the SCRUM-415 resume parsing service')
@override_settings(MATCHING_QUEUE_BACKEND='local')
class ParsedResumeIntegrationTests(ComparisonFixtures, TransactionTestCase):
    def wait_for_comparison(self, response):
        self.assertEqual(response.status_code, 202, response.content)
        # A barrier on the single worker lets the actual background job finish.
        queue._executor.submit(lambda: None).result(timeout=15)
        return self.result(response.json()['id']).json()

    def confirm_resume(self, identifier):
        response = self.client.post(f'/api/resumes/{identifier}/confirm/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['parseStatus'], 'Confirmed')

    def test_upload_review_confirm_and_compare_real_docx(self):
        review = self.client.get(f'/api/resumes/{self.resume_id}/')
        self.assertEqual(review.status_code, 200)
        self.assertEqual(review.json()['parseStatus'], 'Needs review')
        self.assertIn(RESUME, review.json()['sections']['Experience'])
        self.assertEqual(review.json()['skills'], ['Python', 'SQL'])
        unconfirmed = self.create_comparison()
        self.assertEqual(unconfirmed.status_code, 400)
        self.assertIn('confirm', unconfirmed.json()['resumeId'])
        self.assertFalse(ComparisonModel.objects.exists())

        self.confirm_resume(self.resume_id)
        result = self.wait_for_comparison(self.create_comparison())
        self.assertEqual(result['status'], 'Completed')
        self.assertEqual(result['fitScore'], similarity_score(f'Experience\n{RESUME}\nSkills\nPython, SQL', POSTING))
        self.assertGreater(result['fitScore'], 0)
        matches = {item['qualification']['title']: item for item in result['matchedQualifications']}
        self.assertEqual(set(matches), {'Python', 'SQL'})
        self.assertEqual(matches['Python']['qualification']['priority'], 'Required')
        self.assertEqual(matches['Python']['qualification']['jobEvidence'], '- Python and SQL')
        self.assertEqual(matches['Python']['resumeEvidence'], 'Built data reports with Python.')
        self.assertEqual(matches['SQL']['resumeEvidence'], 'Tested pipelines with SQL.')
        self.assertEqual(result['qualificationGaps'][0]['qualification']['title'], 'Docker')
        self.assertEqual(result['qualificationGaps'][0]['qualification']['priority'], 'Preferred')
        self.assertEqual(result['qualificationGaps'][0]['qualification']['jobEvidence'], 'Preferred: Docker.')
        self.assertEqual(len(result['qualificationGaps']), 1)

    def test_processing_failure_then_retry_with_real_resume(self):
        self.confirm_resume(self.resume_id)
        with self.assertLogs('matching.worker', level='ERROR'):
            with mock.patch('matching.worker.analyze_comparison', side_effect=RuntimeError):
                failed = self.wait_for_comparison(self.create_comparison())
        self.assertEqual(failed['status'], 'Failed')
        self.assertEqual(failed['failureReason'], 'Comparison could not be completed.')
        retried = self.wait_for_comparison(self.retry(failed['id']))
        self.assertNotEqual(failed['id'], retried['id'])
        self.assertEqual(retried['status'], 'Completed')

    def test_real_resume_posting_and_comparison_stay_private(self):
        self.confirm_resume(self.resume_id)
        result = self.wait_for_comparison(self.create_comparison())
        self.assertEqual(result['status'], 'Completed')
        self.client.force_login(self.other_student)
        other_resume_id = self.upload_resume()
        self.confirm_resume(other_resume_id)
        other_posting_id = self.save_posting()
        self.assertEqual(self.client.get(f'/api/resumes/{self.resume_id}/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/resumes/{self.resume_id}/file/').status_code, 404)
        self.assertEqual(self.client.post(f'/api/resumes/{self.resume_id}/confirm/').status_code, 404)
        postings = self.client.get('/api/applications/')
        self.assertEqual(postings.status_code, 200)
        self.assertEqual([str(posting['id']) for posting in postings.json()], [other_posting_id])
        foreign_resume = self.create_comparison(jobPostingId=other_posting_id)
        self.assertEqual(foreign_resume.status_code, 400)
        self.assertEqual(foreign_resume.json(), {'resumeId': 'Choose one of your resumes to compare.'})
        foreign_posting = self.create_comparison(resumeId=other_resume_id)
        self.assertEqual(foreign_posting.status_code, 400)
        self.assertEqual(foreign_posting.json(), {
            'jobPostingId': 'Choose one of your saved job postings to compare.',
        })
        self.assertEqual(self.result(result['id']).status_code, 404)
        self.assertEqual(self.retry(result['id']).status_code, 404)
        self.assertEqual(ComparisonModel.objects.count(), 1)


class SqsQueueTests(SimpleTestCase):
    url = 'https://sqs.ca-central-1.amazonaws.com/123456789012/matching-test'

    def setUp(self):
        self.client = mock.Mock()
        self.queue = queue.SqsQueue(self.client, self.url)

    @override_settings(MATCHING_QUEUE_BACKEND='sqs', MATCHING_SQS_QUEUE_URL=url, MATCHING_AWS_REGION='ca-central-1')
    def test_producer_uses_sqs_and_sends_only_the_identifier(self):
        with mock.patch('matching.queue.boto3.client', return_value=self.client) as client:
            queue.enqueue_comparison(42)
        self.assertEqual(client.call_args.args, ('sqs',))
        self.assertEqual(client.call_args.kwargs['region_name'], 'ca-central-1')
        self.assertEqual(self.client.send_message.call_args.kwargs['QueueUrl'], self.url)
        self.assertEqual(json.loads(self.client.send_message.call_args.kwargs['MessageBody']), {'comparisonId': 42})

    def poll(self, body, handle='receipt'):
        self.client.receive_message.return_value = {'Messages': [{'Body': body, 'ReceiptHandle': handle}]}
        self.queue.poll_once()

    def test_consumer_acknowledges_after_processing(self):
        def process(identifier, lease):
            self.client.delete_message.assert_not_called()
            self.assertEqual((identifier, lease), (42, queue.VISIBILITY_TIMEOUT))
            return True

        with mock.patch('matching.queue.process_comparison', side_effect=process) as worker_call:
            self.poll('{"comparisonId":42}')
        worker_call.assert_called_once()
        self.client.receive_message.assert_called_once_with(
            QueueUrl=self.url, WaitTimeSeconds=20, MaxNumberOfMessages=1, VisibilityTimeout=queue.VISIBILITY_TIMEOUT,
        )
        self.client.delete_message.assert_called_once_with(QueueUrl=self.url, ReceiptHandle='receipt')

    def test_consumer_discards_invalid_messages(self):
        with mock.patch('matching.queue.process_comparison') as worker_call:
            for body in ('broken json', '{"comparisonId":true}', '{"comparisonId":0}', '[]', '{"comparisonId":9223372036854775808}'):
                with self.subTest(body=body), self.assertLogs('matching.queue', level='WARNING'):
                    self.poll(body, handle=body)
                    self.client.delete_message.assert_called_with(QueueUrl=self.url, ReceiptHandle=body)
            worker_call.assert_not_called()

    def test_consumer_keeps_unfinished_jobs_available_for_redelivery(self):
        with mock.patch('matching.queue.process_comparison', return_value=False):
            self.poll('{"comparisonId":42}')
        with mock.patch('matching.queue.process_comparison', side_effect=DatabaseError):
            with self.assertRaises(DatabaseError):
                self.poll('{"comparisonId":42}')
        self.client.delete_message.assert_not_called()

    @override_settings(MATCHING_QUEUE_BACKEND='sqs')
    def test_worker_command_uses_sqs_and_recovers_from_database_errors(self):
        consumer = mock.Mock()
        consumer.poll_once.side_effect = [DatabaseError(), KeyboardInterrupt()]
        module = 'matching.management.commands.run_matching_worker'
        with mock.patch(f'{module}.SqsQueue.from_settings', return_value=consumer):
            with mock.patch(f'{module}.sleep') as wait:
                call_command('run_matching_worker', stdout=io.StringIO(), stderr=io.StringIO())
        self.assertEqual(consumer.poll_once.call_count, 2)
        wait.assert_called_once_with(5)

    @override_settings(MATCHING_QUEUE_BACKEND='sqs', MATCHING_SQS_QUEUE_URL='')
    def test_worker_command_requires_queue_url(self):
        with self.assertRaisesMessage(CommandError, 'MATCHING_SQS_QUEUE_URL'):
            call_command('run_matching_worker')

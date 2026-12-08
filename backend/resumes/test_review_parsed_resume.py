"""Review Parsed Resume (SCRUM-194, SCRUM-196): parsing after upload, the review data and Confirm.

The scenario tests follow the Review Parsed Resume test plan in the Requirements Model: review a
parsed resume, resume still processing, another student's resume or expired session, unreadable
file.
"""

import shutil
import tempfile
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from accounts.repository import student_for

from . import repository, services
from .accuracy import measure, score_sample
from .domain import (
    NO_TEXT_FOUND,
    NOT_REVIEWABLE,
    PARSING_FAILED,
    ParsedSection,
    ParseStatus,
    ResumeFile,
    ResumeNotConfirmedError,
    ResumeNotFoundError,
    ResumeNotReviewableError,
    ResumeUpload,
    ResumeVersion,
    SectionType,
    has_readable_text,
)
from .parsing import ResumeTextExtractor, SectionSplitter
from .sample_files import DAMAGED_PDF, make_docx, make_pdf, sample_pdf
from .storage import S3FileStorage, default_storage

EMPTY_SECTIONS = {section.value: '' for section in SectionType}


class ResumesApiTestCase(TestCase):
    """Two signed-up students, and an empty resume folder for each test."""

    def setUp(self):
        self.files_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.files_dir, ignore_errors=True)
        settings_override = override_settings(RESUME_FILES_DIR=str(self.files_dir))
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        self.maya = User.objects.create_user('maya.okafor', password='demo-pass')
        self.daniel = User.objects.create_user('daniel.reyes', password='demo-pass')
        self.client.force_login(self.maya)

    def upload(self, content, file_name='Resume.pdf', version_name='Cloud Co-op'):
        response = self.client.post(
            '/api/resumes/',
            {'file': SimpleUploadedFile(file_name, content), 'versionName': version_name},
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()


class MainSuccessScenarioTests(ResumesApiTestCase):
    def test_uploaded_resume_is_parsed_into_sections_and_skills_for_review(self):
        version = self.upload(sample_pdf('r01-amara-singh'))

        self.assertEqual(version['parseStatus'], 'Needs review')
        self.assertEqual(version['failureReason'], '')
        sections = version['sections']
        self.assertEqual(list(sections), [s.value for s in SectionType])
        self.assertIn('amara.singh@example.com', sections['Contact'])
        self.assertIn('Sheridan College', sections['Education'])
        self.assertIn('Co-op Software Developer', sections['Experience'])
        self.assertIn('Campus Parking Finder', sections['Projects'])
        self.assertEqual(sections['Summary'], '')
        self.assertNotIn('Northwind', sections['Education'])
        self.assertEqual(
            version['skills'],
            ['Python', 'JavaScript', 'TypeScript', 'SQL',
             'React', 'Django', 'AWS', 'Docker', 'Git'],
        )
        # The review screen loads the list, so the parsed version must come back the same way.
        self.assertEqual(self.client.get('/api/resumes/').json(), [version])

    def test_one_version_returns_its_parsed_sections_and_skills(self):
        version = self.upload(sample_pdf('r01-amara-singh'))

        response = self.client.get(f'/api/resumes/{version["id"]}/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), version)

    def test_confirming_marks_the_version_confirmed_and_keeps_its_sections(self):
        version = self.upload(make_pdf())

        response = self.client.post(f'/api/resumes/{version["id"]}/confirm/')

        self.assertEqual(response.status_code, 200)
        confirmed = response.json()
        self.assertEqual(confirmed['parseStatus'], 'Confirmed')
        self.assertEqual(confirmed['sections'], version['sections'])
        self.assertEqual(self.client.get('/api/resumes/').json(), [confirmed])

    def test_review_screen_can_show_the_original_file(self):
        content = make_pdf()
        version = self.upload(content, file_name='Jordan resume.pdf')

        response = self.client.get(f'/api/resumes/{version["id"]}/file/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, content)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertEqual(response['Content-Disposition'], 'inline; filename="Jordan resume.pdf"')
        self.assertEqual(response['Cache-Control'], 'private, no-store')

    def test_a_docx_file_is_offered_as_a_download_rather_than_shown(self):
        version = self.upload(make_docx(['Jordan Lee', 'Skills', 'Python, SQL and more']),
                              file_name='Resume.docx')

        response = self.client.get(f'/api/resumes/{version["id"]}/file/')

        self.assertTrue(response['Content-Disposition'].startswith('attachment;'))
        self.assertEqual(version['skills'], ['Python', 'SQL and more'])


class ResumeStillProcessingTests(ResumesApiTestCase):
    def test_a_version_still_processing_cannot_be_confirmed(self):
        version = repository.save(processing_version(self.maya.id))

        response = self.client.post(f'/api/resumes/{version.id}/confirm/')

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {'detail': NOT_REVIEWABLE})

    def test_a_version_can_be_confirmed_only_once(self):
        version = self.upload(make_pdf())
        self.client.post(f'/api/resumes/{version["id"]}/confirm/')

        response = self.client.post(f'/api/resumes/{version["id"]}/confirm/')

        self.assertEqual(response.status_code, 409)


class AnotherStudentOrExpiredSessionTests(ResumesApiTestCase):
    def test_another_students_resume_is_not_found(self):
        version = self.upload(make_pdf())
        self.client.force_login(self.daniel)

        response = self.client.get(f'/api/resumes/{version["id"]}/')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {'detail': 'Resume not found.'})
        self.assertEqual(self.client.get(f'/api/resumes/{version["id"]}/file/').status_code, 404)
        self.assertEqual(
            self.client.post(f'/api/resumes/{version["id"]}/confirm/').status_code, 404
        )
        self.client.force_login(self.maya)
        self.assertEqual(self.client.get('/api/resumes/').json()[0]['parseStatus'], 'Needs review')

    def test_a_version_that_does_not_exist_is_not_found(self):
        self.assertEqual(self.client.get('/api/resumes/999/').status_code, 404)
        self.assertEqual(self.client.get('/api/resumes/999/file/').status_code, 404)
        self.assertEqual(self.client.post('/api/resumes/999/confirm/').status_code, 404)

    def test_an_expired_session_is_refused(self):
        version = self.upload(make_pdf())
        self.client.logout()

        self.assertEqual(self.client.get(f'/api/resumes/{version["id"]}/').status_code, 403)
        self.assertEqual(self.client.get(f'/api/resumes/{version["id"]}/file/').status_code, 403)
        self.assertEqual(
            self.client.post(f'/api/resumes/{version["id"]}/confirm/').status_code, 403
        )


class UnreadableFileTests(ResumesApiTestCase):
    def test_a_pdf_with_no_text_layer_fails_with_the_scanned_image_message(self):
        version = self.upload(make_pdf(lines=[]))

        self.assertEqual(version['parseStatus'], 'Failed')
        self.assertEqual(version['failureReason'], NO_TEXT_FOUND)
        self.assertEqual(version['sections'], EMPTY_SECTIONS)
        self.assertEqual(version['skills'], [])
        # The file is kept so the student can see it while resolving the failure.
        self.assertEqual(len(list(self.files_dir.iterdir())), 1)

    def test_a_pdf_that_cannot_be_opened_fails_with_the_parsing_message(self):
        with self.assertLogs('resumes.services', 'WARNING'):
            version = self.upload(DAMAGED_PDF)

        self.assertEqual(version['parseStatus'], 'Failed')
        self.assertEqual(version['failureReason'], PARSING_FAILED)

    def test_a_failed_version_cannot_be_confirmed(self):
        version = self.upload(make_pdf(lines=[]))

        response = self.client.post(f'/api/resumes/{version["id"]}/confirm/')

        self.assertEqual(response.status_code, 409)


class ParseServiceTests(ResumesApiTestCase):
    def upload_with(self, extractor):
        sent = ResumeUpload('Resume.pdf', 'application/pdf', len(make_pdf()), make_pdf(), 'Cloud')
        return services.upload_resume(student_for(self.maya), sent, extractor=extractor)

    def test_any_error_while_reading_the_file_fails_the_version(self):
        extractor = mock.Mock(**{'extract.side_effect': KeyError('/Root')})

        with self.assertLogs('resumes.services', 'WARNING'):
            version = self.upload_with(extractor)

        self.assertEqual(version.parse_status, ParseStatus.FAILED)
        self.assertEqual(version.failure_reason, PARSING_FAILED)

    def test_text_is_extracted_from_the_stored_file_type(self):
        extractor = mock.Mock(**{'extract.return_value': 'Jordan Lee\nSkills\nPython and Django'})

        version = self.upload_with(extractor)

        extractor.extract.assert_called_once_with(make_pdf(), 'pdf')
        self.assertEqual(version.text, 'Jordan Lee\nSkills\nPython and Django')
        self.assertEqual(version.skills, ['Python and Django'])


class ResumesForMatchingTests(ResumesApiTestCase):
    """The contract the Matching subsystem relies on (resumes.services.get_resume_for_matching)."""

    def test_matching_gets_the_text_and_skills_of_a_confirmed_resume(self):
        version = self.upload(sample_pdf('r02-daniel-osei'))
        self.client.post(f'/api/resumes/{version["id"]}/confirm/')

        resume = services.get_resume_for_matching(student_for(self.maya), version['id'])

        self.assertEqual(resume.id, version['id'])
        self.assertEqual(resume.version_name, 'Cloud Co-op')
        self.assertIn('Wrote 250 Playwright tests', resume.text)
        self.assertIn('ISTQB', resume.text)  # text parsing did not sort into a section is kept
        self.assertEqual(resume.skills[:3], ('Java', 'C#', 'Python'))

    def test_matching_cannot_use_a_resume_the_student_has_not_confirmed(self):
        version = self.upload(make_pdf())

        with self.assertRaises(ResumeNotConfirmedError):
            services.get_resume_for_matching(student_for(self.maya), version['id'])

    def test_matching_cannot_use_another_students_resume(self):
        version = self.upload(make_pdf())
        self.client.post(f'/api/resumes/{version["id"]}/confirm/')

        with self.assertRaises(ResumeNotFoundError):
            services.get_resume_for_matching(student_for(self.daniel), version['id'])


def processing_version(owner_id, **changes):
    version = ResumeVersion(
        id=None,
        owner_id=owner_id,
        version_name='Cloud Co-op',
        parse_status=ParseStatus.PROCESSING,
        is_primary=False,
        uploaded_at=datetime(2026, 12, 1, tzinfo=UTC),
        file=ResumeFile('Resume.pdf', 'pdf', 100, f'{owner_id}-{changes.pop("key", "a")}.pdf'),
    )
    return ResumeVersion(**{**version.__dict__, **changes})


class ParseStatusTests(SimpleTestCase):
    def test_parsing_moves_a_version_from_processing_to_needs_review(self):
        sections = [ParsedSection(SectionType.SKILLS, 'Python')]

        parsed = processing_version(1).mark_parsed('Skills\nPython', sections)

        self.assertEqual(parsed.parse_status, ParseStatus.NEEDS_REVIEW)
        self.assertEqual(parsed.sections, tuple(sections))
        self.assertEqual(parsed.text, 'Skills\nPython')

    def test_parsing_moves_a_version_from_processing_to_failed(self):
        failed = processing_version(1).mark_failed(NO_TEXT_FOUND)

        self.assertEqual(failed.parse_status, ParseStatus.FAILED)
        self.assertEqual(failed.failure_reason, NO_TEXT_FOUND)

    def test_only_a_processing_version_can_finish_parsing(self):
        parsed = processing_version(1).mark_parsed('text', [])

        with self.assertRaises(ValueError):
            parsed.mark_failed(PARSING_FAILED)
        with self.assertRaises(ValueError):
            parsed.mark_parsed('text', [])

    def test_only_a_version_that_needs_review_can_be_confirmed(self):
        self.assertEqual(
            processing_version(1).mark_parsed('t', []).confirm().parse_status,
            ParseStatus.CONFIRMED,
        )
        for version in [processing_version(1), processing_version(1).mark_failed('x')]:
            with self.subTest(status=version.parse_status), self.assertRaises(
                ResumeNotReviewableError
            ):
                version.confirm()

    def test_a_file_needs_a_few_words_to_count_as_readable(self):
        self.assertFalse(has_readable_text(''))
        self.assertFalse(has_readable_text(' \n  . | 1 \n'))
        self.assertTrue(has_readable_text('Jordan Lee, Software Developer'))


class SkillsTests(SimpleTestCase):
    def skills(self, text):
        return ParsedSection(SectionType.SKILLS, text).items()

    def test_skills_are_split_on_commas_bullets_bars_and_lines(self):
        self.assertEqual(
            self.skills('Python, Java; Go\nReact • Django | AWS\n- Docker\n· Git'),
            ['Python', 'Java', 'Go', 'React', 'Django', 'AWS', 'Docker', 'Git'],
        )

    def test_labels_are_dropped_and_each_skill_is_listed_once(self):
        self.assertEqual(
            self.skills('Languages: Python, C++\nFrameworks: .NET, Node.js.\npython'),
            ['Python', 'C++', '.NET', 'Node.js'],
        )

    def test_a_version_without_a_skills_section_has_no_skills(self):
        self.assertEqual(processing_version(1).mark_parsed('t', []).skills, [])


class SectionSplitterTests(SimpleTestCase):
    def split(self, text):
        return {s.section_type.value: s.text for s in SectionSplitter().split(text)}

    def test_lines_before_the_first_heading_are_the_contact_details(self):
        sections = self.split('Jordan Lee\njordan@example.com\nEducation\nSheridan College')

        self.assertEqual(
            sections, {'Contact': 'Jordan Lee\njordan@example.com', 'Education': 'Sheridan College'}
        )

    def test_headings_are_recognized_however_they_are_written(self):
        for heading in ['WORK EXPERIENCE', 'Work Experience:', 'E X P E R I E N C E',
                        '02 — Experience', 'Employment History', '  experience  ']:
            with self.subTest(heading=heading):
                self.assertEqual(self.split(f'{heading}\nCo-op Developer'),
                                 {'Experience': 'Co-op Developer'})

    def test_a_heading_can_share_its_line_with_the_content(self):
        self.assertEqual(
            self.split('Skills: Python, SQL\nObjective - A co-op in data'),
            {'Summary': 'A co-op in data', 'Skills': 'Python, SQL'},
        )

    def test_a_label_inside_a_section_is_not_a_heading(self):
        sections = self.split('Skills\nLanguages: Python, Java\nTechnologies: React')

        self.assertEqual(sections, {'Skills': 'Languages: Python, Java\nTechnologies: React'})

    def test_sections_the_review_does_not_show_keep_their_lines_out_of_others(self):
        sections = self.split('Skills\nPython\nCertifications\nAWS Cloud Practitioner\nAwards')

        self.assertEqual(sections, {'Skills': 'Python'})

    def test_a_repeated_heading_adds_to_the_same_section_and_order_is_fixed(self):
        sections = SectionSplitter().split(
            'Projects\nParking app\nRelevant Experience\nQA co-op\nCo-op Experience\nIT co-op'
        )

        self.assertEqual([s.section_type for s in sections],
                         [SectionType.EXPERIENCE, SectionType.PROJECTS])
        self.assertEqual(sections[0].text, 'QA co-op\nIT co-op')

    def test_text_without_headings_is_all_contact_details(self):
        self.assertEqual(self.split('Just one line of text'), {'Contact': 'Just one line of text'})


class ResumeTextExtractorTests(SimpleTestCase):
    def test_reads_each_line_of_a_pdf(self):
        text = ResumeTextExtractor().extract(make_pdf(['Jordan Lee', 'Skills', 'Python']), 'pdf')

        self.assertEqual(text.splitlines(), ['Jordan Lee', 'Skills', 'Python'])

    def test_a_pdf_with_no_text_layer_reads_as_empty(self):
        self.assertEqual(ResumeTextExtractor().extract(make_pdf(lines=[]), 'pdf').strip(), '')

    def test_a_damaged_pdf_raises(self):
        with self.assertRaises(Exception):
            ResumeTextExtractor().extract(DAMAGED_PDF, 'pdf')

    def test_reads_each_paragraph_of_a_docx(self):
        text = ResumeTextExtractor().extract(make_docx(['Jordan Lee', 'R&D <team>']), 'docx')

        self.assertEqual(text, 'Jordan Lee\nR&D <team>')

    def test_reads_a_resume_printed_from_a_browser(self):
        text = ResumeTextExtractor().extract(sample_pdf('r05-grace-kim'), 'pdf')

        self.assertIn('S U M M A R Y', text)
        self.assertIn('Fixed 60 accessibility issues found in a WCAG 2.2 audit.', text)


class SectionAccuracyTests(SimpleTestCase):
    def test_words_are_compared_section_by_section(self):
        expected = {SectionType.CONTACT: 'Jordan Lee', SectionType.SKILLS: 'Python SQL Go'}
        parsed = {SectionType.CONTACT: 'Jordan Lee Python', SectionType.SKILLS: 'SQL Go'}

        result = score_sample('jordan', expected, parsed)

        self.assertEqual(result.words.correct, 4)
        self.assertEqual(result.words.expected, 5)
        self.assertEqual(result.words.parsed, 5)
        self.assertEqual(result.wrong, [SectionType.CONTACT, SectionType.SKILLS])

    def test_the_sample_resumes_stay_above_90_percent_section_accuracy(self):
        # A regression guard for changes to the heading lists. docs/evaluation has the full table.
        results = measure()

        self.assertEqual(len(results), 10)
        sections = sum(len(result.sections) for result in results)
        correct = sum(len(result.sections) - len(result.wrong) for result in results)
        self.assertGreaterEqual(correct / sections, 0.9)

    def test_the_command_prints_a_table_for_the_report(self):
        out = StringIO()

        call_command('measure_section_accuracy', stdout=out)

        self.assertIn('| r01-amara-singh | 5 of 5 |', out.getvalue())
        self.assertIn('| **All 10** |', out.getvalue())


class S3FileStorageTests(SimpleTestCase):
    def setUp(self):
        self.client = mock.Mock()
        self.storage = S3FileStorage('applysmart-resumes', client=self.client)

    def test_saves_privately_without_overwriting(self):
        self.storage.save('abc.pdf', b'%PDF-')

        self.client.put_object.assert_called_once_with(
            Bucket='applysmart-resumes',
            Key='resumes/abc.pdf',
            Body=b'%PDF-',
            IfNoneMatch='*',
            ServerSideEncryption='AES256',
        )

    def test_opens_and_deletes_by_the_same_key(self):
        self.client.get_object.return_value = {'Body': mock.Mock(read=lambda: b'%PDF-')}

        self.assertEqual(self.storage.open('abc.pdf'), b'%PDF-')
        self.storage.delete('abc.pdf')

        self.client.get_object.assert_called_once_with(
            Bucket='applysmart-resumes', Key='resumes/abc.pdf'
        )
        self.client.delete_object.assert_called_once_with(
            Bucket='applysmart-resumes', Key='resumes/abc.pdf'
        )

    def test_refuses_keys_that_leave_the_prefix(self):
        for key in ['../abc.pdf', 'other/abc.pdf', '..\\abc.pdf']:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.storage.save(key, b'')
        self.client.put_object.assert_not_called()

    @override_settings(RESUME_STORAGE='s3', RESUME_S3_BUCKET='applysmart-resumes')
    def test_settings_choose_s3(self):
        with mock.patch('boto3.client') as client:
            storage = default_storage()

        self.assertIsInstance(storage, S3FileStorage)
        self.assertEqual(storage.bucket, 'applysmart-resumes')
        client.assert_called_once_with('s3')

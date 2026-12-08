from datetime import date
from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from accounts.domain import Student

from . import services
from .posting_rules import PostingRulesClient
from .domain import (
    ApplicationRecord,
    ApplicationValidationError,
    Contact,
    ExtractedPosting,
    PostingExtractionError,
)


def record(**changes):
    fields = {
        'id': None,
        'owner_id': 1,
        'job_title': 'Junior Cloud Developer',
        'employer': 'Northwind Logistics',
        'posting_url': 'https://careers.northwind.example/jobs/42',
        'status': 'Applied',
        'deadline': None,
        'contact': Contact(name='Priya Raman', email='priya.raman@northwind.example'),
        'resume_id': 'res-1',
        'resume_name': 'Software resume, September 2026.pdf',
        'notes': '',
        'location': '',
        'posting_text': '',
        'skills': [],
    }
    return ApplicationRecord(**(fields | changes))


class ApplicationRecordRulesTests(SimpleTestCase):
    def errors(self, **changes):
        try:
            record(**changes).validate()
        except ApplicationValidationError as error:
            return error.field_errors
        return {}

    def test_complete_record_is_valid(self):
        self.assertEqual(self.errors(), {})

    def test_job_title_and_employer_are_required(self):
        self.assertEqual(
            self.errors(job_title='  ', employer=''),
            {'job_title': 'Enter the job title.', 'employer': 'Enter the employer.'},
        )

    def test_posting_url_must_be_a_full_web_address(self):
        message = 'Enter a full web address starting with https://, or leave this blank.'
        for url in ['careers.northwind.example', 'ftp://files.example/job', 'https://']:
            with self.subTest(url=url):
                self.assertEqual(self.errors(posting_url=url), {'posting_url': message})
        self.assertEqual(self.errors(posting_url=''), {})

    def test_contact_email_must_look_like_an_address(self):
        message = 'Enter an email address like name@example.com, or leave this blank.'
        self.assertEqual(
            self.errors(contact=Contact(name='Priya Raman', email='priya at northwind')),
            {'contact_email': message},
        )
        self.assertEqual(self.errors(contact=Contact(name='', email='')), {})

    def test_status_must_be_one_of_the_six(self):
        self.assertEqual(
            self.errors(status='Ghosted'), {'status': 'Choose one of the listed statuses.'}
        )

    def test_deadline_is_optional(self):
        self.assertEqual(self.errors(deadline=date(2026, 11, 30)), {})


NEW_APPLICATION = {
    'jobTitle': 'Junior Cloud Developer',
    'employer': 'Northwind Logistics',
    'postingUrl': 'https://careers.northwind.example/jobs/42',
    'status': 'Applied',
    'deadline': '2026-11-30',
    'resumeId': 'res-1',
    'resumeName': 'Software resume, September 2026.pdf',
    'notes': 'Referred by a classmate.',
    'contactName': 'Priya Raman',
    'contactEmail': 'priya.raman@northwind.example',
    'location': 'Mississauga, Ontario',
    'postingText': 'Junior Cloud Developer\nNorthwind Logistics is hiring in Mississauga.',
    'skills': ['Python', 'AWS'],
}


class ApplicationRecordsApiTests(TestCase):
    def setUp(self):
        self.maya = User.objects.create_user('maya.okafor', password='demo-pass')
        self.daniel = User.objects.create_user('daniel.reyes', password='demo-pass')

    def create(self, data):
        return self.client.post('/api/applications/', data, 'application/json')

    def test_student_saves_a_record_and_finds_it_in_their_list(self):
        self.client.force_login(self.maya)

        created = self.create(NEW_APPLICATION)
        listed = self.client.get('/api/applications/')

        self.assertEqual(created.status_code, 201)
        saved = created.json()
        self.assertEqual(saved | {'id': None}, NEW_APPLICATION | {'id': None})
        self.assertEqual(listed.json(), [saved])

    def test_optional_fields_can_be_left_blank(self):
        self.client.force_login(self.maya)
        optional = ['postingUrl', 'resumeId', 'resumeName', 'notes', 'contactName', 'contactEmail']
        blank = dict.fromkeys(optional, '')

        imported = ['location', 'postingText', 'skills']
        manual = {key: value for key, value in NEW_APPLICATION.items() if key not in imported}

        response = self.create(manual | blank | {'deadline': ''})

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['deadline'], '')
        self.assertEqual(
            {key: response.json()[key] for key in imported},
            {'location': '', 'postingText': '', 'skills': []},
        )

    def test_invalid_fields_get_one_message_each_and_nothing_is_saved(self):
        self.client.force_login(self.maya)

        response = self.create(
            NEW_APPLICATION
            | {'jobTitle': '', 'postingUrl': 'northwind.example', 'status': 'Ghosted'}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {
                'jobTitle': 'Enter the job title.',
                'postingUrl': (
                    'Enter a full web address starting with https://, or leave this blank.'
                ),
                'status': 'Choose one of the listed statuses.',
            },
        )
        self.assertEqual(self.client.get('/api/applications/').json(), [])

    def test_badly_formed_deadline_is_rejected(self):
        self.client.force_login(self.maya)

        response = self.create(NEW_APPLICATION | {'deadline': '30/11/2026'})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {'deadline'})

    def test_nobody_signed_in_is_refused(self):
        self.assertEqual(self.client.get('/api/applications/').status_code, 403)
        self.assertEqual(self.create(NEW_APPLICATION).status_code, 403)

    def test_students_only_see_their_own_records(self):
        self.client.force_login(self.maya)
        self.create(NEW_APPLICATION)

        self.client.force_login(self.daniel)

        self.assertEqual(self.client.get('/api/applications/').json(), [])

    def test_matching_reads_posting_details_of_the_students_own_record(self):
        self.client.force_login(self.maya)
        record_id = str(self.create(NEW_APPLICATION).json()['id'])
        maya = Student(self.maya.id, 'Maya Okafor', '')
        daniel = Student(self.daniel.id, 'Daniel Reyes', '')

        record = services.get_posting_details(maya, record_id)

        self.assertEqual(record.posting_text, NEW_APPLICATION['postingText'])
        self.assertEqual(record.skills, ['Python', 'AWS'])
        self.assertIsNone(services.get_posting_details(daniel, record_id))
        self.assertIsNone(services.get_posting_details(maya, 'posting-42'))


POSTING = """Junior Cloud Developer
Northwind Logistics is hiring in Mississauga, Ontario.
You will build services in Python and Django on AWS, and work with JavaScript and SQL.
Application deadline: January 15, 2027. Start date: May 3, 2027.
"""


def entity(entity_type, text, posting=POSTING):
    return {'Type': entity_type, 'Text': text, 'BeginOffset': posting.index(text)}


POSTING_ENTITIES = [
    entity('ORGANIZATION', 'Northwind Logistics'),
    entity('LOCATION', 'Mississauga, Ontario'),
    entity('ORGANIZATION', 'AWS'),
    entity('DATE', 'January 15, 2027'),
    entity('DATE', 'May 3, 2027'),
]


class PostingExtractionRulesTests(SimpleTestCase):
    def test_all_fields_are_found_in_a_full_posting(self):
        self.assertEqual(
            ExtractedPosting.from_entities(POSTING, POSTING_ENTITIES),
            ExtractedPosting(
                job_title='Junior Cloud Developer',
                employer='Northwind Logistics',
                location='Mississauga, Ontario',
                deadline=date(2027, 1, 15),
                skills=['Python', 'JavaScript', 'SQL', 'Django', 'AWS'],
            ),
        )

    def test_fields_not_found_are_left_empty(self):
        posting = 'Data Analyst\nJoin Lakeshore Credit Union. Apply by spring.'
        entities = [
            entity('ORGANIZATION', 'Lakeshore Credit Union', posting),
            entity('DATE', 'spring', posting),
        ]

        self.assertEqual(
            ExtractedPosting.from_entities(posting, entities),
            ExtractedPosting('Data Analyst', 'Lakeshore Credit Union', '', None, []),
        )

    def test_a_date_without_a_deadline_word_is_not_the_deadline(self):
        posting = 'Software Tester\nHarbourfront Health. Start date: May 3, 2027.'
        entities = [
            entity('ORGANIZATION', 'Harbourfront Health', posting),
            entity('DATE', 'May 3, 2027', posting),
        ]

        self.assertEqual(ExtractedPosting.from_entities(posting, entities).deadline, None)

    def test_skills_match_whole_names_only(self):
        posting = 'Web Developer\nWe use JavaScript and PostgreSQL, and value excellent C# skills.'

        self.assertEqual(
            ExtractedPosting.from_entities(posting, []).skills,
            ['JavaScript', 'C#', 'PostgreSQL'],
        )

    def test_text_with_no_job_details_has_no_fields(self):
        recipe = 'Banana bread\nMash three ripe bananas and stir in the flour.'

        with self.assertRaises(PostingExtractionError) as raised:
            ExtractedPosting.from_entities(recipe, [])

        self.assertEqual(raised.exception.reason, 'no fields found')


class PostingRulesTests(SimpleTestCase):
    def test_labelled_posting(self):
        posting = (
            'Data Analyst Intern\n'
            'Company: Harbourfront Credit Union\n'
            'Location: Halifax, NS\n'
            'Apply by: March 1, 2027\n'
            'Skills: Excel, SQL and Power BI\n'
        )

        self.assertEqual(
            services.import_job_posting(posting),
            ExtractedPosting(
                job_title='Data Analyst Intern',
                employer='Harbourfront Credit Union',
                location='Halifax, NS',
                deadline=date(2027, 3, 1),
                skills=['SQL', 'Excel', 'Power BI'],
            ),
        )

    def test_posting_written_as_sentences(self):
        posting = (
            'Junior Software Developer (Co-op, Winter 2027)\n'
            'Lakeshore Health Analytics is hiring a co-op student in Toronto, Ontario.\n'
            'You will build internal tools with Python and React.\n'
            'Application deadline: January 15, 2027. The term starts on May 4, 2027.\n'
        )

        extracted = services.import_job_posting(posting)

        self.assertEqual(
            (extracted.employer, extracted.location, extracted.deadline),
            ('Lakeshore Health Analytics', 'Toronto, Ontario', date(2027, 1, 15)),
        )

    def test_remote_posting_that_invites_you_to_join(self):
        posting = (
            'QA Automation Co-op\n'
            'Join Maplestone Robotics and test our warehouse robots. This role is Remote.\n'
            'Closing date: 2027-02-28\n'
        )

        extracted = services.import_job_posting(posting)

        self.assertEqual(
            (extracted.employer, extracted.location, extracted.deadline),
            ('Maplestone Robotics', 'Remote', date(2027, 2, 28)),
        )

    def test_job_bank_layout_puts_values_under_headings(self):
        posting = (
            'Web developer\n'
            'Posted on November 26, 2026 by\n'
            'OneRiver Software\n'
            'Location\n'
            '1255 Bay Street suite 401Toronto, ON\n'
            'M5R 2A9\n'
            'Advertised until\n'
            '2026-12-17\n'
        )

        extracted = services.import_job_posting(posting)

        self.assertEqual(
            (extracted.employer, extracted.location, extracted.deadline),
            ('OneRiver Software', 'Toronto, ON', date(2026, 12, 17)),
        )

    def test_location_in_a_territory(self):
        posting = (
            'IT support technician\n'
            'Posted on December 03, 2026 by a licensed third-party for\n'
            'Triniti Technology\n'
            'Location\n'
            'Whitehorse, YT\n'
        )

        self.assertEqual(services.import_job_posting(posting).location, 'Whitehorse, YT')

    def test_city_glued_to_the_street_address(self):
        posting = 'Web developer\nLocation\nHomer & Davie Street, YaletownVancouver, BC\n'

        self.assertEqual(services.import_job_posting(posting).location, 'Vancouver, BC')

    def test_recipe_has_no_job_details(self):
        recipe = 'Banana bread\nMash three ripe bananas, stir in the flour and bake for an hour.'

        with self.assertRaises(PostingExtractionError) as raised:
            services.import_job_posting(recipe)

        self.assertEqual(raised.exception.reason, 'no fields found')


class FakeComprehend:
    def __init__(self, entities=(), unavailable=False):
        self.entities = list(entities)
        self.unavailable = unavailable
        self.calls = 0

    def detect_entities(self, text):
        self.calls += 1
        if self.unavailable:
            raise PostingExtractionError('service unavailable')
        return self.entities


class ImportJobPostingServiceTests(SimpleTestCase):
    def reason(self, posting_text, client):
        with self.assertRaises(PostingExtractionError) as raised:
            services.import_job_posting(posting_text, client)
        return raised.exception.reason

    def test_posting_is_turned_into_extracted_fields(self):
        extracted = services.import_job_posting(POSTING, FakeComprehend(POSTING_ENTITIES))

        self.assertEqual(extracted.employer, 'Northwind Logistics')
        self.assertEqual(extracted.deadline, date(2027, 1, 15))

    def test_empty_or_too_long_text_never_reaches_comprehend(self):
        comprehend = FakeComprehend(POSTING_ENTITIES)

        self.assertEqual(self.reason('', comprehend), 'empty')
        self.assertEqual(self.reason('  \n ', comprehend), 'empty')
        self.assertEqual(self.reason('x' * 20_001, comprehend), 'too long')
        self.assertEqual(comprehend.calls, 0)

    def test_text_at_the_length_limit_is_accepted(self):
        posting = POSTING.ljust(20_000)

        self.assertEqual(
            services.import_job_posting(posting, FakeComprehend(POSTING_ENTITIES)).employer,
            'Northwind Logistics',
        )

    def test_unavailable_comprehend_is_reported_to_the_student(self):
        reason = self.reason(POSTING, FakeComprehend(unavailable=True))

        self.assertEqual(reason, 'service unavailable')
        self.assertEqual(
            PostingExtractionError(reason).message,
            "The posting can't be read right now. Try again, or fill in the fields yourself.",
        )


class JobPostingImportApiTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user('maya.okafor', password='demo-pass'))

    def import_posting(self, posting_text, entities=(), unavailable=False):
        def detect_entities(client, text):
            if unavailable:
                raise PostingExtractionError('service unavailable')
            return list(entities)

        with mock.patch.object(PostingRulesClient, 'detect_entities', detect_entities):
            return self.client.post(
                '/api/applications/import-posting/',
                {'postingText': posting_text},
                'application/json',
            )

    def test_student_gets_the_fields_found_in_a_posting(self):
        response = self.import_posting(POSTING, POSTING_ENTITIES)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                'jobTitle': 'Junior Cloud Developer',
                'employer': 'Northwind Logistics',
                'location': 'Mississauga, Ontario',
                'deadline': '2027-01-15',
                'skills': ['Python', 'JavaScript', 'SQL', 'Django', 'AWS'],
            },
        )

    def test_each_extension_answers_with_its_message(self):
        cases = [
            ('', {}, 400, 'Paste the text of a job posting first.'),
            ('Banana bread\nMash the bananas.', {}, 422, 'No job details were found in this text. '
             'Fill in the fields yourself.'),
            (POSTING, {'unavailable': True}, 503, "The posting can't be read right now. "
             'Try again, or fill in the fields yourself.'),
        ]
        for posting_text, options, status_code, message in cases:
            with self.subTest(status_code=status_code):
                response = self.import_posting(posting_text, **options)
                self.assertEqual(response.status_code, status_code)
                self.assertEqual(response.json(), {'detail': message})

    def test_nobody_signed_in_is_refused(self):
        self.client.logout()

        self.assertEqual(self.import_posting(POSTING, POSTING_ENTITIES).status_code, 403)

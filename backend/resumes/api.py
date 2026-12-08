from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import services as accounts

from . import services
from .domain import (
    MAX_UPLOAD_BYTES,
    UNREADABLE,
    ResumeLimitReachedError,
    ResumeNotFoundError,
    ResumeNotReviewableError,
    ResumeUpload,
    ResumeValidationError,
    SectionType,
)

CHOOSE_A_FILE = 'Choose a PDF or DOCX file to upload.'
NOT_FOUND = {'detail': 'Resume not found.'}
CONTENT_TYPES = {
    'pdf': 'application/pdf',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
}

# The domain names fields in snake_case; the frontend's JSON uses camelCase.
JSON_FIELD = {'file': 'file', 'version_name': 'versionName'}


class ResumeVersionSerializer(serializers.Serializer):
    """Turns the multipart upload into a ResumeUpload, and a ResumeVersion into JSON."""

    file = serializers.FileField(
        error_messages={'required': CHOOSE_A_FILE, 'invalid': CHOOSE_A_FILE, 'empty': UNREADABLE}
    )
    versionName = serializers.CharField(allow_blank=True, default='')

    def to_upload(self):
        file = self.validated_data['file']
        return ResumeUpload(
            file_name=file.name,
            content_type=file.content_type or '',
            size_bytes=file.size,
            # Reading stops just past the limit, so an oversized file is never loaded whole.
            content=file.read(MAX_UPLOAD_BYTES + 1),
            version_name=self.validated_data['versionName'],
        )

    @staticmethod
    def to_json(version):
        return {
            'id': version.id,
            'versionName': version.version_name,
            'parseStatus': version.parse_status.value,
            'isPrimary': version.is_primary,
            'uploaded': timezone.localdate(version.uploaded_at).isoformat(),
            'fileType': version.file.file_type,
            # Retry is a later increment, so every version is still on its first attempt.
            'parseAttempts': 1,
            'failureReason': version.failure_reason,
            # Every section type, with an empty string for one parsing did not find.
            'sections': {
                section_type.value: getattr(version.section(section_type), 'text', '')
                for section_type in SectionType
            },
            'skills': version.skills,
        }


class ResumeVersionsView(APIView):
    def get(self, request):
        versions = services.list_resume_versions(accounts.current_student(request))
        return Response([ResumeVersionSerializer.to_json(version) for version in versions])

    def post(self, request):
        serializer = ResumeVersionSerializer(data=request.data)
        if not serializer.is_valid():
            first_messages = {field: messages[0] for field, messages in serializer.errors.items()}
            return Response(first_messages, status=status.HTTP_400_BAD_REQUEST)
        try:
            version = services.upload_resume(
                accounts.current_student(request), serializer.to_upload()
            )
        except ResumeLimitReachedError as error:
            return Response({'detail': str(error)}, status=status.HTTP_409_CONFLICT)
        except ResumeValidationError as error:
            return Response(
                {JSON_FIELD[error.field]: error.reason}, status=status.HTTP_400_BAD_REQUEST
            )
        return Response(ResumeVersionSerializer.to_json(version), status=status.HTTP_201_CREATED)


class ResumeVersionView(APIView):
    """One version with its parsed sections and skills, for the student who owns it only."""

    def get(self, request, version_id):
        try:
            version = services.get_resume_version(accounts.current_student(request), version_id)
        except ResumeNotFoundError:
            return Response(NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        return Response(ResumeVersionSerializer.to_json(version))


class ResumeFileView(APIView):
    """The uploaded file, for the Original file panel of the review screen."""

    def get(self, request, version_id):
        try:
            version, content = services.open_resume_file(
                accounts.current_student(request), version_id
            )
        except ResumeNotFoundError:
            return Response(NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        is_pdf = version.file.file_type == 'pdf'
        response = HttpResponse(content, content_type=CONTENT_TYPES[version.file.file_type])
        # A PDF opens in the page; anything else downloads rather than running in the browser.
        response['Content-Disposition'] = content_disposition_header(
            as_attachment=not is_pdf, filename=version.file.file_name
        )
        response['Cache-Control'] = 'private, no-store'
        return response


class ConfirmResumeView(APIView):
    def post(self, request, version_id):
        try:
            version = services.confirm_resume(accounts.current_student(request), version_id)
        except ResumeNotFoundError:
            return Response(NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        except ResumeNotReviewableError as error:
            return Response({'detail': str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(ResumeVersionSerializer.to_json(version))

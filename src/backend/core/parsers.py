"""Request parsers."""

import io

from django.conf import settings

from rest_framework import exceptions, parsers, status


class PayloadTooLarge(exceptions.APIException):
    """The body of the request is longer than `DATA_UPLOAD_MAX_MEMORY_SIZE`."""

    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    default_detail = "The request body is too large."
    default_code = "payload_too_large"


class LimitedJSONParser(parsers.JSONParser):
    """
    The JSON parser, refusing bodies over `DATA_UPLOAD_MAX_MEMORY_SIZE` bytes: Django only
    applies that limit to form-encoded bodies, not to what DRF reads from the stream.
    """

    def parse(self, stream, media_type=None, parser_context=None):
        limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE
        request = (parser_context or {}).get("request")
        declared = request.META.get("CONTENT_LENGTH") if request is not None else None
        if declared and str(declared).isdigit() and int(declared) > limit:
            raise PayloadTooLarge()
        # The Content-Length may be missing (chunked) or wrong: read one byte too many at most.
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise PayloadTooLarge()
        return super().parse(io.BytesIO(data), media_type, parser_context)

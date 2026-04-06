# core/exceptions.py
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """
    Returns consistent JSON error envelope:
      { "error": true, "message": "...", "details": {...}, "status": 400 }
    """
    response = exception_handler(exc, context)

    if response is not None:
        response.data = {
            "error":   True,
            "message": _first_message(response.data),
            "details": response.data,
            "status":  response.status_code,
        }
    return response


def _first_message(data):
    if isinstance(data, dict):
        for key in ('detail', 'non_field_errors', 'message'):
            if key in data:
                v = data[key]
                return str(v[0]) if isinstance(v, list) else str(v)
        first = next(iter(data.values()), 'Validation error')
        return str(first[0]) if isinstance(first, list) else str(first)
    if isinstance(data, list) and data:
        return str(data[0])
    return str(data)

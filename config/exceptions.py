"""Custom exception handler for clean, consistent API error responses."""

from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Wrap DRF validation and HTTP errors in a predictable JSON shape."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        response.data = {"error": str(data["detail"]), "details": data}
    elif isinstance(data, dict) and "error" not in data:
        first_message = _extract_first_message(data)
        response.data = {"error": first_message, "details": data}
    elif isinstance(data, list):
        response.data = {
            "error": str(data[0]) if data else "Request validation failed.",
            "details": data,
        }
    return response


def _extract_first_message(data: dict) -> str:
    """Return the first human-readable error message from a DRF error dict."""
    for field, value in data.items():
        if isinstance(value, list) and value:
            return f"{field}: {value[0]}" if field != "non_field_errors" else str(value[0])
        if isinstance(value, str):
            return f"{field}: {value}" if field != "non_field_errors" else value
        if isinstance(value, dict):
            return _extract_first_message(value)
    return "Request failed."

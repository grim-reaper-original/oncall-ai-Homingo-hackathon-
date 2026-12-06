def handle(handler, request):
    """Thin request wrapper used by every endpoint."""
    result = handler(request)
    return result

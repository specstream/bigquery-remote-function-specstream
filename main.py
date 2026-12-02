"""Cloud Run functions entry point: deploy with --entry-point specstream (see README)."""

import json

import functions_framework

from remote import handle


@functions_framework.http
def specstream(request):
    status, body = handle(request.get_json(silent=True))
    return json.dumps(body), status, {"Content-Type": "application/json"}

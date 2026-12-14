# Development bridge: runs Python sent from this machine inside TouchDesigner.
# Only accepts 127.0.0.1 requests carrying the token in tools/.bridge_token.
# Left out of the submitted TOE by tools/package.py.
import contextlib
import io
import json
import traceback
from pathlib import Path


def _token():
    path = Path(project.folder) / 'tools' / '.bridge_token'
    return path.read_text().strip() if path.exists() else None


def onHTTPRequest(webServerDAT, request, response):
    response['statusCode'] = 200
    response['statusReason'] = 'OK'
    expected = _token()
    headers = {k.lower(): v for k, v in request.items() if isinstance(k, str)}
    given = headers.get('x-bridge-token') or request.get('pars', {}).get('token')
    if not expected or given != expected or request.get('clientAddress', '').split(':')[0] not in ('127.0.0.1', '::1', 'localhost'):
        response['statusCode'] = 403
        response['statusReason'] = 'Forbidden'
        response['data'] = 'forbidden'
        return response
    code = request.get('data', b'')
    if isinstance(code, bytes):
        code = code.decode('utf-8')
    out = io.StringIO()
    scope = dict(globals())
    scope['result'] = None
    result = {'ok': True}
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(code, '<bridge>', 'exec'), scope)
        result['result'] = scope.get('result')
    except Exception:
        result['ok'] = False
        result['error'] = traceback.format_exc()
    result['out'] = out.getvalue()
    response['data'] = json.dumps(result, default=str, ensure_ascii=False)
    return response

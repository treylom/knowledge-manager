"""Pure JSON byte adapter for the synthetic rerank contract. No HTTP or IO."""
import json


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def _constant(_):
    raise ValueError('non-standard JSON number')


def handle(adapter, body):
    """Parse UTF-8 JSON bytes, call the synthetic adapter once, return JSON bytes.

    Invalid input or invalid scorer output raises ValueError; no HTTP status is
    defined here. The caller must not expose exception details to a client.
    """
    if not isinstance(body, bytes):
        raise ValueError('body must be bytes')
    try:
        request = json.loads(body.decode('utf-8'), object_pairs_hook=_object, parse_constant=_constant)
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise ValueError('invalid JSON') from exc
    result = adapter.rerank(request)
    return json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')

"""Herkunftskontext gegen Echos: Was der Connector anwendet, erzeugt kein neues Ausgangsereignis."""

import contextlib
import contextvars

_sync_origin = contextvars.ContextVar("mp_feuer_sync_origin", default=None)


@contextlib.contextmanager
def sync_origin(job_id):
    token = _sync_origin.set(job_id)
    try:
        yield
    finally:
        _sync_origin.reset(token)


def current_sync_origin():
    return _sync_origin.get()

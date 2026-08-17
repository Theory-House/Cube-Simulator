"""The dashboard's Python half: black box actions over local HTTP.

Lives under ``GUI-Interface/`` because the dashboard is its only consumer. The CLI
calls the same actions directly, in-process, with no HTTP involved.
"""

from .server import Bridge, Handler, serve

__all__ = ["Bridge", "Handler", "serve"]

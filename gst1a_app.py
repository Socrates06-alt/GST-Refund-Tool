"""Only so the current Render start command (gunicorn gst1a_app:app) keeps working.
Change the Render start command to:  gunicorn app:app --workers 1 --timeout 120   and then delete this file."""
from app import app  # noqa: F401

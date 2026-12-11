"""Test setup: fake settings, so the app can be imported without a real .env.

No database server is needed. Tests that touch the database give the route an
in-memory SQLite database instead (see the sgo_db fixture in test_hotfix.py).
"""
import os

os.environ.update({
    "SECRET_KEY": "test-secret-key",
    "DATABASE_SERVER": "localhost",
    "DATABASE_NAME": "unused",
    "DATABASE_UID": "unused",
    "DATABASE_PASSWORD": "unused",
    "DATABASE_PORT": "1433",
    "SERVER_KEY_CAPTCHA": "unused",
    "INTERNAL_JOB_SECRET": "unused",
    "admin_secret": "unused",
    "AZURE_EMAIL_CONNECTION_STRING": "endpoint=https://fake.invalid/;accesskey=ZmFrZQ==",
    "AZURE_EMAIL_SENDER": "DoNotReply@test.invalid",
})

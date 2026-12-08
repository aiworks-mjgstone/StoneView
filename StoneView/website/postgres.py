import psycopg
from django.conf import settings
from psycopg.rows import dict_row


def get_connection():
    """Opens a PostgreSQL connection whose rows come back as dictionaries."""
    return psycopg.connect(**settings.POSTGRES, row_factory=dict_row, connect_timeout=10)

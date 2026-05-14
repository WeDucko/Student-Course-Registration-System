import os
import psycopg2


def get_connection():
    """Open and return a PostgreSQL connection for this app."""
    db_password = os.getenv("DB_PASSWORD")
    if not db_password:
        raise RuntimeError("DB_PASSWORD is not set. Set it in your environment before running the app.")

    return psycopg2.connect(
        dbname="course_registration",
        user="postgres",
        password=db_password,
        host="localhost",
        port="5432",
    )
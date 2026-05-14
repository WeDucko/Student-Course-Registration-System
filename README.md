# Student Course Registration System

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:
   - `pip install -r requirements.txt`
3. Create the database schema and load sample data using:
   - `sql/create_tables.sql`
   - `sql/sample_data.sql`
4. Set the required database password environment variable:
   - PowerShell (current terminal): `$env:DB_PASSWORD="your_password"`
   - PowerShell (persist for new terminals): `setx DB_PASSWORD "your_password"`
5. Update non-secret database connection settings in `db.py` if needed (`dbname`, `user`, `host`, `port`).
6. Optional: set a Flask session secret for login state:
   - PowerShell (current terminal): `$env:FLASK_SECRET_KEY="your_secret_key"`
7. Run the app:
   - `python app.py`

## Demo Login Accounts

- Admin: `admin` / `admin123`
- Viewer: `viewer` / `viewer123`
- Student: `student` / `student123`

These accounts are seeded in the `UserAccount` table by `sql/sample_data.sql`.

Viewer accounts can access read-only pages.
Student accounts can access `update_student`, `add_enrollment`, and `delete_enrollment`.
Admin accounts can add, update, and delete all records.

## Query Types Implemented

1. SELECT + WHERE filter
   - `/students`, `/courses`, `/enrollment`
2. SELECT + JOIN
   - `/enrollment_details`
3. SELECT + GROUP BY aggregate
   - `/enrollment_summary`
4. SELECT + ORDER BY + LIMIT
   - `/top_courses`
5. INSERT
   - `/add_student`, `/add_course`, `/add_enrollment`
6. UPDATE
   - `/update_student`
7. DELETE
   - `/delete_student`, `/delete_course`, `/delete_enrollment`
8. HAVING-based report query
   - `/advanced_report`

## Notes for Demo

- All data-entry and delete routes include input validation and friendly error handling.
- Delete course supports confirm-before-cascade behavior for attached enrollments.
- Templates share a base layout via `templates/base.html`.

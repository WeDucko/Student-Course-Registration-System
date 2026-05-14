import os
from datetime import date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session
import psycopg2
from db import get_connection

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-me")


def fetch_user_by_username(username):
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT username, password, role FROM UserAccount WHERE username = %s",
            (username,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return {"username": row[0], "password": row[1], "role": row[2]}
    except psycopg2.Error:
        return None
    finally:
        if conn is not None:
            conn.close()


def get_current_user():
    username = session.get("username")
    if not username:
        return None

    user = fetch_user_by_username(username)
    if not user:
        session.clear()
        return None

    return {"username": username, "role": user["role"]}


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if get_current_user() is None:
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped_view


def roles_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            current_user = get_current_user()
            if current_user is None:
                return redirect(url_for("login"))
            if current_user["role"] not in allowed_roles:
                return render_template("access_denied.html"), 403
            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


def admin_required(view_func):
    return roles_required("admin")(view_func)


@app.context_processor
def inject_auth_context():
    current_user = get_current_user()
    return {
        "current_user": current_user,
        "current_role": current_user["role"] if current_user else None,
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user() is not None:
        return redirect(url_for("home"))

    error_message = None
    username = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        user = fetch_user_by_username(username)

        if user and user["password"] == password:
            session["username"] = username
            return redirect(url_for("home"))

        error_message = "Invalid username or password, or the user table is unavailable."

    return render_template("login.html", error=error_message, username=username)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def home():
    """Render the landing page (index.html)."""
    return render_template("index.html")

@app.route("/students")
@roles_required("admin", "viewer")
def students():
    """Display students and allow filtering by optional name and major search terms."""
    name_filter = request.args.get("name", "").strip()
    major_filter = request.args.get("major", "").strip()
    rows = []
    error_message = None

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        query = "SELECT * FROM Student WHERE 1=1"
        params = []

        if name_filter:
            query += " AND name ILIKE %s"
            params.append(f"%{name_filter}%")

        if major_filter:
            query += " AND major ILIKE %s"
            params.append(f"%{major_filter}%")

        query += " ORDER BY student_id"
        cur.execute(query, params)
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load students. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template(
        "students.html",
        students=rows,
        name_filter=name_filter,
        major_filter=major_filter,
        error=error_message,
    )

@app.route("/courses")
@login_required
def courses():
    """Fetch every row from the Course table and display it in courses.html."""
    name_filter = request.args.get("name", "").strip()
    department_filter = request.args.get("department", "").strip()
    rows = []
    error_message = None
    
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = "SELECT * FROM Course WHERE 1=1"
        params = []
        if name_filter:
            query += " AND title ILIKE %s"
            params.append(f"%{name_filter}%")
        if department_filter:
            query += " AND department ILIKE %s"
            params.append(f"%{department_filter}%")

        query += " ORDER BY course_id"
        cur.execute(query, params)
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load courses. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template(
        "courses.html",
        courses=rows,
        name_filter=name_filter,
        department_filter=department_filter,
        error=error_message,
    )

@app.route("/enrollment")
@login_required
def enrollment():
    """Fetch every row from the Enrollment table and display it in enrollment.html."""
    student_id_filter = request.args.get("student_id", "").strip()
    course_id_filter = request.args.get("course_id", "").strip()
    rows = []
    error_message = None
    
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = "SELECT * FROM Enrollment WHERE 1=1"
        params = []
        if student_id_filter:
            query += " AND student_id::text ILIKE %s"
            params.append(f"{student_id_filter}")
        if course_id_filter:
            query += " AND course_id::text ILIKE %s"
            params.append(f"{course_id_filter}")

        query += " ORDER BY student_id, course_id"
        cur.execute(query, params)
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load enrollments. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template(
        "enrollment.html",
        enrollments=rows,
        student_id_filter=student_id_filter,
        course_id_filter=course_id_filter,
        error=error_message,
    )

@app.route("/enrollment_details")
@login_required
def enrollment_details():
    """Fetch detailed enrollment information by joining Student, Course, and Enrollment tables."""
    student_name_filter = request.args.get("student_name", "").strip()
    course_title_filter = request.args.get("course_title", "").strip()
    
    rows = []
    error_message = None

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = """
            SELECT s.name AS student_name, c.title AS course_title, e.semester AS semester, e.enrollment_date
            FROM Enrollment e
            JOIN Student s ON e.student_id = s.student_id
            JOIN Course c ON e.course_id = c.course_id
            WHERE 1=1
        """
        params = []

        if student_name_filter:
            query += " AND s.name ILIKE %s"
            params.append(f"%{student_name_filter}%")

        if course_title_filter:
            query += " AND c.title ILIKE %s"
            params.append(f"%{course_title_filter}%")

        query += " ORDER BY s.name, c.title"
        cur.execute(query, params)
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load enrollment details. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template(
        "enrollment_detail.html",
        enrollment_details=rows,
        student_name_filter=student_name_filter,
        course_title_filter=course_title_filter,
        error=error_message,
    )

@app.route("/enrollment_summary")
@login_required
def enrollment_summary():
    """Fetch summary enrollment information by counting enrollments per course."""
    rows = []
    error_message = None

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = """
            SELECT c.title AS course_title, COUNT(e.student_id) AS enrollment_count
            FROM Course c
            LEFT JOIN Enrollment e ON c.course_id = e.course_id
            GROUP BY c.course_id
            ORDER BY enrollment_count DESC, c.title
        """
        cur.execute(query)
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load enrollment summary. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template("enrollment_summary.html", enrollment_summary=rows, error=error_message)

@app.route("/add_student", methods=["GET", "POST"])
@admin_required
def add_student():
    """Handle adding a new student via a form."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        major = request.form.get("major", "").strip()
        email = request.form.get("email", "").strip()
        
        if name and major:
            conn = None
            try:
                conn = get_connection()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO Student (name, major, email) VALUES (%s, %s, %s)",
                    (name, major, email or None),
                )
                conn.commit()
                return render_template("add_student.html", success=True, name="", major="", email="")
            except psycopg2.Error:
                if conn is not None:
                    conn.rollback()
                error_message = "Unable to add student. Please try again."
                return render_template(
                    "add_student.html",
                    error=error_message,
                    name=name,
                    major=major,
                    email=email,
                )
            finally:
                if conn is not None:
                    conn.close()
        else:
            error_message = "Name and major are required."
            return render_template(
                "add_student.html",
                error=error_message,
                name=name,
                major=major,
                email=email,
            )
    
    return render_template("add_student.html", name="", major="", email="")

@app.route("/add_enrollment", methods=["GET", "POST"])
@roles_required("admin", "student")
def add_enrollment():
    """Handle adding a new enrollment via a form."""
    today_iso = date.today().isoformat()
    current_user = get_current_user()
    locked_student_id = 1 if current_user and current_user["role"] == "student" else None

    if request.method == "POST":
        student_id = str(locked_student_id) if locked_student_id is not None else request.form.get("student_id", "").strip()
        course_id = request.form.get("course_id", "").strip()
        semester = request.form.get("semester", "").strip()
        enrollment_date = today_iso
        
        if student_id and course_id and semester:
            try:
                student_id_int = int(student_id)
                course_id_int = int(course_id)

                conn = get_connection()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO Enrollment (student_id, course_id, semester, enrollment_date) VALUES (%s, %s, %s, %s)",
                    (student_id_int, course_id_int, semester, enrollment_date),
                )
                conn.commit()
                conn.close()
                return render_template(
                    "add_enrollment.html",
                    success=True,
                    student_id="",
                    course_id="",
                    semester="",
                    enrollment_date=today_iso,
                    locked_student_id=locked_student_id,
                )
            except ValueError:
                error_message = "Student ID and Course ID must be numeric."
                return render_template(
                    "add_enrollment.html",
                    error=error_message,
                    student_id=student_id,
                    course_id=course_id,
                    semester=semester,
                    enrollment_date=today_iso,
                    locked_student_id=locked_student_id,
                )
            except psycopg2.Error:
                if 'conn' in locals():
                    conn.rollback()
                    conn.close()
                error_message = "Unable to add enrollment. Check student/course IDs and make sure this enrollment does not already exist."
                return render_template(
                    "add_enrollment.html",
                    error=error_message,
                    student_id=student_id,
                    course_id=course_id,
                    semester=semester,
                    enrollment_date=today_iso,
                    locked_student_id=locked_student_id,
                )
        else:
            error_message = "Student ID, Course ID, and semester are required."
            return render_template(
                "add_enrollment.html",
                error=error_message,
                student_id=student_id,
                course_id=course_id,
                semester=semester,
                enrollment_date=today_iso,
                locked_student_id=locked_student_id,
            )
    
    return render_template(
        "add_enrollment.html",
        student_id="",
        course_id="",
        semester="",
        enrollment_date=today_iso,
        locked_student_id=locked_student_id,
    )

@app.route("/add_course", methods=["GET", "POST"])
@admin_required
def add_course():
    """Handle adding a new course via a form."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        department = request.form.get("department", "").strip()
        credits = request.form.get("credits", "").strip()
        
        if title and department and credits:
            try:
                credits_int = int(credits)

                conn = get_connection()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO Course (title, department, credits) VALUES (%s, %s, %s)",
                    (title, department, credits_int),
                )
                conn.commit()
                conn.close()
                return render_template("add_course.html", success=True, title="", department="", credits="")
            except ValueError:
                error_message = "Credits must be numeric."
                return render_template(
                    "add_course.html",
                    error=error_message,
                    title=title,
                    department=department,
                    credits=credits,
                )
            except psycopg2.Error:
                if 'conn' in locals():
                    conn.rollback()
                    conn.close()
                error_message = "Unable to add course. Please try again."
                return render_template(
                    "add_course.html",
                    error=error_message,
                    title=title,
                    department=department,
                    credits=credits,
                )
        else:
            error_message = "Title, department, and credits are required."
            return render_template(
                "add_course.html",
                error=error_message,
                title=title,
                department=department,
                credits=credits,
            )
    
    return render_template("add_course.html", title="", department="", credits="")


@app.route("/update_student", methods=["GET", "POST"])
@roles_required("admin", "student")
def update_student():
    """Handle updating an existing student's major and/or email by student_id."""
    if request.method == "GET":
        success = request.args.get("updated") == "1"
        return render_template(
            "update_student.html",
            success=success,
            student_id="",
            major="",
            email="",
        )

    student_id = request.form.get("student_id", "").strip()
    major = request.form.get("major", "").strip()
    email = request.form.get("email", "").strip()

    if not student_id:
        error_message = "Student ID is required."
        return render_template("update_student.html", error=error_message, student_id=student_id, major=major, email=email)

    try:
        student_id_int = int(student_id)
    except ValueError:
        error_message = "Student ID must be numeric."
        return render_template("update_student.html", error=error_message, student_id=student_id, major=major, email=email)

    if not major and not email:
        error_message = "Enter a new major, a new email, or both."
        return render_template("update_student.html", error=error_message, student_id=student_id, major=major, email=email)

    set_clauses = []
    params = []
    if major:
        set_clauses.append("major = %s")
        params.append(major)
    if email:
        set_clauses.append("email = %s")
        params.append(email)
    params.append(student_id_int)

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = f"UPDATE Student SET {', '.join(set_clauses)} WHERE student_id = %s"
        cur.execute(query, params)
        if cur.rowcount == 0:
            error_message = "No student found for that ID."
            return render_template("update_student.html", error=error_message, student_id=student_id, major=major, email=email)

        conn.commit()
        return redirect(url_for("update_student", updated="1"))
    except psycopg2.Error:
        if conn is not None:
            conn.rollback()
        error_message = "Unable to update student. Please try again."
        return render_template("update_student.html", error=error_message, student_id=student_id, major=major, email=email)
    finally:
        if conn is not None:
            conn.close()


@app.route("/top_courses")
@login_required
def top_courses():
    """Show top N courses by enrollment count (ORDER BY + LIMIT)."""
    limit_raw = request.args.get("limit", "5").strip()
    rows = []
    error_message = None

    try:
        limit_value = int(limit_raw)
        if limit_value <= 0:
            raise ValueError()
    except ValueError:
        limit_value = 5
        error_message = "Limit must be a positive number. Showing top 5."

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = """
            SELECT c.course_id, c.title, c.department, COUNT(e.student_id) AS enrollment_count
            FROM Course c
            LEFT JOIN Enrollment e ON c.course_id = e.course_id
            GROUP BY c.course_id, c.title, c.department
            ORDER BY enrollment_count DESC, c.title
            LIMIT %s
        """
        cur.execute(query, (limit_value,))
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load top courses. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template("top_courses.html", top_courses=rows, limit_value=limit_value, error=error_message)


@app.route("/advanced_report")
@login_required
def advanced_report():
    """Show courses meeting a minimum enrollment count (HAVING report query)."""
    min_count_raw = request.args.get("min_count", "2").strip()
    rows = []
    error_message = None

    try:
        min_count = int(min_count_raw)
        if min_count < 0:
            raise ValueError()
    except ValueError:
        min_count = 2
        error_message = "Minimum count must be non-negative. Using 2."

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = """
            SELECT c.course_id, c.title, COUNT(e.student_id) AS enrollment_count
            FROM Course c
            LEFT JOIN Enrollment e ON c.course_id = e.course_id
            GROUP BY c.course_id, c.title
            HAVING COUNT(e.student_id) >= %s
            ORDER BY enrollment_count DESC, c.title
        """
        cur.execute(query, (min_count,))
        rows = cur.fetchall()
    except psycopg2.Error:
        error_message = "Unable to load advanced report. Please try again."
    finally:
        if conn is not None:
            conn.close()

    return render_template("advanced_report.html", report_rows=rows, min_count=min_count, error=error_message)

@app.route("/delete_student", methods=["GET", "POST"])
@admin_required
def delete_student():
    """Handle deleting a student by student_id."""
    if request.method == "GET":
        success = request.args.get("deleted") == "1"
        return render_template("delete_student.html", student_id="", success=success, confirm_required=False, enrollment_count=0)

    student_id = request.form.get("student_id", "").strip()
    confirm_delete = request.form.get("confirm_delete") == "1"
    if not student_id:
        error_message = "Student ID is required."
        return render_template("delete_student.html", error=error_message, student_id=student_id, confirm_required=False, enrollment_count=0)

    try:
        student_id_int = int(student_id)
    except ValueError:
        error_message = "Student ID must be numeric."
        return render_template("delete_student.html", error=error_message, student_id=student_id, confirm_required=False, enrollment_count=0)

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM Enrollment WHERE student_id = %s", (student_id_int,))
        enrollment_count = cur.fetchone()[0]

        if enrollment_count > 0 and not confirm_delete:
            warning_message = (
                f"This student has {enrollment_count} attached enrollment record(s). "
                "Submit again to confirm deleting the student and all attached enrollments."
            )
            return render_template(
                "delete_student.html",
                warning=warning_message,
                student_id=student_id,
                confirm_required=True,
                enrollment_count=enrollment_count,
            )

        if enrollment_count > 0:
            cur.execute("DELETE FROM Enrollment WHERE student_id = %s", (student_id_int,))

        cur.execute("DELETE FROM Student WHERE student_id = %s", (student_id_int,))
        if cur.rowcount == 0:
            error_message = "No student found for that ID."
            return render_template("delete_student.html", error=error_message, student_id=student_id, confirm_required=False, enrollment_count=0)

        conn.commit()
        return redirect(url_for("delete_student", deleted="1"))
    except psycopg2.Error:
        if conn is not None:
            conn.rollback()
        error_message = "Unable to delete student. Please try again."
        return render_template("delete_student.html", error=error_message, student_id=student_id, confirm_required=False, enrollment_count=0)
    finally:
        if conn is not None:
            conn.close()


@app.route("/delete_course", methods=["GET", "POST"])
@admin_required
def delete_course():
    """Handle deleting a course by course_id."""
    if request.method == "GET":
        success = request.args.get("deleted") == "1"
        return render_template(
            "delete_course.html",
            course_id="",
            success=success,
            confirm_required=False,
            enrollment_count=0,
        )

    course_id = request.form.get("course_id", "").strip()
    confirm_delete = request.form.get("confirm_delete") == "1"
    if not course_id:
        error_message = "Course ID is required."
        return render_template(
            "delete_course.html",
            error=error_message,
            course_id=course_id,
            confirm_required=False,
            enrollment_count=0,
        )

    try:
        course_id_int = int(course_id)
    except ValueError:
        error_message = "Course ID must be numeric."
        return render_template(
            "delete_course.html",
            error=error_message,
            course_id=course_id,
            confirm_required=False,
            enrollment_count=0,
        )

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM Enrollment WHERE course_id = %s", (course_id_int,))
        enrollment_count = cur.fetchone()[0]

        if enrollment_count > 0 and not confirm_delete:
            warning_message = (
                f"This course has {enrollment_count} attached enrollment record(s). "
                "Submit again to confirm deleting the course and all attached enrollments."
            )
            return render_template(
                "delete_course.html",
                warning=warning_message,
                course_id=course_id,
                confirm_required=True,
                enrollment_count=enrollment_count,
            )

        if enrollment_count > 0:
            cur.execute("DELETE FROM Enrollment WHERE course_id = %s", (course_id_int,))

        cur.execute("DELETE FROM Course WHERE course_id = %s", (course_id_int,))
        if cur.rowcount == 0:
            error_message = "No course found for that ID."
            return render_template(
                "delete_course.html",
                error=error_message,
                course_id=course_id,
                confirm_required=False,
                enrollment_count=0,
            )

        conn.commit()
        return redirect(url_for("delete_course", deleted="1"))
    except psycopg2.Error:
        if conn is not None:
            conn.rollback()
        error_message = "Unable to delete course. Please try again."
        return render_template(
            "delete_course.html",
            error=error_message,
            course_id=course_id,
            confirm_required=False,
            enrollment_count=0,
        )
    finally:
        if conn is not None:
            conn.close()


@app.route("/delete_enrollment", methods=["GET", "POST"])
@roles_required("admin", "student")
def delete_enrollment():
    """Handle deleting an enrollment by student_id, course_id, and semester."""
    if request.method == "GET":
        success = request.args.get("deleted") == "1"
        return render_template(
            "delete_enrollment.html",
            success=success,
            student_id="",
            course_id="",
            semester="",
        )

    student_id = request.form.get("student_id", "").strip()
    course_id = request.form.get("course_id", "").strip()
    semester = request.form.get("semester", "").strip()

    if not student_id or not course_id or not semester:
        error_message = "Student ID, Course ID, and semester are required."
        return render_template(
            "delete_enrollment.html",
            error=error_message,
            student_id=student_id,
            course_id=course_id,
            semester=semester,
        )

    try:
        student_id_int = int(student_id)
        course_id_int = int(course_id)
    except ValueError:
        error_message = "Student ID and Course ID must be numeric."
        return render_template(
            "delete_enrollment.html",
            error=error_message,
            student_id=student_id,
            course_id=course_id,
            semester=semester,
        )

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM Enrollment WHERE student_id = %s AND course_id = %s AND semester = %s",
            (student_id_int, course_id_int, semester),
        )
        if cur.rowcount == 0:
            error_message = "No enrollment found for that student, course, and semester."
            return render_template(
                "delete_enrollment.html",
                error=error_message,
                student_id=student_id,
                course_id=course_id,
                semester=semester,
            )

        conn.commit()
        return redirect(url_for("delete_enrollment", deleted="1"))
    except psycopg2.Error:
        if conn is not None:
            conn.rollback()
        error_message = "Unable to delete enrollment. Please try again."
        return render_template(
            "delete_enrollment.html",
            error=error_message,
            student_id=student_id,
            course_id=course_id,
            semester=semester,
        )
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    app.run(debug=True)
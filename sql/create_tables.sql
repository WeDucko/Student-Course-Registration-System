CREATE TABLE Student (
    student_id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    major VARCHAR(50),
    email VARCHAR(100)
);

CREATE TABLE UserAccount (
    username VARCHAR(50) PRIMARY KEY,
    password VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('admin', 'viewer', 'student'))
);

CREATE TABLE Course (
    course_id SERIAL PRIMARY KEY,
    title VARCHAR(100),
    credits INT,
    department VARCHAR(50)
);

CREATE TABLE Enrollment (
    student_id INT,
    course_id INT,
    semester VARCHAR(20),
    enrollment_date DATE,
    PRIMARY KEY (student_id, course_id, semester),
    FOREIGN KEY (student_id) REFERENCES Student(student_id),
    FOREIGN KEY (course_id) REFERENCES Course(course_id)
);
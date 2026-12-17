import os
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

IS_MAC = True
# 비밀번호는 코드에 적지 않고 .env 파일(또는 환경변수)에서 읽는다.
load_dotenv(Path(__file__).with_name(".env"))
DB_PASSWORD = os.getenv("DB_PASSWORD", "")


def get_connection():
    if IS_MAC:
        return pyodbc.connect(
            "DRIVER={ODBC Driver 18 for SQL Server};"
            "SERVER=localhost,1433;"
            "DATABASE=univ_calc;"
            "UID=sa;"
            f"PWD={DB_PASSWORD};"
            "TrustServerCertificate=yes;"
        )

    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        "SERVER=localhost;"
        "DATABASE=univ_calc;"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )


def fetch_all(cursor):
    columns = [column[0] for column in cursor.description]
    rows = cursor.fetchall()
    return columns, [list(row) for row in rows]


def get_graduation_result(cursor, track_type):
    cursor.execute("EXEC usp_CheckGraduation ?", (track_type,))
    return fetch_all(cursor)


def get_subject_list(cursor):
    cursor.execute("""
    SELECT
        S.SubjectCode AS 과목코드,
        S.SubjectName AS 과목명,
        S.Category AS 이수구분,
        S.Credit AS 학점,
        ISNULL(CONVERT(VARCHAR(10), C.TakenYear), '-') AS 수강연도,
        ISNULL(C.Semester, '-') AS 학기
    FROM SubjectCatalog S
    LEFT JOIN CourseHistory C
        ON S.SubjectName = C.SubjectName
    ORDER BY
        C.TakenYear,
        CASE
            WHEN C.Semester = N'1학기' THEN 1
            WHEN C.Semester = N'2학기' THEN 2
            WHEN C.Semester = N'여름학기' THEN 3
            WHEN C.Semester = N'겨울학기' THEN 4
            ELSE 9
        END,
        S.SubjectCode
    """)
    return fetch_all(cursor)


def get_course_history(cursor):
    cursor.execute("""
    SELECT
        C.HistoryID AS 번호,
        S.SubjectCode AS 과목코드,
        C.SubjectName AS 과목명,
        C.TakenYear AS 연도,
        C.Semester AS 학기,
        CASE
            WHEN C.IsCompleted = 1 THEN N'이수'
            ELSE N'미이수'
        END AS 이수여부,
        C.AutoCategory AS 이수구분,
        C.AutoCredit AS 학점
    FROM CourseHistory C
    JOIN SubjectCatalog S
        ON C.SubjectName = S.SubjectName
    ORDER BY C.TakenYear, C.Semester, C.HistoryID
    """)
    return fetch_all(cursor)


def get_graduation_rules(cursor):
    cursor.execute("""
    SELECT
        TrackType AS 졸업유형,
        Category AS 구분,
        RequiredCredit AS 목표학점
    FROM GraduationRule
    ORDER BY
        TrackType,
        CASE
            WHEN Category = N'전체' THEN 1
            WHEN Category = N'전공' THEN 2
            WHEN Category = N'복수전공' THEN 3
            WHEN Category = N'교양' THEN 4
            WHEN Category = N'일반선택' THEN 5
            ELSE 99
        END
    """)
    return fetch_all(cursor)


def save_graduation_rule(cursor, track_type, category, required_credit):
    cursor.execute("""
    SELECT COUNT(*)
    FROM GraduationRule
    WHERE TrackType = ?
      AND Category = ?
    """, (track_type, category))

    exists = cursor.fetchone()[0]

    if exists > 0:
        cursor.execute("""
        UPDATE GraduationRule
        SET RequiredCredit = ?
        WHERE TrackType = ?
          AND Category = ?
        """, (required_credit, track_type, category))
    else:
        cursor.execute("""
        INSERT INTO GraduationRule (TrackType, Category, RequiredCredit)
        VALUES (?, ?, ?)
        """, (track_type, category, required_credit))


def save_graduation_rules(conn, track_type, total, major, liberal, double_major=None):
    cursor = conn.cursor()

    save_graduation_rule(cursor, track_type, "전체", total)
    save_graduation_rule(cursor, track_type, "전공", major)
    save_graduation_rule(cursor, track_type, "교양", liberal)
    save_graduation_rule(cursor, track_type, "일반선택", 0)

    if track_type == "복수전공":
        save_graduation_rule(
            cursor,
            track_type,
            "복수전공",
            double_major if double_major is not None else 0
        )

    conn.commit()

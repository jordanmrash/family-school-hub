"""All names, courses and scores here are invented."""

import pytest

from parsers import powerschool as ps

PROGRESS = """Grading period:  T2
Student       :  Alex R.
Course        :  Pottery 6
Period        :  2(A) 2(B)
Instructor    :  Doe, Jane

Current overall grade**:  B+

    12/01/2026  3. Grade: A Study of Bowls (Part 1)  Grade: A+    (20/20 = 100%)
    12/02/2026  Glaze pp. 10 - 12                    Grade: MISS  (12.5/25 = 50%)
    12/03/2026  Kiln Quiz                            Grade: ABS   (15/30 = 50%)
    12/04/2026  Vase                                 Grade: *     (-/20)
    12/05/2026  Warm-up                              Grade: *     (-/100)^

^ - Score is exempt from final grade
* - Assignment is not included in final grade
"""

SUMMARY = """Progress Report For Alex R. as of 12/11/2026

Summary Report

Example Middle School - M3

PERIOD 1(A) 1(B): Pottery 6 (Teachers: Doe, Jane)
  Current Grade: B+ Absences: 9 Tardies: 2

PERIOD 7(A): Choir (Teachers: Roe, Pat E)
  Current Grade: Absences: 0 Tardies: 1
"""

ATTENDANCE = """Attendance detail report for Alex R.:

Expression 1(A) 1(B):
1(A) - 08/26/2026 1st, 1(B) - 09/11/2026 ILL
Expression 2(A):
2(A) - 09/15/2026 UTC

TOTALS
2 Absences
1 Tardies
"""


def test_progress_header():
    r = ps.parse_progress(PROGRESS)
    assert (r["student"], r["course"], r["term"], r["period"], r["teacher"], r["grade"]) == (
        "Alex R.",
        "Pottery 6",
        "T2",
        "2(A) 2(B)",
        "Doe, Jane",
        "B+",
    )


def test_assignment_title_may_itself_contain_grade_and_parentheses():
    a = ps.parse_progress(PROGRESS)["assignments"][0]
    assert a == {
        "date": "2026-12-01",
        "title": "3. Grade: A Study of Bowls (Part 1)",
        "mark": "A+",
        "points": 20.0,
        "possible": 20.0,
        "exempt": False,
        "status": "graded",
    }


def test_assignment_statuses():
    assert [a["status"] for a in ps.parse_progress(PROGRESS)["assignments"]] == [
        "graded",
        "missing",
        "absent",
        "ungraded",
        "exempt",
    ]


def test_ungraded_has_no_points():
    a = ps.parse_progress(PROGRESS)["assignments"][3]
    assert (a["points"], a["possible"]) == (None, 20.0)


def test_course_without_overall_grade():
    r = ps.parse_progress(PROGRESS.replace("Current overall grade**:  B+\n", ""))
    assert r["grade"] is None and len(r["assignments"]) == 5


def test_single_space_layout_parses_the_same():
    import re

    tight = "\n".join(re.sub(r"(?<=\S) +", " ", line) for line in PROGRESS.splitlines())
    assert ps.parse_progress(tight) == ps.parse_progress(PROGRESS)


def test_unreadable_assignment_line_is_an_error_not_silently_dropped():
    with pytest.raises(ps.FormatChanged):
        ps.parse_progress(PROGRESS.replace("Grade: MISS  (12.5/25 = 50%)", "Score 12.5"))


def test_missing_header_is_an_error():
    with pytest.raises(ps.FormatChanged):
        ps.parse_progress("hello")


def test_summary():
    r = ps.parse_summary(SUMMARY)
    assert r["as_of"] == "2026-12-11"
    assert r["courses"] == [
        {
            "period": "1(A) 1(B)",
            "course": "Pottery 6",
            "teacher": "Doe, Jane",
            "grade": "B+",
            "absences": 9,
            "tardies": 2,
        },
        {"period": "7(A)", "course": "Choir", "teacher": "Roe, Pat E", "grade": None, "absences": 0, "tardies": 1},
    ]


def test_summary_with_unreadable_course_is_an_error():
    with pytest.raises(ps.FormatChanged):
        ps.parse_summary(SUMMARY.replace("Absences: 0", "Absent: 0"))


def test_attendance():
    r = ps.parse_attendance(ATTENDANCE)
    assert r["entries"] == [
        {"period": "1(A)", "date": "2026-08-26", "code": "1st"},
        {"period": "1(B)", "date": "2026-09-11", "code": "ILL"},
        {"period": "2(A)", "date": "2026-09-15", "code": "UTC"},
    ]
    assert (r["absences"], r["tardies"]) == (2, 1)

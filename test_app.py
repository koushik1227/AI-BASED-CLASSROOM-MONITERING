"""Isolated integration checks for authentication, onboarding, and attendance APIs.

Run with ``python test_app.py``. All records and generated reports stay in a
temporary directory; the configured classroom database is never opened.
"""
import os
import tempfile
import time
import unittest


_test_data = tempfile.TemporaryDirectory(
    prefix=".minor_attendance_check_", dir=os.path.dirname(__file__)
)
os.environ["CLASSROOM_DB_PATH"] = os.path.join(_test_data.name, "classroom.db")
os.environ["ADMIN_INITIAL_PASSWORD"] = "test-admin-password"
os.environ["FACULTY_INITIAL_PASSWORD"] = "test-faculty-password"

from app import app, camera_manager  # noqa: E402
from database import get_connection  # noqa: E402


class AttendanceFlowChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True)

    def test_auth_onboarding_and_live_attendance_flow(self):
        client = app.test_client()

        self.assertEqual(client.get("/api/live_status").status_code, 401)
        login = client.post("/api/auth/login", json={
            "username": "admin", "password": "test-admin-password"
        })
        self.assertEqual(login.status_code, 200, login.get_json())
        self.assertEqual(client.get("/").status_code, 200)

        # An invalid/empty enrollment must not create a student profile.
        bad_enrollment = client.post("/api/students/register_biometric", json={
            "student_id": "TEST-001", "name": "Test Student", "section": "A",
            "class_name": "CSE Test", "face_samples": []
        })
        self.assertEqual(bad_enrollment.status_code, 400)
        conn = get_connection()
        self.assertIsNone(conn.execute(
            "SELECT student_id FROM students WHERE student_id = 'TEST-001'"
        ).fetchone())
        conn.execute("""
            INSERT INTO students (student_id, name, department, section, class_name)
            VALUES ('TEST-001', 'Test Student', 'CSE', 'A', 'CSE Test')
        """)
        conn.commit()
        conn.close()

        # Prototype frames are deliberately prohibited from marking attendance.
        blocked = client.post("/api/sessions/start", json={
            "class_name": "CSE Test", "section": "A"
        })
        self.assertEqual(blocked.status_code, 409)

        self.assertEqual(client.post("/api/camera/mode", json={
            "mode": "browser"
        }).status_code, 200)
        started = client.post("/api/sessions/start", json={
            "class_name": "CSE Test", "section": "A", "subject": "Verification",
            "min_duration_req_mins": 1
        })
        self.assertEqual(started.status_code, 200, started.get_json())
        session_id = started.get_json()["session"]["session_id"]

        status = client.get("/api/live_status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.get_json()["total_registered"], 1)
        self.assertEqual(status.get_json()["students"][0]["student_id"], "TEST-001")

        # Presence only accrues for a confirmed identity in the session roster.
        camera_manager._record_observation_and_presence(
            session_id, 1, "TEST-001", 0.9, "FACE_VISIBLE_FORWARD"
        )
        time.sleep(0.15)
        camera_manager._record_observation_and_presence(
            session_id, 1, "TEST-001", 0.9, "FACE_VISIBLE_FORWARD"
        )
        conn = get_connection()
        duration = conn.execute(
            "SELECT verified_duration_secs FROM attendance WHERE session_id = ? AND student_id = ?",
            (session_id, "TEST-001")
        ).fetchone()[0]
        conn.close()
        self.assertGreater(duration, 0)
        self.assertLess(duration, 1.0)

        stopped = client.post("/api/sessions/stop")
        self.assertEqual(stopped.status_code, 200, stopped.get_json())
        report = client.get(f"/reports/download_pdf/{session_id}")
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.mimetype, "application/pdf")

    def test_student_and_session_delete_options(self):
        client = app.test_client()

        # 1. Unauthenticated or Faculty access checks
        faculty_login = client.post("/api/auth/login", json={
            "username": "faculty", "password": "test-faculty-password"
        })
        self.assertEqual(faculty_login.status_code, 200)
        # Faculty forbidden from student delete
        fac_del_st = client.post("/api/students/delete", json={"student_id": "TEST-001"})
        self.assertEqual(fac_del_st.status_code, 403)
        # Faculty forbidden from session delete
        fac_del_sesh = client.post("/api/sessions/delete", json={"session_id": "NON-EXISTENT"})
        self.assertEqual(fac_del_sesh.status_code, 403)

        # 2. Login as Admin
        admin_login = client.post("/api/auth/login", json={
            "username": "admin", "password": "test-admin-password"
        })
        self.assertEqual(admin_login.status_code, 200)

        # 3. Test Student Delete Options (biometrics_only, archive, reactivate, permanent)
        conn = get_connection()
        conn.execute("""
            INSERT OR REPLACE INTO students (student_id, name, department, section, class_name, status, is_biometric_enrolled)
            VALUES ('TEST-DEL-01', 'Delete Test Student', 'CSE', 'A', 'CSE Test', 'ACTIVE', 1)
        """)
        conn.execute("""
            INSERT INTO face_encodings (student_id, encoding_json, model_version)
            VALUES ('TEST-DEL-01', '[0.1, 0.2]', 'sface_2021dec')
        """)
        conn.commit()
        conn.close()

        # Mode: biometrics_only
        res_bio = client.post("/api/students/delete", json={
            "student_id": "TEST-DEL-01",
            "mode": "biometrics_only"
        })
        self.assertEqual(res_bio.status_code, 200)
        conn = get_connection()
        st_row = conn.execute("SELECT status, is_biometric_enrolled FROM students WHERE student_id = 'TEST-DEL-01'").fetchone()
        self.assertEqual(st_row['status'], 'ACTIVE')
        self.assertEqual(st_row['is_biometric_enrolled'], 0)
        bio_count = conn.execute("SELECT COUNT(*) FROM face_encodings WHERE student_id = 'TEST-DEL-01'").fetchone()[0]
        self.assertEqual(bio_count, 0)

        # Mode: archive
        res_arch = client.post("/api/students/delete", json={
            "student_id": "TEST-DEL-01",
            "mode": "archive"
        })
        self.assertEqual(res_arch.status_code, 200)
        st_row = conn.execute("SELECT status FROM students WHERE student_id = 'TEST-DEL-01'").fetchone()
        self.assertEqual(st_row['status'], 'INACTIVE')

        # Reactivate
        res_react = client.post("/api/students/reactivate", json={
            "student_id": "TEST-DEL-01"
        })
        self.assertEqual(res_react.status_code, 200)
        st_row = conn.execute("SELECT status FROM students WHERE student_id = 'TEST-DEL-01'").fetchone()
        self.assertEqual(st_row['status'], 'ACTIVE')

        # Mode: permanent
        res_perm = client.post("/api/students/delete", json={
            "student_id": "TEST-DEL-01",
            "mode": "permanent"
        })
        self.assertEqual(res_perm.status_code, 200)
        st_row = conn.execute("SELECT * FROM students WHERE student_id = 'TEST-DEL-01'").fetchone()
        self.assertIsNone(st_row)
        conn.close()

        # 4. Test Session Delete Options (single session and bulk)
        conn = get_connection()
        conn.execute("""
            INSERT INTO sessions (session_id, faculty_name, subject, slot_number, department, class_name, section, date, status)
            VALUES ('SESH-TEST-DEL-1', 'Dr. Test', 'Algorithms', 'Slot 1', 'CSE', 'CSE Test', 'A', '2026-11-16', 'COMPLETED'),
                   ('SESH-TEST-DEL-2', 'Dr. Test', 'Database', 'Slot 2', 'CSE', 'CSE Test', 'A', '2026-11-16', 'COMPLETED')
        """)
        conn.execute("""
            INSERT INTO attendance (session_id, student_id, status)
            VALUES ('SESH-TEST-DEL-1', 'TEST-001', 'Present'),
                   ('SESH-TEST-DEL-2', 'TEST-001', 'Present')
        """)
        conn.commit()
        conn.close()

        # Delete single session
        del_single = client.post("/api/sessions/delete", json={"session_id": "SESH-TEST-DEL-1"})
        self.assertEqual(del_single.status_code, 200)
        conn = get_connection()
        s1 = conn.execute("SELECT * FROM sessions WHERE session_id = 'SESH-TEST-DEL-1'").fetchone()
        self.assertIsNone(s1)
        att1 = conn.execute("SELECT * FROM attendance WHERE session_id = 'SESH-TEST-DEL-1'").fetchall()
        self.assertEqual(len(att1), 0)

        # Bulk delete completed sessions
        del_bulk = client.post("/api/sessions/delete_bulk", json={"scope": "completed"})
        self.assertEqual(del_bulk.status_code, 200)
        s2 = conn.execute("SELECT * FROM sessions WHERE session_id = 'SESH-TEST-DEL-2'").fetchone()
        self.assertIsNone(s2)
        conn.close()


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        _test_data.cleanup()

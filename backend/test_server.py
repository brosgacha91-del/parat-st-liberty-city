import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from http.cookiejar import CookieJar
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from unittest.mock import patch

from backend import server


class AccountApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path_patch = patch.object(
            server,
            "DATABASE_PATH",
            Path(self.temporary_directory.name) / "test.sqlite3",
        )
        self.database_path_patch.start()
        server.initialize_database()
        self.http_server = ThreadingHTTPServer(
            ("127.0.0.1", 0), server.FindAJobHandler
        )
        self.server_thread = threading.Thread(
            target=self.http_server.serve_forever, daemon=True
        )
        self.server_thread.start()
        self.base_url = "http://127.0.0.1:{}".format(
            self.http_server.server_port
        )
        self.opener = self.new_opener()

    def tearDown(self):
        self.http_server.shutdown()
        self.http_server.server_close()
        self.server_thread.join()
        self.database_path_patch.stop()
        self.temporary_directory.cleanup()

    def new_opener(self):
        return build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, opener, path, payload=None, method=None):
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            response = opener.open(request, timeout=5)
        except HTTPError as error:
            response = error
        try:
            return response.code, json.loads(response.read().decode("utf-8"))
        finally:
            response.close()

    def request_status(self, path, method="GET"):
        request = Request(self.base_url + path, method=method)
        try:
            response = self.opener.open(request, timeout=5)
        except HTTPError as error:
            try:
                return error.code
            finally:
                error.close()
        try:
            return response.code
        finally:
            response.close()

    def register(self, opener, email, role, company_name=""):
        return self.request(
            opener,
            "/api/auth/register",
            {
                "name": "Тестовый пользователь",
                "email": email,
                "password": "secure-pass-123",
                "role": role,
                "companyName": company_name,
            },
            "POST",
        )

    def complete_resume(self, opener):
        return self.request(
            opener,
            "/api/profile",
            {
                "name": "Соискатель",
                "profession": "Тестировщик",
                "city": "Алматы",
                "email": "seeker@example.com",
                "experience": "",
                "skills": "Тестирование",
                "about": "Ищу работу в тестировании.",
            },
            "PUT",
        )

    def test_authentication_and_role_specific_permissions(self):
        status, anonymous_state = self.request(self.opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertIsNone(anonymous_state["user"])
        status, _ = self.request(
            self.opener, "/api/applications", {"jobId": "job1"}, "POST"
        )
        self.assertEqual(status, 401)

        status, seeker_response = self.register(
            self.opener, "seeker@example.com", "seeker"
        )
        self.assertEqual(status, 201)
        seeker_id = seeker_response["user"]["id"]
        self.assertEqual(seeker_response["user"]["role"], "seeker")
        status, _ = self.request(
            self.opener,
            "/api/jobs",
            {
                "title": "Вакансия",
                "company": "Подмена",
                "city": "Алматы",
                "category": "IT",
                "salary": 200000,
                "email": "jobs@example.com",
                "description": "Описание вакансии.",
            },
            "POST",
        )
        self.assertEqual(status, 403)

        status, _ = self.request(
            self.opener, "/api/applications", {"jobId": "job1"}, "POST"
        )
        self.assertEqual(status, 409)
        self.complete_resume(self.opener)
        with server.database() as connection:
            connection.execute(
                """
                INSERT INTO jobs
                    (id, title, company, city, category, salary, email,
                     description, date, created_by)
                VALUES
                    ('owned-job', 'Моя вакансия', 'Тест', 'Алматы', 'IT',
                     200000, 'jobs@example.com', 'Проверка владельца',
                     'Сегодня', ?)
                """,
                (seeker_id,),
            )
        status, _ = self.request(
            self.opener,
            "/api/applications",
            {"jobId": "owned-job"},
            "POST",
        )
        self.assertEqual(status, 403)
        status, _ = self.request(
            self.opener, "/api/applications", {"jobId": "job1"}, "POST"
        )
        self.assertEqual(status, 201)

        employer_opener = self.new_opener()
        status, employer_response = self.register(
            employer_opener, "employer@example.com", "employer", "Тест Компания"
        )
        self.assertEqual(status, 201)
        self.assertEqual(employer_response["user"]["role"], "employer")
        status, employer_state = self.request(
            employer_opener, "/api/bootstrap"
        )
        self.assertEqual(status, 200)
        self.assertIsNone(employer_state["profile"])
        self.assertEqual(len(employer_state["workers"]), 4)
        self.assertTrue(
            any(worker["name"] == "Соискатель" for worker in employer_state["workers"])
        )
        self.assertEqual(employer_state["applications"], [])

        status, job_response = self.request(
            employer_opener,
            "/api/jobs",
            {
                "title": "Новая вакансия",
                "company": "Чужая компания",
                "city": "Астана",
                "category": "IT",
                "salary": 300000,
                "email": "jobs@example.com",
                "description": "Описание для проверки.",
            },
            "POST",
        )
        self.assertEqual(status, 201)
        self.assertEqual(job_response["job"]["company"], "Тест Компания")
        self.assertTrue(job_response["job"]["isMine"])
        status, _ = self.request(
            employer_opener,
            "/api/applications",
            {"jobId": job_response["job"]["id"]},
            "POST",
        )
        self.assertEqual(status, 403)
        status, _ = self.request(
            employer_opener,
            "/api/profile",
            {"name": "Работодатель"},
            "PUT",
        )
        self.assertEqual(status, 403)

    def test_api_rejects_malformed_email_addresses(self):
        invalid_addresses = (
            "name@@example.com",
            "name@example..com",
            "name@-example.com",
            ".name@example.com",
            "name..part@example.com",
            "first last@example.com",
            "name@example.com\nBcc: other@example.com",
            "name@localhost",
        )
        for email in invalid_addresses:
            with self.subTest(email=email):
                status, _ = self.register(self.new_opener(), email, "seeker")
                self.assertEqual(status, 400)

    def test_static_server_only_exposes_frontend_assets(self):
        self.assertEqual(self.request_status("/frontend/"), 200)
        self.assertEqual(self.request_status("/script/script.js"), 200)

        private_paths = (
            ("/backend/find_a_job.sqlite3", "GET"),
            ("/backend/find_a_job.sqlite3", "HEAD"),
            ("/backend/server.py", "GET"),
            ("/README.md", "GET"),
            ("/frontend/../backend/server.py", "GET"),
            ("/frontend/%2e%2e/backend/server.py", "GET"),
        )
        for path, method in private_paths:
            with self.subTest(path=path, method=method):
                self.assertEqual(self.request_status(path, method), 404)

    def test_duplicate_email_login_and_logout(self):
        status, _ = self.register(self.opener, "login@example.com", "seeker")
        self.assertEqual(status, 201)
        duplicate_opener = self.new_opener()
        status, _ = self.register(
            duplicate_opener, "LOGIN@example.com", "employer", "Компания"
        )
        self.assertEqual(status, 409)

        status, _ = self.request(
            duplicate_opener,
            "/api/auth/login",
            {"email": "login@example.com", "password": "wrong-password"},
            "POST",
        )
        self.assertEqual(status, 401)
        status, login_response = self.request(
            duplicate_opener,
            "/api/auth/login",
            {"email": "login@example.com", "password": "secure-pass-123"},
            "POST",
        )
        self.assertEqual(status, 200)
        self.assertEqual(login_response["user"]["role"], "seeker")

        status, _ = self.request(
            duplicate_opener, "/api/auth/logout", {}, "POST"
        )
        self.assertEqual(status, 200)
        status, state = self.request(duplicate_opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertIsNone(state["user"])

    def test_employer_applicants_are_limited_to_owned_jobs_and_include_job(self):
        seeker_opener = self.new_opener()
        status, _ = self.register(seeker_opener, "applicant@example.com", "seeker")
        self.assertEqual(status, 201)
        self.complete_resume(seeker_opener)

        first_employer = self.new_opener()
        self.register(first_employer, "first-employer@example.com", "employer", "Первая компания")
        own_job_ids = []
        for title in ("Дизайнер", "Разработчик"):
            status, response = self.request(
                first_employer,
                "/api/jobs",
                {
                    "title": title,
                    "company": "Подмена",
                    "city": "Алматы",
                    "category": "IT",
                    "salary": 200000,
                    "email": "jobs@example.com",
                    "description": "Описание вакансии.",
                },
                "POST",
            )
            self.assertEqual(status, 201)
            own_job_ids.append(response["job"]["id"])

        second_employer = self.new_opener()
        self.register(second_employer, "second-employer@example.com", "employer", "Вторая компания")
        status, other_job = self.request(
            second_employer,
            "/api/jobs",
            {
                "title": "Другая вакансия",
                "company": "Подмена",
                "city": "Астана",
                "category": "Дизайн",
                "salary": 220000,
                "email": "jobs@example.com",
                "description": "Описание другой вакансии.",
            },
            "POST",
        )
        self.assertEqual(status, 201)

        for job_id in (own_job_ids[1], other_job["job"]["id"]):
            status, _ = self.request(
                seeker_opener, "/api/applications", {"jobId": job_id}, "POST"
            )
            self.assertEqual(status, 201)

        status, first_state = self.request(first_employer, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertEqual(len(first_state["jobApplicants"]), 1)
        self.assertEqual(first_state["jobApplicants"][0]["jobId"], own_job_ids[1])
        self.assertEqual(first_state["jobApplicants"][0]["jobTitle"], "Разработчик")
        self.assertEqual(first_state["jobApplicants"][0]["name"], "Соискатель")

        status, second_state = self.request(second_employer, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertEqual(len(second_state["jobApplicants"]), 1)
        self.assertEqual(second_state["jobApplicants"][0]["jobId"], other_job["job"]["id"])

    def test_employer_can_send_and_update_interview_invitation(self):
        seeker_opener = self.new_opener()
        status, _ = self.register(seeker_opener, "interview-seeker@example.com", "seeker")
        self.assertEqual(status, 201)
        self.complete_resume(seeker_opener)

        employer_opener = self.new_opener()
        status, _ = self.register(
            employer_opener, "interview-employer@example.com", "employer", "Компания"
        )
        self.assertEqual(status, 201)
        status, job_response = self.request(
            employer_opener,
            "/api/jobs",
            {
                "title": "Frontend-разработчик",
                "company": "Подмена",
                "city": "Алматы",
                "category": "IT",
                "salary": 300000,
                "email": "jobs@example.com",
                "description": "Описание вакансии.",
            },
            "POST",
        )
        self.assertEqual(status, 201)
        job_id = job_response["job"]["id"]
        status, _ = self.request(
            seeker_opener, "/api/applications", {"jobId": job_id}, "POST"
        )
        self.assertEqual(status, 201)

        scheduled_at = (
            datetime.now() + timedelta(days=1)
        ).replace(second=0, microsecond=0).isoformat(timespec="minutes")
        seeker_state_status, seeker_state = self.request(
            seeker_opener, "/api/bootstrap"
        )
        self.assertEqual(seeker_state_status, 200)
        invitation_payload = {
            "jobId": job_id,
            "candidateId": seeker_state["user"]["id"],
            "mode": "in_person",
            "scheduledAt": scheduled_at,
            "location": "Офис, улица Абая, 10",
            "meetingUrl": "",
            "message": "Возьмите с собой портфолио.",
        }

        status, response = self.request(
            employer_opener, "/api/interviews", invitation_payload, "POST"
        )
        self.assertEqual(status, 201)
        invitation_id = response["interview"]["id"]

        status, seeker_state = self.request(seeker_opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertEqual(len(seeker_state["interviews"]), 1)
        self.assertEqual(seeker_state["interviews"][0]["jobTitle"], "Frontend-разработчик")
        self.assertEqual(seeker_state["interviews"][0]["location"], "Офис, улица Абая, 10")
        self.assertEqual(seeker_state["interviews"][0]["message"], "Возьмите с собой портфолио.")

        employer_state_status, employer_state = self.request(
            employer_opener, "/api/bootstrap"
        )
        self.assertEqual(employer_state_status, 200)
        applicant = employer_state["jobApplicants"][0]
        self.assertEqual(applicant["interviewId"], invitation_id)
        self.assertEqual(applicant["interviewMode"], "in_person")

        invalid_zoom_payload = dict(
            invitation_payload,
            mode="online",
            location="",
            meetingUrl="https://example.com/meeting",
        )
        status, _ = self.request(
            employer_opener, "/api/interviews", invalid_zoom_payload, "POST"
        )
        self.assertEqual(status, 400)

        zoom_scheduled_at = (
            datetime.now() + timedelta(days=2)
        ).replace(second=0, microsecond=0).isoformat(timespec="minutes")
        zoom_payload = dict(
            invitation_payload,
            mode="online",
            scheduledAt=zoom_scheduled_at,
            location="",
            meetingUrl="https://us02web.zoom.us/j/123456789",
        )
        status, updated_response = self.request(
            employer_opener, "/api/interviews", zoom_payload, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(updated_response["interview"]["id"], invitation_id)

        status, seeker_state = self.request(seeker_opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertEqual(len(seeker_state["interviews"]), 1)
        self.assertEqual(seeker_state["interviews"][0]["mode"], "online")
        self.assertEqual(
            seeker_state["interviews"][0]["meetingUrl"],
            "https://us02web.zoom.us/j/123456789",
        )

    def test_contract_job_terms_are_saved_and_validated(self):
        employer_opener = self.new_opener()
        status, _ = self.register(
            employer_opener, "contract-employer@example.com", "employer", "Компания"
        )
        self.assertEqual(status, 201)
        contract = {
            "title": "Проектный дизайнер",
            "company": "Подмена",
            "city": "Алматы",
            "category": "Дизайн",
            "salary": 350000,
            "email": "jobs@example.com",
            "description": "Работа над временным проектом.",
            "employmentType": "contract",
            "contractDurationMonths": 6,
            "contractRenewable": True,
            "employerTerms": "Оплата ежемесячно, удалённая работа.",
            "workerTerms": "Сдать макеты до конца месяца.",
        }
        status, response = self.request(
            employer_opener, "/api/jobs", contract, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(response["job"]["employmentType"], "contract")
        self.assertEqual(response["job"]["contractDurationMonths"], 6)
        self.assertTrue(response["job"]["contractRenewable"])
        self.assertEqual(response["job"]["employerTerms"], contract["employerTerms"])
        self.assertEqual(response["job"]["workerTerms"], contract["workerTerms"])

        status, state = self.request(employer_opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        saved_job = next(
            job for job in state["jobs"] if job["id"] == response["job"]["id"]
        )
        self.assertEqual(saved_job["employmentType"], "contract")
        self.assertEqual(saved_job["contractDurationMonths"], 6)
        self.assertTrue(saved_job["contractRenewable"])
        self.assertEqual(saved_job["employerTerms"], contract["employerTerms"])

        invalid_contract = dict(contract, contractDurationMonths=0)
        status, _ = self.request(
            employer_opener, "/api/jobs", invalid_contract, "POST"
        )
        self.assertEqual(status, 400)
        missing_terms = dict(contract, workerTerms="")
        status, _ = self.request(
            employer_opener, "/api/jobs", missing_terms, "POST"
        )
        self.assertEqual(status, 400)

        permanent = dict(contract, title="Постоянный дизайнер", employmentType="permanent")
        status, response = self.request(
            employer_opener, "/api/jobs", permanent, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(response["job"]["employmentType"], "permanent")
        self.assertEqual(response["job"]["contractDurationMonths"], 0)
        self.assertFalse(response["job"]["contractRenewable"])

    def test_existing_jobs_migrate_to_permanent_employment(self):
        legacy_path = Path(self.temporary_directory.name) / "legacy.sqlite3"
        with patch.object(server, "DATABASE_PATH", legacy_path):
            with server.database() as connection:
                connection.execute(
                    """
                    CREATE TABLE jobs (
                        id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        company TEXT NOT NULL,
                        city TEXT NOT NULL,
                        category TEXT NOT NULL,
                        salary INTEGER NOT NULL,
                        email TEXT NOT NULL,
                        description TEXT NOT NULL,
                        date TEXT NOT NULL,
                        sort_order INTEGER NOT NULL DEFAULT 0,
                        created_by TEXT,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO jobs
                        (id, title, company, city, category, salary, email,
                         description, date)
                    VALUES ('legacy-job', 'Старая вакансия', 'Компания',
                            'Алматы', 'IT', 200000, 'jobs@example.com',
                            'Старая запись', 'Вчера')
                    """
                )

            server.initialize_database()
            with server.database() as connection:
                row = connection.execute(
                    """
                    SELECT title, employment_type, contract_duration_months,
                           employer_terms, worker_terms, contract_renewable
                    FROM jobs WHERE id = 'legacy-job'
                    """
                ).fetchone()
        self.assertEqual(row["title"], "Старая вакансия")
        self.assertEqual(row["employment_type"], "permanent")
        self.assertEqual(row["contract_duration_months"], 0)
        self.assertEqual(row["employer_terms"], "")
        self.assertEqual(row["worker_terms"], "")
        self.assertEqual(row["contract_renewable"], 0)

    def test_shared_blacklist_is_readable_but_admin_managed(self):
        regular_opener = self.new_opener()
        status, response = self.register(
            regular_opener, "blacklist-user@example.com", "seeker"
        )
        self.assertEqual(status, 201)
        regular_user_id = response["user"]["id"]
        status, _ = self.request(
            regular_opener,
            "/api/blacklist",
            {
                "targetType": "company",
                "targetName": "Ненадёжная компания",
                "reason": "Недопустимая попытка обычного пользователя.",
            },
            "POST",
        )
        self.assertEqual(status, 403)

        status, _ = self.register(
            self.new_opener(), "bad-admin@example.com", "admin"
        )
        self.assertEqual(status, 400)

        admin_opener = self.new_opener()
        status, admin_response = self.register(
            admin_opener, "blacklist-admin@example.com", "employer", "Администратор"
        )
        self.assertEqual(status, 201)
        with server.database() as connection:
            connection.execute(
                "UPDATE users SET role = 'admin' WHERE id = ?",
                (admin_response["user"]["id"],),
            )

        entry_payload = {
            "targetType": "worker",
            "targetName": "Нарушитель условий",
            "reason": "Подтверждённое нарушение договорённостей.",
        }
        status, response = self.request(
            admin_opener, "/api/blacklist", entry_payload, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(len(response["blacklist"]), 1)
        entry_id = response["blacklist"][0]["id"]

        status, regular_state = self.request(regular_opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertEqual(regular_state["blacklist"][0]["targetType"], "worker")
        self.assertEqual(
            regular_state["blacklist"][0]["reason"], entry_payload["reason"]
        )
        status, _ = self.request(
            regular_opener, "/api/blacklist/" + entry_id, method="DELETE"
        )
        self.assertEqual(status, 403)

        status, response = self.request(
            admin_opener, "/api/blacklist/" + entry_id, method="DELETE"
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["blacklist"], [])
        status, _ = self.request(
            admin_opener, "/api/blacklist", dict(entry_payload, targetType="other"), "POST"
        )
        self.assertEqual(status, 400)

    def test_first_seeker_receives_legacy_account_data(self):
        with server.database() as connection:
            connection.execute(
                "INSERT INTO applications (user_id, job_id, date) VALUES (?, ?, ?)",
                (server.LOCAL_USER_ID, "job1", "01.01.2026"),
            )
            connection.execute(
                "INSERT INTO favorites (user_id, job_id) VALUES (?, ?)",
                (server.LOCAL_USER_ID, "job1"),
            )
            connection.execute(
                """
                UPDATE users
                SET profession = ?, city = ?, experience = ?, skills = ?, about = ?
                WHERE id = ?
                """,
                (
                    "Старый профиль",
                    "Алматы",
                    "1 год",
                    "Тестирование",
                    "Ищу работу.",
                    server.LOCAL_USER_ID,
                ),
            )

        status, response = self.register(
            self.opener, "legacy-seeker@example.com", "seeker"
        )
        self.assertEqual(status, 201)
        status, state = self.request(self.opener, "/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertEqual(state["profile"]["profession"], "Старый профиль")
        self.assertEqual(state["applications"], [{"jobId": "job1", "date": "01.01.2026"}])
        self.assertEqual(state["favorites"], ["job1"])
        self.assertEqual(
            response["user"]["role"], "seeker"
        )


if __name__ == "__main__":
    unittest.main()

import base64
import hashlib
import hmac
import json
import logging
import secrets
import socket
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from http.cookies import CookieError, SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = Path(__file__).with_name("find_a_job.sqlite3")
LOCAL_USER_ID = "local-user"
MAX_REQUEST_SIZE = 64 * 1024
SESSION_COOKIE_NAME = "find_a_job_session"
SESSION_MAX_AGE = 60 * 60 * 24 * 14
PASSWORD_ITERATIONS = 310_000
ALLOWED_ROLES = {"seeker", "employer"}
ALLOWED_CATEGORIES = {"IT", "Дизайн", "Маркетинг", "Продажи", "Сервис"}

DEMO_USER = {
    "name": "Алия Садыкова",
    "profession": "Графический дизайнер",
    "city": "Астана",
    "email": "aliya@example.com",
    "experience": "Учебное портфолио",
    "skills": "Figma, Photoshop",
    "about": "Демо-профиль для проверки сохранения резюме в базе данных.",
}

STARTER_JOBS = [
    {
        "id": "job1",
        "title": "Junior frontend-разработчик",
        "company": "Bright Studio",
        "city": "Алматы",
        "category": "IT",
        "salary": 280000,
        "email": "hello@bright.example",
        "description": "Создавать сайты вместе с командой. Подойдёт начинающему специалисту.",
        "date": "Сегодня",
        "sort_order": 100,
        "created_by": None,
    },
    {
        "id": "job2",
        "title": "Помощник графического дизайнера",
        "company": "Forma Creative",
        "city": "Астана",
        "category": "Дизайн",
        "salary": 240000,
        "email": "team@forma.example",
        "description": "Готовить макеты для соцсетей. Нужно базовое знание Figma.",
        "date": "Вчера",
        "sort_order": 200,
        "created_by": None,
    },
    {
        "id": "job3",
        "title": "Младший специалист по маркетингу",
        "company": "Qadam Market",
        "city": "Алматы",
        "category": "Маркетинг",
        "salary": 260000,
        "email": "career@qadam.example",
        "description": "Помогать с публикациями и продвижением. Опыт не обязателен.",
        "date": "2 дня назад",
        "sort_order": 300,
        "created_by": None,
    },
    {
        "id": "job4",
        "title": "Менеджер по работе с клиентами",
        "company": "Orta Services",
        "city": "Шымкент",
        "category": "Сервис",
        "salary": 220000,
        "email": "hr@orta.example",
        "description": "Отвечать на вопросы клиентов. Обучение и удобный график.",
        "date": "3 дня назад",
        "sort_order": 400,
        "created_by": None,
    },
    {
        "id": "job5",
        "title": "Стажёр по тестированию сайтов",
        "company": "Pixel Lab",
        "city": "Удалённо",
        "category": "IT",
        "salary": 200000,
        "email": "jobs@pixel.example",
        "description": "Проверять сайты и сообщать команде об ошибках. Опыт не нужен.",
        "date": "4 дня назад",
        "sort_order": 500,
        "created_by": None,
    },
    {
        "id": "job6",
        "title": "Ассистент отдела продаж",
        "company": "Alma Trade",
        "city": "Алматы",
        "category": "Продажи",
        "salary": 250000,
        "email": "work@alma.example",
        "description": "Помогать команде отвечать клиентам и готовить предложения.",
        "date": "5 дней назад",
        "sort_order": 600,
        "created_by": None,
    },
]

STARTER_WORKERS = [
    {
        "id": "worker1",
        "name": "Данияр Касымов",
        "profession": "Frontend-разработчик",
        "city": "Алматы",
        "experience": "Учебные проекты",
        "skills": "HTML, CSS, JavaScript",
        "email": "daniyar@example.com",
    },
    {
        "id": "worker2",
        "name": "Мирас Омаров",
        "profession": "Помощник маркетолога",
        "city": "Алматы",
        "experience": "Стажировка",
        "skills": "Социальные сети, тексты",
        "email": "miras@example.com",
    },
    {
        "id": "worker3",
        "name": "Жанель Ибраева",
        "profession": "Специалист поддержки",
        "city": "Шымкент",
        "experience": "1 год",
        "skills": "Общение, CRM",
        "email": "zhanel@example.com",
    },
]


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class LocalhostHTTPServer(ThreadingHTTPServer):
    address_family = socket.AF_INET6

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


@contextmanager
def database():
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    with database() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                profession TEXT NOT NULL,
                city TEXT NOT NULL,
                email TEXT NOT NULL,
                experience TEXT NOT NULL,
                skills TEXT NOT NULL,
                about TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'seeker',
                login_email TEXT,
                password_hash TEXT,
                company_name TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                city TEXT NOT NULL,
                category TEXT NOT NULL,
                salary INTEGER NOT NULL CHECK (salary >= 1000),
                email TEXT NOT NULL,
                description TEXT NOT NULL,
                date TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
                employment_type TEXT NOT NULL DEFAULT 'permanent',
                contract_duration_months INTEGER NOT NULL DEFAULT 0,
                employer_terms TEXT NOT NULL DEFAULT '',
                worker_terms TEXT NOT NULL DEFAULT '',
                contract_renewable INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now'))
            );
            CREATE TABLE IF NOT EXISTS workers (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                profession TEXT NOT NULL,
                city TEXT NOT NULL,
                experience TEXT NOT NULL,
                skills TEXT NOT NULL,
                email TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS applications (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                date TEXT NOT NULL,
                PRIMARY KEY (user_id, job_id)
            );
            CREATE TABLE IF NOT EXISTS interviews (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                employer_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                seeker_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                mode TEXT NOT NULL CHECK (mode IN ('in_person', 'online')),
                scheduled_at TEXT NOT NULL,
                location TEXT NOT NULL DEFAULT '',
                meeting_url TEXT NOT NULL DEFAULT '',
                message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (job_id, seeker_id)
            );
            CREATE TABLE IF NOT EXISTS favorites (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                PRIMARY KEY (user_id, job_id)
            );
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS blacklist_entries (
                id TEXT PRIMARY KEY,
                target_type TEXT NOT NULL CHECK (target_type IN ('company', 'worker')),
                target_name TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_by TEXT NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (target_type, target_name COLLATE NOCASE)
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
            """
        )
        job_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(jobs)")
        }
        for column, definition in (
            ("employment_type", "TEXT NOT NULL DEFAULT 'permanent'"),
            ("contract_duration_months", "INTEGER NOT NULL DEFAULT 0"),
            ("employer_terms", "TEXT NOT NULL DEFAULT ''"),
            ("worker_terms", "TEXT NOT NULL DEFAULT ''"),
            ("contract_renewable", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if column not in job_columns:
                connection.execute(f"ALTER TABLE jobs ADD COLUMN {column} {definition}")
        user_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(users)")
        }
        for column, definition in (
            ("role", "TEXT NOT NULL DEFAULT 'seeker'"),
            ("login_email", "TEXT"),
            ("password_hash", "TEXT"),
            ("company_name", "TEXT NOT NULL DEFAULT ''"),
        ):
            if column not in user_columns:
                connection.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_users_login_email
            ON users(login_email COLLATE NOCASE)
            WHERE login_email IS NOT NULL AND id <> 'local-user'
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO users
                (id, name, profession, city, email, experience, skills, about)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                LOCAL_USER_ID,
                DEMO_USER["name"],
                DEMO_USER["profession"],
                DEMO_USER["city"],
                DEMO_USER["email"],
                DEMO_USER["experience"],
                DEMO_USER["skills"],
                DEMO_USER["about"],
            ),
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO jobs
                (id, title, company, city, category, salary, email, description,
                 date, sort_order, created_by)
            VALUES
                (:id, :title, :company, :city, :category, :salary, :email,
                 :description, :date, :sort_order, :created_by)
            """,
            STARTER_JOBS,
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO workers
                (id, name, profession, city, experience, skills, email)
            VALUES
                (:id, :name, :profession, :city, :experience, :skills, :email)
            """,
            STARTER_WORKERS,
        )
        connection.execute(
            "UPDATE jobs SET created_by = NULL WHERE id = 'job2' AND created_by = ?",
            (LOCAL_USER_ID,),
        )


def get_jobs(connection, user_id):
    rows = connection.execute(
        """
        SELECT id, title, company, city, category, salary, email, description, date,
               employment_type AS employmentType,
               contract_duration_months AS contractDurationMonths,
               employer_terms AS employerTerms, worker_terms AS workerTerms,
               contract_renewable AS contractRenewable, created_by
        FROM jobs
        ORDER BY sort_order ASC, created_at DESC, rowid ASC
        """
    )
    jobs = []
    for row in rows:
        job = dict(row)
        job["contractRenewable"] = bool(job["contractRenewable"])
        job["isMine"] = job.pop("created_by") == user_id
        jobs.append(job)
    return jobs


def get_blacklist(connection):
    rows = connection.execute(
        """
        SELECT id, target_type AS targetType, target_name AS targetName,
               reason, created_at AS createdAt
        FROM blacklist_entries
        ORDER BY created_at DESC, rowid DESC
        """
    )
    return [dict(row) for row in rows]


def get_profile(connection, user_id):
    row = connection.execute(
        """
        SELECT name, profession, city, email, experience, skills, about
        FROM users WHERE id = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_workers(connection):
    starter_workers = connection.execute(
        """
        SELECT name, profession, city, experience, skills, email
        FROM workers ORDER BY rowid
        """
    )
    registered_workers = connection.execute(
        """
        SELECT id, name, profession, city, experience, skills, email
        FROM users
        WHERE id <> ? AND role = 'seeker' AND profession <> ''
        ORDER BY created_at DESC
        """,
        (LOCAL_USER_ID,),
    )
    workers = [dict(row) for row in starter_workers]
    workers.extend(dict(row) for row in registered_workers)
    return workers


def get_job_applicants(connection, employer_id):
    rows = connection.execute(
        """
        SELECT users.id AS candidateId,
               applications.job_id AS jobId,
               applications.date AS applicationDate,
               jobs.title AS jobTitle,
               jobs.city AS jobCity,
               jobs.category AS jobCategory,
               interviews.id AS interviewId,
               interviews.mode AS interviewMode,
               interviews.scheduled_at AS interviewScheduledAt,
               interviews.location AS interviewLocation,
               interviews.meeting_url AS interviewMeetingUrl,
               interviews.message AS interviewMessage,
               users.name,
               users.profession,
               users.city,
               users.experience,
               users.skills,
               users.email
        FROM applications
        JOIN jobs ON jobs.id = applications.job_id
        JOIN users ON users.id = applications.user_id
        LEFT JOIN interviews
            ON interviews.job_id = jobs.id AND interviews.seeker_id = users.id
        WHERE jobs.created_by = ? AND users.role = 'seeker'
        ORDER BY jobs.created_at DESC, applications.rowid DESC
        """,
        (employer_id,),
    )
    return [dict(row) for row in rows]


def get_interviews(connection, seeker_id):
    rows = connection.execute(
        """
        SELECT interviews.id,
               interviews.job_id AS jobId,
               interviews.mode,
               interviews.scheduled_at AS scheduledAt,
               interviews.location,
               interviews.meeting_url AS meetingUrl,
               interviews.message,
               jobs.title AS jobTitle,
               jobs.company AS companyName,
               jobs.city AS jobCity,
               jobs.category AS jobCategory,
               employers.company_name AS employerCompanyName
        FROM interviews
        JOIN jobs ON jobs.id = interviews.job_id
        JOIN users AS employers ON employers.id = interviews.employer_id
        WHERE interviews.seeker_id = ?
        ORDER BY interviews.scheduled_at ASC
        """,
        (seeker_id,),
    )
    return [dict(row) for row in rows]


def public_user(user):
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["login_email"],
        "role": user["role"],
        "companyName": user["company_name"],
    }


def get_state(connection, user):
    is_seeker = user["role"] == "seeker"
    is_employer = user["role"] == "employer"
    applications = connection.execute(
        "SELECT job_id, date FROM applications WHERE user_id = ? ORDER BY rowid DESC",
        (user["id"],),
    )
    favorites = connection.execute(
        "SELECT job_id FROM favorites WHERE user_id = ? ORDER BY rowid",
        (user["id"],),
    )
    return {
        "user": public_user(user),
        "jobs": get_jobs(connection, user["id"]),
        "workers": get_workers(connection) if is_employer else [],
        "jobApplicants": get_job_applicants(connection, user["id"]) if is_employer else [],
        "interviews": get_interviews(connection, user["id"]) if is_seeker else [],
        "profile": get_profile(connection, user["id"]) if is_seeker else None,
        "applications": [
            {"jobId": row["job_id"], "date": row["date"]}
            for row in applications
        ] if is_seeker else [],
        "favorites": [row["job_id"] for row in favorites] if is_seeker else [],
        "blacklist": get_blacklist(connection),
    }


def require_text(payload, field, max_length, optional=False):
    value = payload.get(field, "")
    if not isinstance(value, str):
        raise ApiError(400, f"Поле «{field}» должно быть текстом.")
    value = value.strip()
    if not optional and not value:
        raise ApiError(400, f"Заполни поле «{field}».")
    if len(value) > max_length:
        raise ApiError(400, f"Поле «{field}» слишком длинное.")
    return value


def require_password(payload):
    password = payload.get("password")
    if not isinstance(password, str) or not password.strip():
        raise ApiError(400, "Укажи пароль.")
    if len(password) > 128:
        raise ApiError(400, "Пароль слишком длинный.")
    return password


def validate_email(email):
    if not isinstance(email, str) or len(email) > 254 or email.count("@") != 1:
        raise ApiError(400, "Укажи корректный email.")

    local_part, domain = email.rsplit("@", 1)
    allowed_local_punctuation = "!#$%&'*+-/=?^_`{|}~."
    if (
        not local_part
        or len(local_part) > 64
        or local_part.startswith(".")
        or local_part.endswith(".")
        or ".." in local_part
        or any(
            not (character.isalnum() or character in allowed_local_punctuation)
            for character in local_part
        )
    ):
        raise ApiError(400, "Укажи корректный email.")

    domain_labels = domain.split(".")
    if len(domain_labels) < 2 or any(
        not label
        or len(label) > 63
        or label.startswith("-")
        or label.endswith("-")
        or any(not (character.isalnum() or character == "-") for character in label)
        for label in domain_labels
    ):
        raise ApiError(400, "Укажи корректный email.")


def validate_profile(payload):
    profile = {
        "name": require_text(payload, "name", 60),
        "profession": require_text(payload, "profession", 60),
        "city": require_text(payload, "city", 40),
        "email": require_text(payload, "email", 100),
        "experience": require_text(payload, "experience", 60, optional=True),
        "skills": require_text(payload, "skills", 120),
        "about": require_text(payload, "about", 400),
    }
    validate_email(profile["email"])
    return profile


def validate_job(payload):
    job = {
        "title": require_text(payload, "title", 70),
        "company": require_text(payload, "company", 70),
        "city": require_text(payload, "city", 40),
        "category": require_text(payload, "category", 30),
        "email": require_text(payload, "email", 100),
        "description": require_text(payload, "description", 500),
    }
    validate_email(job["email"])
    if job["category"] not in ALLOWED_CATEGORIES:
        raise ApiError(400, "Выбери направление из списка.")
    salary = payload.get("salary")
    if isinstance(salary, bool) or not isinstance(salary, int) or not 1000 <= salary <= 100000000:
        raise ApiError(400, "Укажи зарплату от 1 000 до 100 000 000 ₸.")
    job["salary"] = salary
    employment_type = payload.get("employmentType", "permanent")
    if not isinstance(employment_type, str) or employment_type not in {"permanent", "contract"}:
        raise ApiError(400, "Выбери тип занятости из списка.")
    job["employment_type"] = employment_type
    job["contract_duration_months"] = 0
    job["employer_terms"] = ""
    job["worker_terms"] = ""
    job["contract_renewable"] = 0
    if employment_type == "contract":
        duration = payload.get("contractDurationMonths")
        if isinstance(duration, bool) or not isinstance(duration, int) or not 1 <= duration <= 60:
            raise ApiError(400, "Срок контракта должен быть от 1 до 60 месяцев.")
        renewable = payload.get("contractRenewable")
        if not isinstance(renewable, bool):
            raise ApiError(400, "Укажи, можно ли продлить контракт.")
        job["contract_duration_months"] = duration
        job["employer_terms"] = require_text(payload, "employerTerms", 500)
        job["worker_terms"] = require_text(payload, "workerTerms", 500)
        job["contract_renewable"] = int(renewable)
    return job


def validate_blacklist_entry(payload):
    target_type = require_text(payload, "targetType", 20)
    if target_type not in {"company", "worker"}:
        raise ApiError(400, "Выбери компанию или работника.")
    return {
        "id": "blacklist-" + uuid.uuid4().hex,
        "target_type": target_type,
        "target_name": require_text(payload, "targetName", 120),
        "reason": require_text(payload, "reason", 500),
    }


def hash_password(password):
    salt = secrets.token_bytes(16)
    password_bytes = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS, salt.hex(), password_bytes.hex()
    )


def verify_password(password, encoded_hash):
    try:
        algorithm, iteration_text, salt_text, expected_hash = encoded_hash.split("$")
        iterations = int(iteration_text)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 1_000_000:
            return False
        salt = bytes.fromhex(salt_text)
        expected = bytes.fromhex(expected_hash)
    except (AttributeError, ValueError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual, expected)


class FindAJobHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_ROOT), **kwargs)

    def send_json(self, status, payload, headers=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def session_token(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        morsel = cookie.get(SESSION_COOKIE_NAME)
        return morsel.value if morsel else None

    def authenticated_user(self):
        token = self.session_token()
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with database() as connection:
            row = connection.execute(
                """
                SELECT users.*, sessions.expires_at
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
                connection.execute(
                    "DELETE FROM sessions WHERE token_hash = ?", (token_hash,)
                )
                return None
            return dict(row)

    def require_user(self):
        user = self.authenticated_user()
        if not user:
            raise ApiError(401, "Войди или зарегистрируйся, чтобы продолжить.")
        return user

    def create_session(self, connection, user_id):
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=SESSION_MAX_AGE)
        connection.execute(
            "DELETE FROM sessions WHERE expires_at <= ?",
            (now.isoformat(timespec="seconds"),),
        )
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (
                hashlib.sha256(token.encode("utf-8")).hexdigest(),
                user_id,
                expires_at.isoformat(timespec="seconds"),
            ),
        )
        return token

    def auth_cookie(self, token):
        return (
            f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; "
            f"Max-Age={SESSION_MAX_AGE}"
        )

    def read_json(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ApiError(400, "Некорректный размер запроса.") from error
        if content_length <= 0 or content_length > MAX_REQUEST_SIZE:
            raise ApiError(400, "Размер запроса некорректен или превышает лимит.")
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ApiError(400, "Запрос должен содержать корректный JSON.") from error
        if not isinstance(payload, dict):
            raise ApiError(400, "Ожидался JSON-объект.")
        return payload

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/bootstrap":
            try:
                user = self.authenticated_user()
                if not user:
                    self.send_json(200, {"user": None})
                    return
                with database() as connection:
                    self.send_json(200, get_state(connection, user))
            except sqlite3.Error:
                logging.exception("Не удалось прочитать данные приложения из SQLite")
                self.send_json(500, {"error": "Не удалось загрузить данные приложения."})
            return
        if path.startswith("/api/"):
            self.send_json(404, {"error": "API-маршрут не найден."})
            return
        super().do_GET()

    def send_head(self):
        requested_path = Path(self.translate_path(urlsplit(self.path).path)).resolve()
        public_roots = (
            (PROJECT_ROOT / "frontend").resolve(),
            (PROJECT_ROOT / "script").resolve(),
        )
        if not any(
            requested_path == root or root in requested_path.parents
            for root in public_roots
        ):
            self.send_error(404)
            return None
        return super().send_head()

    def do_POST(self):
        self.handle_api_request("POST")

    def do_PUT(self):
        self.handle_api_request("PUT")

    def do_DELETE(self):
        self.handle_api_request("DELETE")

    def handle_api_request(self, method):
        path = urlsplit(self.path).path
        try:
            payload = self.read_json() if method in {"POST", "PUT"} else {}
            if method == "POST" and path == "/api/auth/register":
                self.register(payload)
                return
            if method == "POST" and path == "/api/auth/login":
                self.login(payload)
                return

            user = self.require_user()
            if method == "POST" and path == "/api/auth/logout":
                self.logout()
            elif method == "PUT" and path == "/api/profile":
                self.update_profile(payload, user)
            elif method == "POST" and path == "/api/jobs":
                self.create_job(payload, user)
            elif method == "POST" and path == "/api/applications":
                self.create_application(payload, user)
            elif method == "POST" and path == "/api/interviews":
                self.create_interview(payload, user)
            elif method == "POST" and path == "/api/favorites":
                self.add_favorite(payload, user)
            elif method == "POST" and path == "/api/blacklist":
                self.create_blacklist_entry(payload, user)
            elif method == "DELETE" and path.startswith("/api/favorites/"):
                self.remove_favorite(
                    unquote(path.removeprefix("/api/favorites/")), user
                )
            elif method == "DELETE" and path.startswith("/api/blacklist/"):
                self.remove_blacklist_entry(
                    unquote(path.removeprefix("/api/blacklist/")), user
                )
            elif method == "POST" and path == "/api/migrate":
                self.migrate_local_data(payload, user)
            else:
                raise ApiError(404, "API-маршрут не найден.")
        except ApiError as error:
            self.send_json(error.status, {"error": str(error)})
        except sqlite3.IntegrityError:
            self.send_json(409, {"error": "Такая запись уже существует или связана с другими данными."})
        except sqlite3.Error:
            logging.exception("Ошибка SQLite при обработке %s %s", method, path)
            self.send_json(500, {"error": "Не удалось сохранить данные в базе."})

    def register(self, payload):
        name = require_text(payload, "name", 60)
        email = require_text(payload, "email", 100).lower()
        password = require_password(payload)
        role = require_text(payload, "role", 20)
        company_name = require_text(
            payload, "companyName", 70, optional=role != "employer"
        )
        validate_email(email)
        if len(password) < 8:
            raise ApiError(400, "Пароль должен содержать не менее 8 символов.")
        if role not in ALLOWED_ROLES:
            raise ApiError(400, "Выбери тип аккаунта из списка.")
        if role == "seeker":
            company_name = ""

        user_id = "user-" + uuid.uuid4().hex
        password_hash = hash_password(password)
        with database() as connection:
            if connection.execute(
                "SELECT 1 FROM users WHERE login_email = ? COLLATE NOCASE",
                (email,),
            ).fetchone():
                raise ApiError(409, "Аккаунт с таким email уже существует.")
            connection.execute(
                """
                INSERT INTO users
                    (id, name, profession, city, email, experience, skills, about,
                     role, login_email, password_hash, company_name)
                VALUES (?, ?, '', '', ?, '', '', '', ?, ?, ?, ?)
                """,
                (
                    user_id,
                    name,
                    email,
                    role,
                    email,
                    password_hash,
                    company_name,
                ),
            )
            earlier_accounts = connection.execute(
                "SELECT COUNT(*) FROM users WHERE password_hash IS NOT NULL AND id <> ?",
                (user_id,),
            ).fetchone()[0]
            earlier_seekers = connection.execute(
                """
                SELECT COUNT(*) FROM users
                WHERE password_hash IS NOT NULL AND role = 'seeker' AND id <> ?
                """,
                (user_id,),
            ).fetchone()[0]
            legacy = connection.execute(
                "SELECT * FROM users WHERE id = ?", (LOCAL_USER_ID,)
            ).fetchone()
            if earlier_accounts == 0:
                connection.execute(
                    "UPDATE jobs SET created_by = ? WHERE created_by = ?",
                    (user_id, LOCAL_USER_ID),
                )
            if role == "seeker" and earlier_seekers == 0 and legacy:
                has_saved_profile = any(
                    legacy[field] != DEMO_USER[field]
                    for field in ("profession", "city", "experience", "skills", "about")
                )
                if has_saved_profile:
                    connection.execute(
                        """
                        UPDATE users
                        SET profession = ?, city = ?, experience = ?, skills = ?,
                            about = ?
                        WHERE id = ?
                        """,
                        (
                            legacy["profession"],
                            legacy["city"],
                            legacy["experience"],
                            legacy["skills"],
                            legacy["about"],
                            user_id,
                        ),
                    )
                connection.execute(
                    "UPDATE applications SET user_id = ? WHERE user_id = ?",
                    (user_id, LOCAL_USER_ID),
                )
                connection.execute(
                    "UPDATE favorites SET user_id = ? WHERE user_id = ?",
                    (user_id, LOCAL_USER_ID),
                )
            token = self.create_session(connection, user_id)
            user = connection.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        self.send_json(
            201,
            {"user": public_user(user)},
            {"Set-Cookie": self.auth_cookie(token)},
        )

    def login(self, payload):
        email = require_text(payload, "email", 100).lower()
        password = require_password(payload)
        validate_email(email)
        with database() as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE login_email = ? COLLATE NOCASE",
                (email,),
            ).fetchone()
            if not user or not user["password_hash"] or not verify_password(
                password, user["password_hash"]
            ):
                raise ApiError(401, "Неверный email или пароль.")
            token = self.create_session(connection, user["id"])
        self.send_json(
            200,
            {"user": public_user(user)},
            {"Set-Cookie": self.auth_cookie(token)},
        )

    def logout(self):
        token = self.session_token()
        if token:
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            with database() as connection:
                connection.execute(
                    "DELETE FROM sessions WHERE token_hash = ?", (token_hash,)
                )
        expired_cookie = (
            f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
        )
        self.send_json(
            200, {"loggedOut": True}, {"Set-Cookie": expired_cookie}
        )

    def update_profile(self, payload, user):
        if user["role"] != "seeker":
            raise ApiError(403, "Резюме доступно только соискателям.")
        profile = validate_profile(payload)
        with database() as connection:
            connection.execute(
                """
                UPDATE users
                SET name = :name, profession = :profession, city = :city,
                    email = :email, experience = :experience, skills = :skills,
                    about = :about
                WHERE id = :user_id
                """,
                dict(profile, user_id=user["id"]),
            )
        self.send_json(200, {"profile": profile})

    def create_job(self, payload, user):
        if user["role"] != "employer":
            raise ApiError(403, "Вакансии могут размещать только работодатели.")
        job = validate_job(dict(payload, company=user["company_name"]))
        job.update(
            {
                "id": "job-" + uuid.uuid4().hex,
                "date": "Только что",
                "created_by": user["id"],
                "isMine": True,
            }
        )
        with database() as connection:
            connection.execute(
                """
                INSERT INTO jobs
                    (id, title, company, city, category, salary, email,
                     description, date, sort_order, created_by, employment_type,
                     contract_duration_months, employer_terms, worker_terms,
                     contract_renewable)
                VALUES
                    (:id, :title, :company, :city, :category, :salary, :email,
                     :description, :date, 0, :created_by, :employment_type,
                     :contract_duration_months, :employer_terms, :worker_terms,
                     :contract_renewable)
                """,
                job,
            )
        response_job = {
            "id": job["id"],
            "title": job["title"],
            "company": job["company"],
            "city": job["city"],
            "category": job["category"],
            "salary": job["salary"],
            "email": job["email"],
            "description": job["description"],
            "date": job["date"],
            "employmentType": job["employment_type"],
            "contractDurationMonths": job["contract_duration_months"],
            "employerTerms": job["employer_terms"],
            "workerTerms": job["worker_terms"],
            "contractRenewable": bool(job["contract_renewable"]),
            "isMine": True,
        }
        self.send_json(
            201,
            {"job": response_job},
        )

    def create_blacklist_entry(self, payload, user):
        if user["role"] != "admin":
            raise ApiError(403, "Управлять чёрным списком может только администратор.")
        entry = validate_blacklist_entry(payload)
        with database() as connection:
            connection.execute(
                """
                INSERT INTO blacklist_entries
                    (id, target_type, target_name, reason, created_by)
                VALUES (:id, :target_type, :target_name, :reason, :created_by)
                """,
                dict(entry, created_by=user["id"]),
            )
            entries = get_blacklist(connection)
        self.send_json(201, {"blacklist": entries})

    def remove_blacklist_entry(self, entry_id, user):
        if user["role"] != "admin":
            raise ApiError(403, "Управлять чёрным списком может только администратор.")
        if not entry_id:
            raise ApiError(400, "Не указана запись чёрного списка.")
        with database() as connection:
            result = connection.execute(
                "DELETE FROM blacklist_entries WHERE id = ?", (entry_id,)
            )
            if result.rowcount == 0:
                raise ApiError(404, "Запись чёрного списка не найдена.")
            entries = get_blacklist(connection)
        self.send_json(200, {"blacklist": entries})

    def create_application(self, payload, user):
        if user["role"] != "seeker":
            raise ApiError(403, "Откликаться на вакансии могут только соискатели.")
        job_id = require_text(payload, "jobId", 80)
        application_date = date.today().strftime("%d.%m.%Y")
        with database() as connection:
            job = connection.execute(
                "SELECT created_by FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if not job:
                raise ApiError(404, "Вакансия не найдена.")
            if job["created_by"] == user["id"]:
                raise ApiError(403, "Нельзя откликнуться на собственную вакансию.")
            profile = connection.execute(
                """
                SELECT profession, city, skills, about FROM users WHERE id = ?
                """,
                (user["id"],),
            ).fetchone()
            if not profile or any(not profile[field].strip() for field in profile.keys()):
                raise ApiError(409, "Сначала заполни резюме, чтобы откликнуться.")
            if connection.execute(
                "SELECT 1 FROM applications WHERE user_id = ? AND job_id = ?",
                (user["id"], job_id),
            ).fetchone():
                raise ApiError(409, "Ты уже откликнулся на эту вакансию.")
            connection.execute(
                "INSERT INTO applications (user_id, job_id, date) VALUES (?, ?, ?)",
                (user["id"], job_id, application_date),
            )
        self.send_json(201, {"application": {"jobId": job_id, "date": application_date}})

    def create_interview(self, payload, user):
        if user["role"] != "employer":
            raise ApiError(403, "Приглашать на собеседование могут только работодатели.")

        job_id = require_text(payload, "jobId", 80)
        seeker_id = require_text(payload, "candidateId", 80)
        mode = require_text(payload, "mode", 20)
        scheduled_at = require_text(payload, "scheduledAt", 40)
        message = require_text(payload, "message", 500, optional=True)
        try:
            scheduled_datetime = datetime.fromisoformat(scheduled_at)
        except ValueError as error:
            raise ApiError(400, "Укажи корректные дату и время собеседования.") from error
        if scheduled_datetime.tzinfo is not None:
            scheduled_datetime = scheduled_datetime.astimezone().replace(tzinfo=None)
        if scheduled_datetime <= datetime.now():
            raise ApiError(400, "Дата собеседования должна быть в будущем.")

        location = ""
        meeting_url = ""
        if mode == "in_person":
            location = require_text(payload, "location", 200)
        elif mode == "online":
            meeting_url = require_text(payload, "meetingUrl", 500)
            try:
                parsed_url = urlsplit(meeting_url)
                hostname = parsed_url.hostname or ""
            except ValueError as error:
                raise ApiError(400, "Укажи действующую HTTPS-ссылку на конференцию Zoom.") from error
            if (
                parsed_url.scheme != "https"
                or not (hostname == "zoom.us" or hostname.endswith(".zoom.us"))
            ):
                raise ApiError(400, "Укажи действующую HTTPS-ссылку на конференцию Zoom.")
        else:
            raise ApiError(400, "Выбери очный формат или Zoom.")

        with database() as connection:
            job = connection.execute(
                "SELECT created_by FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if not job:
                raise ApiError(404, "Вакансия не найдена.")
            if job["created_by"] != user["id"]:
                raise ApiError(403, "Можно приглашать кандидатов только на свою вакансию.")
            seeker = connection.execute(
                "SELECT role FROM users WHERE id = ?", (seeker_id,)
            ).fetchone()
            if not seeker or seeker["role"] != "seeker":
                raise ApiError(404, "Кандидат не найден.")
            application = connection.execute(
                """
                SELECT 1 FROM applications
                WHERE job_id = ? AND user_id = ?
                """,
                (job_id, seeker_id),
            ).fetchone()
            if not application:
                raise ApiError(409, "Пригласить можно кандидата, откликнувшегося на эту вакансию.")

            interview_id = "interview-" + uuid.uuid4().hex
            connection.execute(
                """
                INSERT INTO interviews
                    (id, job_id, employer_id, seeker_id, mode, scheduled_at,
                     location, meeting_url, message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id, seeker_id) DO UPDATE SET
                    employer_id = excluded.employer_id,
                    mode = excluded.mode,
                    scheduled_at = excluded.scheduled_at,
                    location = excluded.location,
                    meeting_url = excluded.meeting_url,
                    message = excluded.message
                """,
                (
                    interview_id,
                    job_id,
                    user["id"],
                    seeker_id,
                    mode,
                    scheduled_at,
                    location,
                    meeting_url,
                    message,
                ),
            )
            interview = connection.execute(
                """
                SELECT id, job_id AS jobId, seeker_id AS candidateId, mode,
                       scheduled_at AS scheduledAt, location,
                       meeting_url AS meetingUrl, message
                FROM interviews
                WHERE job_id = ? AND seeker_id = ?
                """,
                (job_id, seeker_id),
            ).fetchone()
        self.send_json(201, {"interview": dict(interview)})

    def add_favorite(self, payload, user):
        if user["role"] != "seeker":
            raise ApiError(403, "Избранное доступно соискателям.")
        job_id = require_text(payload, "jobId", 80)
        with database() as connection:
            if not connection.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,)).fetchone():
                raise ApiError(404, "Вакансия не найдена.")
            connection.execute(
                "INSERT OR IGNORE INTO favorites (user_id, job_id) VALUES (?, ?)",
                (user["id"], job_id),
            )
            favorites = connection.execute(
                "SELECT job_id FROM favorites WHERE user_id = ? ORDER BY rowid",
                (user["id"],),
            )
            favorite_ids = [row["job_id"] for row in favorites]
        self.send_json(200, {"favorites": favorite_ids})

    def remove_favorite(self, job_id, user):
        if user["role"] != "seeker":
            raise ApiError(403, "Избранное доступно соискателям.")
        if not job_id:
            raise ApiError(400, "Не указана вакансия.")
        with database() as connection:
            connection.execute(
                "DELETE FROM favorites WHERE user_id = ? AND job_id = ?",
                (user["id"], job_id),
            )
            favorites = connection.execute(
                "SELECT job_id FROM favorites WHERE user_id = ? ORDER BY rowid",
                (user["id"],),
            )
            favorite_ids = [row["job_id"] for row in favorites]
        self.send_json(200, {"favorites": favorite_ids})

    def migrate_local_data(self, payload, user):
        role = user["role"]
        migrated_keys = ["jobs"]
        if role == "seeker":
            migrated_keys.extend(["profile", "applications", "favorites"])
        settings_key = "local_storage_migrated:" + user["id"]
        with database() as connection:
            migration_done = connection.execute(
                "SELECT value FROM app_settings WHERE key = ?", (settings_key,)
            ).fetchone()
            if migration_done:
                self.send_json(
                    200, {"migrated": False, "migratedKeys": migrated_keys}
                )
                return

            old_jobs = payload.get("jobs", [])
            if not isinstance(old_jobs, list):
                raise ApiError(400, "Список старых вакансий имеет неверный формат.")
            for old_job in old_jobs:
                if (
                    not isinstance(old_job, dict)
                    or not isinstance(old_job.get("id"), str)
                    or not old_job["id"].strip()
                ):
                    continue
                try:
                    job = validate_job(old_job)
                except ApiError:
                    continue
                old_date = old_job.get("date")
                if not isinstance(old_date, str) or not old_date.strip():
                    old_date = "Только что"
                else:
                    old_date = old_date.strip()[:40]
                created_by = user["id"] if role == "employer" else None
                connection.execute(
                    """
                    INSERT OR IGNORE INTO jobs
                        (id, title, company, city, category, salary, email,
                         description, date, sort_order, created_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        old_job["id"],
                        job["title"],
                        job["company"],
                        job["city"],
                        job["category"],
                        job["salary"],
                        job["email"],
                        job["description"],
                        old_date,
                        created_by,
                    ),
                )

            if role == "seeker":
                old_profile = payload.get("profile")
                if isinstance(old_profile, dict):
                    try:
                        profile = validate_profile(old_profile)
                    except ApiError:
                        profile = None
                    if profile:
                        profile["name"] = user["name"]
                        connection.execute(
                            """
                            UPDATE users
                            SET profession = :profession, city = :city,
                                email = :email, experience = :experience,
                                skills = :skills, about = :about
                            WHERE id = :user_id
                            """,
                            dict(profile, user_id=user["id"]),
                        )

                old_applications = payload.get("applications", [])
                if isinstance(old_applications, list):
                    for application in old_applications:
                        if not isinstance(application, dict):
                            continue
                        job_id = application.get("jobId")
                        application_date = application.get("date")
                        if not isinstance(job_id, str) or not isinstance(application_date, str):
                            continue
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO applications (user_id, job_id, date)
                            SELECT ?, id, ? FROM jobs
                            WHERE id = ? AND (created_by IS NULL OR created_by <> ?)
                            """,
                            (user["id"], application_date[:40], job_id, user["id"]),
                        )

                old_favorites = payload.get("favorites", [])
                if isinstance(old_favorites, list):
                    for job_id in old_favorites:
                        if not isinstance(job_id, str):
                            continue
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO favorites (user_id, job_id)
                            SELECT ?, id FROM jobs WHERE id = ?
                            """,
                            (user["id"], job_id),
                        )

            connection.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, '1')",
                (settings_key,),
            )
        self.send_json(
            200, {"migrated": True, "migratedKeys": migrated_keys}
        )


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    initialize_database()
    print("Starting SQLite-backed Find a job server...", flush=True)
    with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.25)
        if probe.connect_ex(("::1", 5500)) == 0:
            raise SystemExit("Порт 5500 уже занят. Останови другой сервер и запусти проект снова.")
    server = LocalhostHTTPServer(("::1", 5500), FindAJobHandler)
    print("SQLite-backed Find a job is ready at http://localhost:5500/frontend/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

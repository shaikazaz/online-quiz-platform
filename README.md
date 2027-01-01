# Online Quiz / Mock Test Platform — REST API

A Django + Django REST Framework backend for a Cracku-style test-prep platform:
students register, browse tests, take timed quizzes, and get server-side scored
results. Admins manage everything through the Django admin panel.

[![CI](https://github.com/shaikazaz/online-quiz-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/shaikazaz/online-quiz-platform/actions/workflows/ci.yml)

### [Open the live demo](https://online-quiz-platform-z8bt.onrender.com/?demo)

No login needed. Each visitor gets a separate temporary student account. The free server sleeps when nobody uses it, so the first visit can take about a minute.

![Walkthrough: choose a test, answer against the timer, see the score](docs/demo.gif)

## How to use it

1. Open the demo and start a test.
2. Choose answers while the timer runs. Each answer is saved on the server.
3. Press **Submit test**. The server calculates the score, with negative marks for wrong answers.
4. Read the answer breakdown.

| Taking a test | Result |
|---|---|
| ![A question with four options and a timer](docs/screenshots/question.png) | ![Score and answer breakdown](docs/screenshots/result.png) |

## Code tour

| File | What to look at |
|---|---|
| [`quizzes/views.py`](quizzes/views.py) | Timer, scoring and result rules |
| [`quizzes/serializers.py`](quizzes/serializers.py) | Correct answers are never sent during a test |
| [`quizzes/demo.py`](quizzes/demo.py) | One-click demo with a separate user for each visitor |
| [`quizzes/tests.py`](quizzes/tests.py) | Tests for timing, scoring and access rules |

## Tech stack
- Django 5 + Django REST Framework
- JWT auth via `djangorestframework-simplejwt`
- PostgreSQL in production / SQLite for local dev
- Deployed with `gunicorn` + `whitenoise` (Render/Railway-ready)

## Data model
```
Category ─┬─ Test ─┬─ Question ─── Option (is_correct hidden from students)
          │        │
          │        └─ Attempt ─── AnswerSubmission
          └─ (Attempt.user = student)
```

## 1. Local setup

```bash
# 1. Get the code
git clone https://github.com/shaikazaz/online-quiz-platform.git
cd online-quiz-platform

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy env file and edit if needed (defaults work fine for local dev)
copy .env.example .env       # Windows
cp .env.example .env         # macOS/Linux

# 5. Run migrations
python manage.py makemigrations
python manage.py migrate

# 6. Create an admin (superuser) account
python manage.py createsuperuser

# 7. Run the dev server
python manage.py runserver
```

API root: `http://127.0.0.1:8000/api/`
Admin panel: `http://127.0.0.1:8000/admin/`

## 2. Add content via the admin panel
Log into `/admin/` with your superuser account and add a **Category**, then a
**Test** (you can add Questions and Options inline right there), or POST to the
API endpoints below with an admin JWT token.

## 3. API reference

### Auth (`/api/auth/`)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register/` | Create a student account |
| POST | `/api/auth/login/` | Get access + refresh JWT tokens |
| POST | `/api/auth/login/refresh/` | Refresh an access token |
| GET | `/api/auth/me/` | Current user's profile |

### Content (`/api/quizzes/`)
| Method | Endpoint | Who | Description |
|---|---|---|---|
| GET/POST | `/api/quizzes/categories/` | admin write, anyone read | Manage categories |
| GET/POST | `/api/quizzes/tests/` | admin write, anyone read | List/create tests |
| GET/PUT/DELETE | `/api/quizzes/tests/<id>/` | admin write | Test detail |
| GET/POST | `/api/quizzes/questions/` | admin only | Manage questions + options |

### Taking a test (`/api/quizzes/`) — requires student login
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/quizzes/tests/<test_id>/start/` | Start/resume an attempt; returns questions **without** correct answers, plus `ends_at` |
| POST | `/api/quizzes/attempts/<id>/submit-answer/` | Body: `{"question_id": 1, "option_id": 3}`. Save/update one answer |
| POST | `/api/quizzes/attempts/<id>/finish/` | Locks the attempt and computes the score server-side |
| GET | `/api/quizzes/attempts/<id>/result/` | Full breakdown with correct answers — only after finishing, only for the owner |
| GET | `/api/quizzes/my-attempts/` | The logged-in user's attempt history |

### Example flow (curl)
```bash
# Register
curl -X POST http://127.0.0.1:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"asha","email":"asha@example.com","password":"strongpass123"}'

# Login
curl -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"asha","password":"strongpass123"}'
# -> {"access": "...", "refresh": "..."}

# Start a test (use the access token from above)
curl -X POST http://127.0.0.1:8000/api/quizzes/tests/1/start/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>"

# Submit an answer
curl -X POST http://127.0.0.1:8000/api/quizzes/attempts/1/submit-answer/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" \
  -d '{"question_id": 1, "option_id": 3}'

# Finish and get the score
curl -X POST http://127.0.0.1:8000/api/quizzes/attempts/1/finish/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>"

# View the full result
curl http://127.0.0.1:8000/api/quizzes/attempts/1/result/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

## 4. Security design
- **Correct answers are never sent to students.** `OptionPublicSerializer` /
  `QuestionPublicSerializer` (used on `start/`) omit `is_correct` entirely.
  Only `OptionAdminSerializer` (admin-only endpoints) includes it.
- **Scores are never trusted from the client.** `FinishAttemptView` recomputes
  the score from `AnswerSubmission` rows against the DB's `is_correct` flags.
- **Timed tests are enforced server-side.** `SubmitAnswerView` checks
  `started_at + duration_minutes` against `timezone.now()`, not a client clock.
- **Role-based access:** `IsAdminRole` gates all write operations on
  Category/Test/Question to `role=admin` users; `IsOwner` ensures a student can
  only see/modify their own `Attempt`.
- **Query optimization:** `select_related`/`prefetch_related` are used on the
  Test/Question/Option and Attempt/Answer joins to avoid N+1 queries.

## 5. Running tests
```bash
python manage.py test
```
Covers: role permission checks, correct-answer scoring, negative marking,
cross-user attempt isolation, and rejecting answers after submission.

## 6. Deployment (Render)
1. Fork this repository.
2. On Render: **New → Web Service**, connect the repo.
   - Build command: `./build.sh`
   - Start command: `gunicorn quiz_platform.wsgi`
3. Add a **PostgreSQL** instance on Render (or Railway) and copy its connection
   string into the `DATABASE_URL` environment variable on the web service.
4. Set environment variables on Render: `SECRET_KEY`, `DEBUG=False`,
   `ALLOWED_HOSTS=<your-app>.onrender.com`, `DATABASE_URL`,
   `CORS_ALLOWED_ORIGINS=<your-frontend-url>`.
5. Deploy. Then run once (Render Shell): `python manage.py createsuperuser`.

(Railway works the same way — set the same env vars and use `Procfile`.)

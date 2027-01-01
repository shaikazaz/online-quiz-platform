from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Category, Option, Question, Test

User = get_user_model()


class QuizFlowTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="admin1", password="pass12345", role=User.Role.ADMIN)
        self.student = User.objects.create_user(username="stud1", password="pass12345", role=User.Role.STUDENT)
        self.other_student = User.objects.create_user(username="stud2", password="pass12345", role=User.Role.STUDENT)

        self.category = Category.objects.create(name="Quant")
        self.test = Test.objects.create(
            category=self.category, title="Basic Maths", duration_minutes=30, created_by=self.admin
        )
        self.q1 = Question.objects.create(test=self.test, text="2+2=?", marks=2, negative_marks=1)
        self.correct_opt = Option.objects.create(question=self.q1, text="4", is_correct=True)
        self.wrong_opt = Option.objects.create(question=self.q1, text="5", is_correct=False)

    def auth(self, user):
        self.client.force_authenticate(user=user)

    # --- Permissions -------------------------------------------------
    def test_student_cannot_create_test(self):
        self.auth(self.student)
        resp = self.client.post(
            "/api/quizzes/tests/",
            {"category": self.category.id, "title": "Hack", "duration_minutes": 10},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_test(self):
        self.auth(self.admin)
        resp = self.client.post(
            "/api/quizzes/tests/",
            {"category": self.category.id, "title": "New Test", "duration_minutes": 20},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_anonymous_cannot_start_attempt(self):
        resp = self.client.post(f"/api/quizzes/tests/{self.test.id}/start/")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    # --- Correct answers never exposed to students --------------------
    def test_public_question_serializer_hides_correct_flag(self):
        self.auth(self.student)
        start = self.client.post(f"/api/quizzes/tests/{self.test.id}/start/")
        option_data = start.data["questions"][0]["options"][0]
        self.assertNotIn("is_correct", option_data)

    # --- Scoring is computed server-side -------------------------------
    def test_correct_answer_scores_full_marks(self):
        self.auth(self.student)
        start = self.client.post(f"/api/quizzes/tests/{self.test.id}/start/")
        attempt_id = start.data["attempt_id"]

        self.client.post(
            f"/api/quizzes/attempts/{attempt_id}/submit-answer/",
            {"question_id": self.q1.id, "option_id": self.correct_opt.id},
        )
        finish = self.client.post(f"/api/quizzes/attempts/{attempt_id}/finish/")
        self.assertEqual(finish.status_code, status.HTTP_200_OK)
        self.assertEqual(float(finish.data["score"]), 2.0)

    def test_wrong_answer_applies_negative_marking(self):
        self.auth(self.student)
        start = self.client.post(f"/api/quizzes/tests/{self.test.id}/start/")
        attempt_id = start.data["attempt_id"]

        self.client.post(
            f"/api/quizzes/attempts/{attempt_id}/submit-answer/",
            {"question_id": self.q1.id, "option_id": self.wrong_opt.id},
        )
        finish = self.client.post(f"/api/quizzes/attempts/{attempt_id}/finish/")
        self.assertEqual(float(finish.data["score"]), -1.0)

    # --- Ownership isolation --------------------------------------------
    def test_other_user_cannot_see_attempt_result(self):
        self.auth(self.student)
        start = self.client.post(f"/api/quizzes/tests/{self.test.id}/start/")
        attempt_id = start.data["attempt_id"]
        self.client.post(f"/api/quizzes/attempts/{attempt_id}/finish/")

        self.auth(self.other_student)
        resp = self.client.get(f"/api/quizzes/attempts/{attempt_id}/result/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_submit_answer_after_attempt_completed(self):
        self.auth(self.student)
        start = self.client.post(f"/api/quizzes/tests/{self.test.id}/start/")
        attempt_id = start.data["attempt_id"]
        self.client.post(f"/api/quizzes/attempts/{attempt_id}/finish/")

        resp = self.client.post(
            f"/api/quizzes/attempts/{attempt_id}/submit-answer/",
            {"question_id": self.q1.id, "option_id": self.correct_opt.id},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class DemoTests(APITestCase):
    def test_each_visitor_gets_a_separate_user_and_sample_data(self):
        first = self.client.post("/api/quizzes/demo/")
        second = self.client.post("/api/quizzes/demo/")
        self.assertEqual(first.status_code, 201)
        self.assertNotEqual(first.data["username"], second.data["username"])
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + first.data["access"])
        self.assertEqual(self.client.get("/api/quizzes/tests/").data["count"], 2)
        user = get_user_model().objects.get(username=first.data["username"])
        self.assertFalse(user.is_staff or user.has_usable_password())

    def test_website_opens(self):
        self.assertEqual(self.client.get("/").status_code, 200)

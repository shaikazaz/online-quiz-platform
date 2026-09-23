from datetime import timedelta

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnswerSubmission, Attempt, Category, Option, Question, Test
from .permissions import IsAdminRole, IsOwner
from .serializers import (
    AnswerResultSerializer,
    AnswerSubmitSerializer,
    AttemptSerializer,
    CategorySerializer,
    QuestionAdminSerializer,
    TestAdminSerializer,
    TestListSerializer,
    TestTakeSerializer,
)


def _is_admin(user):
    return user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == "admin")


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminRole]


class TestViewSet(viewsets.ModelViewSet):
    """
    Students: can list/retrieve only active tests, and never see correct answers here.
    Admins: full CRUD, full detail including correct answers.
    """

    queryset = Test.objects.select_related("category").prefetch_related(
        Prefetch("questions", queryset=Question.objects.prefetch_related("options"))
    )
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = super().get_queryset()
        if not _is_admin(self.request.user):
            qs = qs.filter(is_active=True)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return TestListSerializer
        return TestAdminSerializer if _is_admin(self.request.user) else TestListSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class QuestionViewSet(viewsets.ModelViewSet):
    """Admin-only management of questions and their options."""

    queryset = Question.objects.select_related("test").prefetch_related("options")
    serializer_class = QuestionAdminSerializer
    permission_classes = [IsAdminRole]


class StartAttemptView(APIView):
    """POST /api/quizzes/tests/<id>/start/ -> creates (or resumes) an Attempt and
    returns the questions WITHOUT correct answers, plus the hard deadline."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, test_id):
        test = get_object_or_404(Test, pk=test_id, is_active=True)

        attempt = Attempt.objects.filter(user=request.user, test=test, is_completed=False).first()
        if attempt is None:
            attempt = Attempt.objects.create(user=request.user, test=test)

        test_qs = Test.objects.prefetch_related(
            Prefetch("questions", queryset=Question.objects.prefetch_related("options"))
        ).get(pk=test.pk)

        data = TestTakeSerializer(test_qs).data
        data["attempt_id"] = attempt.id
        data["started_at"] = attempt.started_at
        data["ends_at"] = attempt.started_at + timedelta(minutes=test.duration_minutes)
        return Response(data, status=status.HTTP_200_OK)


class SubmitAnswerView(APIView):
    """POST /api/quizzes/attempts/<id>/submit-answer/  {question_id, option_id}
    Upserts one answer. Rejected if the attempt is already finished or time is up."""

    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(Attempt, pk=attempt_id)
        self.check_object_permissions(request, attempt)

        if attempt.is_completed:
            return Response({"detail": "Attempt already submitted."}, status=status.HTTP_400_BAD_REQUEST)

        deadline = attempt.started_at + timedelta(minutes=attempt.test.duration_minutes)
        if timezone.now() > deadline:
            attempt.is_completed = True
            attempt.submitted_at = timezone.now()
            attempt.save()
            return Response({"detail": "Time is up. Attempt auto-submitted."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = AnswerSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question_id = serializer.validated_data["question_id"]
        option_id = serializer.validated_data.get("option_id")

        question = get_object_or_404(Question, pk=question_id, test=attempt.test)
        option = None
        if option_id is not None:
            option = get_object_or_404(Option, pk=option_id, question=question)

        AnswerSubmission.objects.update_or_create(
            attempt=attempt, question=question, defaults={"selected_option": option}
        )
        return Response({"detail": "Answer saved."}, status=status.HTTP_200_OK)


class FinishAttemptView(APIView):
    """POST /api/quizzes/attempts/<id>/finish/ -> computes the final score server-side
    (client-submitted scores are never trusted) and locks the attempt."""

    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(Attempt, pk=attempt_id)
        self.check_object_permissions(request, attempt)

        if attempt.is_completed:
            return Response(AttemptSerializer(attempt).data, status=status.HTTP_200_OK)

        answers = AnswerSubmission.objects.filter(attempt=attempt).select_related("question", "selected_option")

        score = 0
        for ans in answers:
            if ans.selected_option and ans.selected_option.is_correct:
                score += ans.question.marks
            elif ans.selected_option:
                score -= float(ans.question.negative_marks)

        attempt.score = score
        attempt.is_completed = True
        attempt.submitted_at = timezone.now()
        attempt.save()

        return Response(AttemptSerializer(attempt).data, status=status.HTTP_200_OK)


class AttemptResultView(APIView):
    """GET /api/quizzes/attempts/<id>/result/ -> only available once completed,
    and only visible to the owner."""

    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get(self, request, attempt_id):
        attempt = get_object_or_404(Attempt, pk=attempt_id)
        self.check_object_permissions(request, attempt)

        if not attempt.is_completed:
            return Response({"detail": "Attempt not yet submitted."}, status=status.HTTP_400_BAD_REQUEST)

        answers = (
            AnswerSubmission.objects.filter(attempt=attempt)
            .select_related("question", "selected_option")
            .prefetch_related("question__options")
        )

        return Response(
            {
                "attempt": AttemptSerializer(attempt).data,
                "total_marks": attempt.test.total_marks,
                "answers": AnswerResultSerializer(answers, many=True).data,
            }
        )


class MyAttemptsView(generics.ListAPIView):
    """GET /api/quizzes/my-attempts/ -> the logged-in user's own attempt history."""

    serializer_class = AttemptSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Attempt.objects.filter(user=self.request.user).select_related("test")

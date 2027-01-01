from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .demo import DemoLoginView
from .views import (
    AttemptResultView,
    CategoryViewSet,
    FinishAttemptView,
    MyAttemptsView,
    QuestionViewSet,
    StartAttemptView,
    SubmitAnswerView,
    TestViewSet,
)

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("tests", TestViewSet, basename="test")
router.register("questions", QuestionViewSet, basename="question")

urlpatterns = [
    path("", include(router.urls)),
    path("demo/", DemoLoginView.as_view(), name="demo"),
    path("tests/<int:test_id>/start/", StartAttemptView.as_view(), name="start-attempt"),
    path("attempts/<int:attempt_id>/submit-answer/", SubmitAnswerView.as_view(), name="submit-answer"),
    path("attempts/<int:attempt_id>/finish/", FinishAttemptView.as_view(), name="finish-attempt"),
    path("attempts/<int:attempt_id>/result/", AttemptResultView.as_view(), name="attempt-result"),
    path("my-attempts/", MyAttemptsView.as_view(), name="my-attempts"),
]

"""One-click demo: every visitor gets a separate, temporary student and sample data."""
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Category, Option, Question, Test

# Each question lists its options with the correct one first. They are sorted by text when saved.
SAMPLE_TESTS = {
    ("Python", "Python basics", 10): [
        ("Which type cannot be changed after it is created?", ["tuple", "list", "dict", "set"]),
        ("What does len([1, 2, 3]) return?", ["3", "2", "4", "An error"]),
        ("Which keyword defines a function?", ["def", "func", "function", "lambda x"]),
        ("What is the result of 7 // 2?", ["3", "3.5", "4", "1"]),
        ("Which block always runs after try?", ["finally", "except", "else", "raise"]),
    ],
    ("Databases", "SQL basics", 10): [
        ("Which clause filters rows before grouping?", ["WHERE", "HAVING", "ORDER BY", "LIMIT"]),
        ("Which join keeps every row of the left table?", ["LEFT JOIN", "INNER JOIN", "CROSS JOIN", "SELF JOIN"]),
        ("What does a primary key guarantee?", ["Unique, non-null values", "Sorted rows", "Faster writes", "Encryption"]),
        ("Which function counts rows?", ["COUNT(*)", "SUM(*)", "TOTAL()", "ROWS()"]),
    ],
}


class DemoThrottle(AnonRateThrottle):
    rate = "20/hour"


def add_sample_data():
    """Add the sample data if the database has no tests yet."""
    if Test.objects.exists():
        return
    for (category, title, minutes), questions in SAMPLE_TESTS.items():
        group, _ = Category.objects.get_or_create(name=category)
        test = Test.objects.create(
            category=group, title=title, duration_minutes=minutes,
            description="Sample test. A wrong answer costs 0.25 marks.",
        )
        for order, (text, options) in enumerate(questions, start=1):
            question = Question.objects.create(test=test, text=text, order=order, negative_marks=0.25)
            for option in sorted(options):
                Option.objects.create(question=question, text=option, is_correct=option == options[0])


class DemoLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [DemoThrottle]

    @transaction.atomic
    def post(self, request):
        User = get_user_model()
        # Demo users have no usable password ("!"), so real accounts never match this.
        User.objects.filter(
            username__startswith="demo_",
            password__startswith="!",
            date_joined__lt=timezone.now() - timedelta(days=1),
        ).delete()
        add_sample_data()
        user = User.objects.create_user(f"demo_{uuid4().hex[:8]}")
        refresh = RefreshToken.for_user(user)
        return Response(
            {"access": str(refresh.access_token), "refresh": str(refresh), "username": user.username},
            status=201,
        )

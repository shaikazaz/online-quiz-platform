from rest_framework import serializers

from .models import AnswerSubmission, Attempt, Category, Option, Question, Test


# ---------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------
class OptionAdminSerializer(serializers.ModelSerializer):
    """Used by admins only — includes is_correct."""

    class Meta:
        model = Option
        fields = ["id", "text", "is_correct"]


class OptionPublicSerializer(serializers.ModelSerializer):
    """Used when a student is taking a test — NEVER exposes is_correct."""

    class Meta:
        model = Option
        fields = ["id", "text"]


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------
class QuestionAdminSerializer(serializers.ModelSerializer):
    options = OptionAdminSerializer(many=True)

    class Meta:
        model = Question
        fields = ["id", "test", "text", "marks", "negative_marks", "order", "options"]

    def create(self, validated_data):
        options_data = validated_data.pop("options")
        question = Question.objects.create(**validated_data)
        for opt in options_data:
            Option.objects.create(question=question, **opt)
        return question

    def update(self, instance, validated_data):
        options_data = validated_data.pop("options", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if options_data is not None:
            instance.options.all().delete()
            for opt in options_data:
                Option.objects.create(question=instance, **opt)
        return instance


class QuestionPublicSerializer(serializers.ModelSerializer):
    options = OptionPublicSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ["id", "text", "marks", "order", "options"]


# ---------------------------------------------------------------------------
# Category / Test
# ---------------------------------------------------------------------------
class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class TestListSerializer(serializers.ModelSerializer):
    category = serializers.StringRelatedField()
    question_count = serializers.IntegerField(source="questions.count", read_only=True)

    class Meta:
        model = Test
        fields = ["id", "title", "description", "category", "duration_minutes", "is_active", "question_count"]


class TestAdminSerializer(serializers.ModelSerializer):
    """Full detail view for admins, including correct answers."""

    questions = QuestionAdminSerializer(many=True, read_only=True)

    class Meta:
        model = Test
        fields = [
            "id", "category", "title", "description", "duration_minutes",
            "is_active", "created_by", "created_at", "questions",
        ]
        read_only_fields = ["created_by", "created_at"]


class TestTakeSerializer(serializers.ModelSerializer):
    """What a student receives once they START an attempt — no correct answers."""

    questions = QuestionPublicSerializer(many=True, read_only=True)

    class Meta:
        model = Test
        fields = ["id", "title", "duration_minutes", "questions"]


# ---------------------------------------------------------------------------
# Attempts / Answers
# ---------------------------------------------------------------------------
class AnswerSubmitSerializer(serializers.Serializer):
    question_id = serializers.IntegerField()
    option_id = serializers.IntegerField(allow_null=True, required=False)


class AttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attempt
        fields = ["id", "user", "test", "started_at", "submitted_at", "score", "is_completed"]
        read_only_fields = fields


class AnswerResultSerializer(serializers.ModelSerializer):
    """Only shown AFTER an attempt is finished — reveals correctness then."""

    question_text = serializers.CharField(source="question.text")
    selected_option_text = serializers.SerializerMethodField()
    correct_option_text = serializers.SerializerMethodField()
    is_correct = serializers.SerializerMethodField()

    class Meta:
        model = AnswerSubmission
        fields = ["question_text", "selected_option_text", "correct_option_text", "is_correct"]

    def get_selected_option_text(self, obj):
        return obj.selected_option.text if obj.selected_option else None

    def get_correct_option_text(self, obj):
        correct = obj.question.options.filter(is_correct=True).first()
        return correct.text if correct else None

    def get_is_correct(self, obj):
        return bool(obj.selected_option and obj.selected_option.is_correct)

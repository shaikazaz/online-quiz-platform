from django.contrib import admin

from .models import AnswerSubmission, Attempt, Category, Option, Question, Test


class OptionInline(admin.TabularInline):
    model = Option
    extra = 4


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 1
    show_change_link = True


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "duration_minutes", "is_active", "created_at"]
    list_filter = ["category", "is_active"]
    search_fields = ["title"]
    inlines = [QuestionInline]

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["text", "test", "marks", "negative_marks"]
    list_filter = ["test"]
    search_fields = ["text"]
    inlines = [OptionInline]


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ["user", "test", "score", "is_completed", "started_at"]
    list_filter = ["test", "is_completed"]
    readonly_fields = ["user", "test", "started_at", "submitted_at", "score"]


admin.site.register(AnswerSubmission)

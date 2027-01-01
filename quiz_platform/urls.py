from django.conf import settings
from django.contrib import admin
from django.http import FileResponse
from django.urls import include, path


def website(request):
    """Return the one-page website that uses this API."""
    page = settings.BASE_DIR / "frontend" / "index.html"
    return FileResponse(page.open("rb"), content_type="text/html")


urlpatterns = [
    path("", website),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/quizzes/", include("quizzes.urls")),
]

from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenRefreshView
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework.permissions import AllowAny

schema_view = get_schema_view(
    openapi.Info(
        title="Finance Dashboard API",
        default_version='v1',
        description=(
            "Finance Data Processing & Access Control Backend\n\n"
            "**Roles:**\n"
            "- `viewer` — Read-only (records + dashboard)\n"
            "- `analyst` — Read + analytics insights\n"
            "- `admin` — Full CRUD on records and user management\n\n"
            "**Auth:** Bearer JWT — get token via `POST /api/auth/login/`\n\n"
            "**Demo accounts (after seeding):**\n"
            "- admin@finance.com / admin123\n"
            "- analyst@finance.com / analyst123\n"
            "- viewer@finance.com / viewer123"
        ),
    ),
    public=True,
    permission_classes=[AllowAny],
)

urlpatterns = [
    path('admin/',                       admin.site.urls),
    path('api/auth/',                    include('apps.users.urls')),
    path('api/auth/token/refresh/',      TokenRefreshView.as_view(),  name='token_refresh'),
    path('api/transactions/',            include('apps.transactions.urls')),
    path('api/dashboard/',               include('apps.dashboard.urls')),
    path('docs/',  schema_view.with_ui('swagger', cache_timeout=0), name='docs'),
    path('redoc/', schema_view.with_ui('redoc',   cache_timeout=0), name='redoc'),
]

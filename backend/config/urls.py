"""Rotas: admin do Django, a API em /api/ e a documentação em /api/docs/ (Swagger)."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from core.views import MunicipioViewSet
from indicadores.views import AgregadosView, IndicadorViewSet, RankingView

router = DefaultRouter()
router.register("municipios", MunicipioViewSet)
router.register("indicadores", IndicadorViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(router.urls)),
    path("api/agregados/", AgregadosView.as_view(), name="agregados"),
    path("api/ranking/", RankingView.as_view(), name="ranking"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

# URL inexistente em /api/ responde no mesmo formato de erro da API (ver core/api.py).
handler404 = "core.api.rota_inexistente"

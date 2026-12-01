"""Configurações do backend. Tudo que muda entre ambientes vem de variáveis de ambiente (.env)."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173"]),
)
environ.Env.read_env(REPO_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",  # unaccent na busca de municípios, ArrayAgg nos recortes
    # terceiros
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "corsheaders",
    # projeto
    "core",
    "indicadores",
    "ingestao",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # CSS/JS do admin servidos pelo próprio Django no container
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# DATABASE_URL=postgres://usuario:senha@host:porta/banco
DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Recife"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Diretório de cache dos arquivos brutos baixados pelo ETL (fora do git)
DATA_RAW_DIR = Path(env("DATA_RAW_DIR", default=str(REPO_DIR / "data" / "raw")))
# Dados já processados, versionados no git: plano B se as fontes estiverem fora do ar (manage.py snapshot)
DATA_SNAPSHOT_DIR = Path(env("DATA_SNAPSHOT_DIR", default=str(REPO_DIR / "data" / "snapshot")))

# API somente leitura e pública: dados abertos do INEP e do IBGE, sem autenticação.
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "core.api.Paginacao",
    "EXCEPTION_HANDLER": "core.api.tratar_excecao",
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_AUTHENTICATION_CLASSES": [],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Indicadores PE",
    "DESCRIPTION": "Indicadores educacionais (INEP) e demográficos (IBGE) dos municípios de Pernambuco.",
    "VERSION": "0.1.0",
    # o hook padrão converte os enums em componentes; o nosso documenta as respostas de erro
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "core.schema.documentar_erros",
    ],
}

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")

# Log da ingestão: console + arquivo rotativo. O histórico estruturado de cada carga fica em `execucao_etl`;
# o arquivo guarda o detalhe (tabelas tocadas, tracebacks de falha).
LOG_DIR = Path(env("LOG_DIR", default=str(REPO_DIR / "logs")))
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simples": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simples"},
        "arquivo_ingestao": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "ingestao.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "formatter": "simples",
        },
    },
    "loggers": {
        "ingestao": {"handlers": ["console", "arquivo_ingestao"], "level": "INFO", "propagate": False},
    },
}

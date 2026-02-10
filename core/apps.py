from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        # Trigger initial ingestion asynchronously on startup (idempotent).
        try:
            from .tasks import ingest_initial_data

            ingest_initial_data.delay()
        except Exception:
            # Avoid breaking startup if Celery/Redis is not ready.
            pass


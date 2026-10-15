from django.apps import AppConfig


class AuditoriaConfig(AppConfig):
    name = "apps.auditoria"
    label = "auditoria"
    verbose_name = "Bitácora de auditoría"

    def ready(self):
        from apps.auditoria import senales  # noqa: F401

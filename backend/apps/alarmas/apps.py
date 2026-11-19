from django.apps import AppConfig


class AlarmasConfig(AppConfig):
    name = "apps.alarmas"
    label = "alarmas"
    verbose_name = "Alarmas y eventos"

    def ready(self):
        from apps.alarmas import senales  # noqa: F401

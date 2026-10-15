from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "apps.core"
    label = "core"
    verbose_name = "Núcleo compartido"

    def ready(self):
        # Registra cómo se autentica cada ruta en la documentación de la API.
        from apps.core import esquema  # noqa: F401

from django.apps import AppConfig


class DemoConfig(AppConfig):
    """Datos de demostración. Va aparte porque conoce todos los módulos y ninguno debe depender de él."""

    name = "apps.demo"
    label = "demo"
    verbose_name = "Datos de demostración"

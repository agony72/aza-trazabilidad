"""Respaldo de la base: qué copias se conservan y qué hace el comando."""

from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from apps.core import respaldo


def usar_base(monkeypatch, **datos):
    monkeypatch.setattr(respaldo, "configuracion_base", lambda: datos)


def copias_diarias(desde, dias):
    return [respaldo.nombre_respaldo(desde - timedelta(days=d)) for d in range(dias)]


def test_un_anio_de_copias_diarias_deja_7_diarias_4_semanales_y_12_mensuales():
    hoy = datetime(2026, 12, 5, 2, 0)
    nombres = copias_diarias(hoy, 400)
    conservar = respaldo.copias_a_conservar(nombres)

    fechas = sorted(respaldo.fecha_de(n) for n in conservar)
    ultimos_7 = {(hoy - timedelta(days=d)).date() for d in range(7)}
    assert ultimos_7 <= {f.date() for f in fechas}
    assert len({f.isocalendar()[:2] for f in fechas}) >= 4
    assert len({(f.year, f.month) for f in fechas}) == 12
    # 7 diarias, más las semanas y meses que no caen dentro de esos 7 días.
    assert len(conservar) < 7 + 4 + 12


def test_varias_copias_el_mismo_dia_se_queda_la_mas_reciente():
    nombres = [
        respaldo.nombre_respaldo(datetime(2026, 12, 5, 2, 0)),
        respaldo.nombre_respaldo(datetime(2026, 12, 5, 14, 30)),
    ]
    assert respaldo.copias_a_conservar(nombres, diarias=1, semanales=0, mensuales=0) == {"aza_2026-12-05_1430.dump"}


def test_archivos_ajenos_no_se_borran():
    nombres = ["notas.txt", "aza_mal_nombre.dump", respaldo.nombre_respaldo(datetime(2026, 1, 1))]
    conservar = respaldo.copias_a_conservar(nombres, diarias=0, semanales=0, mensuales=0)
    assert {"notas.txt", "aza_mal_nombre.dump"} <= conservar


def test_rotar_borra_solo_las_que_sobran(tmp_path):
    hoy = datetime(2026, 12, 5, 2, 0)
    for nombre in copias_diarias(hoy, 60):
        (tmp_path / nombre).write_bytes(b"x")
    (tmp_path / "notas.txt").write_text("no tocar")

    borradas = respaldo.rotar(tmp_path)

    quedan = {archivo.name for archivo in tmp_path.iterdir()}
    assert "notas.txt" in quedan
    assert not set(borradas) & quedan
    assert len(quedan) + len(borradas) == 61


def test_el_comando_crea_la_copia_y_rota(tmp_path, monkeypatch):
    usar_base(monkeypatch, ENGINE="django.db.backends.postgresql", NAME="aza", USER="aza_app")
    llamadas = []

    def pg_dump_falso(comando, **opciones):
        llamadas.append(comando)
        Path(comando[comando.index("--file") + 1]).write_bytes(b"respaldo")

    monkeypatch.setattr(respaldo, "buscar_pg_dump", lambda: "pg_dump")
    monkeypatch.setattr(respaldo.subprocess, "run", pg_dump_falso)
    # Una copia por mes de enero a noviembre, más una de 2020: con la nueva de hoy son 13 meses.
    for mes in range(1, 12):
        (tmp_path / respaldo.nombre_respaldo(datetime(2026, mes, 1))).write_bytes(b"x")
    vieja = tmp_path / respaldo.nombre_respaldo(datetime(2020, 1, 1))
    vieja.write_bytes(b"x")
    salida = StringIO()

    call_command("respaldar_base", "--carpeta", str(tmp_path), stdout=salida)

    assert "--format=custom" in llamadas[0]
    assert not vieja.exists()
    assert not list(tmp_path.glob("*.parcial"))
    assert len(list(tmp_path.glob("aza_*.dump"))) == 12
    assert "Copia creada" in salida.getvalue()


def test_el_comando_rechaza_sqlite(tmp_path, monkeypatch):
    usar_base(monkeypatch, ENGINE="django.db.backends.sqlite3")
    with pytest.raises(CommandError, match="solo funciona con PostgreSQL"):
        call_command("respaldar_base", "--carpeta", str(tmp_path))


def test_el_comando_avisa_si_falta_pg_dump(tmp_path, monkeypatch):
    usar_base(monkeypatch, ENGINE="django.db.backends.postgresql", NAME="aza", USER="aza_app")

    def sin_pg_dump():
        raise FileNotFoundError("No se encontró pg_dump.")

    monkeypatch.setattr(respaldo, "buscar_pg_dump", sin_pg_dump)
    with pytest.raises(CommandError, match="No se encontró pg_dump"):
        call_command("respaldar_base", "--carpeta", str(tmp_path))


def test_el_comando_rechaza_una_hora_mal_escrita(tmp_path, monkeypatch):
    usar_base(monkeypatch, ENGINE="django.db.backends.postgresql", NAME="aza", USER="aza_app")
    with pytest.raises(CommandError, match="formato HH:MM"):
        call_command("respaldar_base", "--carpeta", str(tmp_path), "--cada-dia-a-las", "las dos")

"""Lanzador local para PowerShell. No realiza escrituras en la aplicación."""

import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

SCRIPT = Path(__file__).with_name("migaraje.js")
OUT = SCRIPT.parent / "results"
IMAGE = "grafana/k6:2.4.0"
FRONTEND = "migaraje-frontend-production"


def run(profile, docker, email, password):
    # No heredar otro destino, depuración HTTP ni configuración de salida de k6.
    env = {
        k: v for k, v in os.environ.items() if not k.upper().startswith(("MG_", "K6_"))
    }
    env.update(
        BASE_URL="http://127.0.0.1" if docker else "http://127.0.0.1:8081",
        MG_PROFILE=profile,
        MG_EMAIL=email,
        MG_PASSWORD=password,
    )
    args = ["run", "--quiet", "--no-usage-report", "-"]
    if docker:
        # Usa el puerto 80 interno del Nginx local. Las variables se pasan por
        # nombre y el script se envía por stdin, sin montar el repositorio.
        cmd = [
            "docker",
            "run",
            "--rm",
            "-i",
            "--network",
            "container:" + FRONTEND,
            "-e",
            "MG_EMAIL",
            "-e",
            "MG_PASSWORD",
            "-e",
            "MG_PROFILE",
            "-e",
            "BASE_URL",
            IMAGE,
            *args,
        ]
    else:
        cmd = ["k6", *args]
    print(f"Ejecutando {profile} en local…", flush=True)
    result = subprocess.run(
        cmd, check=False, input=SCRIPT.read_bytes(), env=env, stdout=subprocess.PIPE
    )
    if not result.stdout.strip():
        raise SystemExit(result.returncode or "k6 no generó un informe.")
    try:
        report = json.loads(result.stdout)
    except ValueError:
        raise SystemExit(
            "Salida inesperada de k6. Revisa la versión y los mensajes."
        ) from None
    if report.get("profile") != profile or report.get("target") != "local":
        raise SystemExit("Resumen de k6 no reconocido.")
    OUT.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output = OUT / f"{profile}-{stamp}.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Fase        VUs    Pet.     RPS     p95 ms   p99 ms   Fallos    5xx")
    for row in report["phases"]:
        print(
            f"{row['phase']:11} {row['vus']:3} {row['requests']:7} "
            f"{row['rps']!s:>7} {row['p95_ms']!s:>10} "
            f"{row['p99_ms']!s:>8} {row['failures']:7} {row['http_5xx']:6}"
        )
    print("Resumen:", output)
    if result.returncode or not report["thresholds_ok"]:
        print("Prueba interrumpida o con umbrales incumplidos.", file=sys.stderr)
        raise SystemExit(result.returncode or 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docker", action="store_true", help="Usar la imagen de k6")
    parser.add_argument(
        "--suite", action="store_true", help="Añadir cuatro fases tras el smoke"
    )
    opts = parser.parse_args()
    tool = "docker" if opts.docker else "k6"
    if not shutil.which(tool):
        raise SystemExit(f"No se encuentra {tool}. Consulta tests/load/README.md.")
    if not sys.stdin.isatty():
        raise SystemExit("Usa una terminal interactiva para proteger la contraseña.")
    email = input("Correo de la cuenta local de prueba: ").strip()
    password = getpass.getpass("Contraseña (oculta): ")
    if not email or not password:
        raise SystemExit("Faltan credenciales.")
    run("smoke", opts.docker, email, password)
    if opts.suite:
        run("suite", opts.docker, email, password)


if __name__ == "__main__":
    main()

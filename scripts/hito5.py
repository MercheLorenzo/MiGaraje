"""Operación externa de MiGaraje H5 desde el equipo de la autora, Python 3.11+."""

import argparse
import base64
import getpass
import gzip
import ipaddress
import json
import os
import re
import secrets
import subprocess as sp
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

import hito4 as h4
from h5_report import write_report

ROOT = h4.ROOT
LOCAL = ROOT / ".h5-local"
K6 = "grafana/k6:2.4.0"
DEFAULT = "00000000"
require = h4.require


def utc():
    return datetime.now(UTC).isoformat(timespec="seconds")


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def aws(*args):
    return h4.aws(*args)


def runcmd(*args):
    return sp.run(
        args,
        check=False,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def ssm(instance, document, op, trial=DEFAULT, part=0):
    require(
        re.fullmatch("migaraje-h4-release-h5-[a-f0-9]{12}", document),
        "Documento incorrecto",
    )
    require(
        re.fullmatch("[a-f0-9]{8}", trial) and 0 <= part < 1000,
        "Identificador incorrecto",
    )
    payload = {
        "InstanceIds": [instance],
        "DocumentName": document,
        "TimeoutSeconds": 90,
        "Parameters": {"Operation": [op], "Trial": [trial], "Part": [str(part)]},
    }
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "h5.json"
        save(file, payload)
        job = aws("ssm", "send-command", "--cli-input-json", "file://" + str(file))
    cid = job["Command"]["CommandId"]
    end = time.monotonic() + 800
    while time.monotonic() < end:
        time.sleep(2)
        result = runcmd(
            "aws",
            "ssm",
            "get-command-invocation",
            "--instance-id",
            instance,
            "--command-id",
            cid,
            "--region",
            h4.REGION,
            "--output",
            "json",
            "--no-cli-pager",
        )
        if result.returncode:
            if "InvocationDoesNotExist" in result.stderr:
                continue
            raise SystemExit(
                "No se pudo consultar SSM. Revisa la sesión AWS y Run Command."
            )
        row = json.loads(result.stdout)
        if row["Status"] in ("Pending", "InProgress", "Delayed", "Cancelling"):
            continue
        require(
            row["Status"] == "Success" and row["ResponseCode"] == 0,
            f"SSM {op} terminó con {row['Status']}. Consulta Run Command, orden {cid}.",
        )
        return json.loads(row["StandardOutputContent"])
    raise SystemExit(
        "Tiempo de SSM agotado. Comprueba Run Command antes de reintentar."
    )


def target():
    instance = h4.tf("instance_id")
    doc = h4.tf("h5_document")
    require(
        re.fullmatch("i-[a-f0-9]{17}", instance), "Se esperaba una EC2 del estado cd."
    )
    item = aws("ec2", "describe-instances", "--instance-ids", instance)["Reservations"][
        0
    ]["Instances"][0]
    tags = {t["Key"]: t["Value"] for t in item["Tags"]}
    require(
        tags.get("Name") == "migaraje-h4-ec2"
        and tags.get("Project") == "migaraje"
        and item["State"]["Name"] == "running"
        and item["MetadataOptions"]["HttpTokens"] == "required",
        "Revisa las etiquetas, la instancia o IMDSv2.",
    )
    sg = h4.tf("security_group_id")
    require([g["GroupId"] for g in item["SecurityGroups"]] == [sg], "Grupo inesperado")
    rules = aws("ec2", "describe-security-groups", "--group-ids", sg)["SecurityGroups"][
        0
    ]["IpPermissions"]
    sys.path.insert(0, str(ROOT / "deploy"))
    from pipeline import check_ingress

    check_ingress(rules, True)
    ip = ipaddress.IPv4Address(item["PublicIpAddress"])
    require(ip.is_global, "La IPv4 no es pública")
    meta = {
        "url": "https://" + str(ip),
        "region": h4.REGION,
        "az": item["Placement"]["AvailabilityZone"],
        "instance_type": item["InstanceType"],
        "ingress_tcp_ipv4": [80, 443],
    }
    return instance, doc, meta


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(base, path, body=None, token=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(
        base + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers,
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=12) as res:
            data = res.read()
            value = b"MiGaraje" in data if path == "/" else json.loads(data)
            return res.status, value, res.headers.get("X-MiGaraje-Release")
    except HTTPError as exc:
        return exc.code, None, exc.headers.get("X-MiGaraje-Release")


def smoke(meta, sha):
    checks = {}
    release = None
    for route in [
        "/",
        "/health",
        "/health/live",
        "/health/ready",
        "/api/auth/me",
        "/api/vehicles",
    ]:
        code, body, marker = request(meta["url"], route)
        expect = 401 if route.startswith("/api") else 200
        require(
            code == expect
            and (
                expect == 401
                or (body is True if route == "/" else body.get("status") == "ok")
            ),
            f"Revisa {route} (HTTP {code}).",
        )
        require(
            marker
            and re.fullmatch("(?:blue|green)-" + sha, marker)
            and release in (None, marker),
            "El SHA público o el color no coincide con la versión esperada.",
        )
        release = marker
        checks[route] = code
    meta.update(release=release, checked_utc=utc(), http=checks)
    print(meta["url"], release, "HTTPS OK. Salud 200, rutas protegidas 401.")


def credentials():
    require(sys.stdin.isatty(), "Usa PowerShell interactivo.")
    email = (
        input("Cuenta sintética exclusiva (alias aleatorio @example.com): ")
        .strip()
        .lower()
    )
    require(
        re.fullmatch(r"[a-z0-9._+-]{3,55}@example\.com", email),
        "Usa una cuenta ficticia @example.com.",
    )
    password = getpass.getpass("Contraseña exclusiva de prueba (oculta): ")
    require(14 <= len(password) <= 100, "Usa de 14 a 100 caracteres.")
    return email, password


def dataset(base, auth, create):
    login = {"email": auth[0], "password": auth[1]}
    code, data, _ = request(base, "/api/auth/login", login)
    if code == 401 and create:
        code, data, _ = request(
            base, "/api/auth/register", dict(login, full_name="Usuario Demo Hito 5")
        )
    require(
        code in (200, 201) and data["user"]["role"] == "user",
        "Revisa la cuenta de demostración.",
    )
    token = data["token"]

    def api(route, body=None):
        code, value, _ = request(base, "/api/" + route, body, token)
        require(
            code in ((200, 201) if body else (200,)), f"{route} ha devuelto HTTP {code}"
        )
        return value

    items = api("vehicles")
    if not items and create:
        api(
            "vehicles",
            {
                "brand": "Toyota",
                "model": "Corolla",
                "current_mileage": 45000,
                "year": 2022,
                "fuel_type": "hybrid",
                "nickname": "Vehículo Demo AWS",
            },
        )
        items = api("vehicles")
    require(
        len(items) == 1
        and all(
            items[0].get(k) == v
            for k, v in {
                "brand": "Toyota",
                "model": "Corolla",
                "year": 2022,
                "current_mileage": 45000,
            }.items()
        ),
        "Se necesita una cuenta independiente con el Toyota de prueba. Usa seed.",
    )
    stats = api("statistics/summary")
    if stats["maintenance_count"] == 0 and create:
        api(
            "maintenances",
            {
                "vehicle_id": items[0]["id"],
                "date": "2026-12-17",
                "maintenance_type": "oil_change",
                "description": "Cambio de aceite de demostración",
                "cost": 90,
                "mileage": 45000,
            },
        )
        stats = api("statistics/summary")
    require(
        stats["vehicle_count"] == stats["maintenance_count"] == 1
        and stats["total_cost"] == 90,
        "Dataset distinto. No se han borrado datos. Revisa la cuenta.",
    )
    print(
        "GET autenticado 200. Un Toyota Corolla, 45.000 km y un mantenimiento de 90 €."
    )


def k6(profile, url, auth, trial, path):
    env = {
        k: v for k, v in os.environ.items() if not k.upper().startswith(("MG_", "K6_"))
    }
    settings = {
        "MG_EMAIL": auth[0],
        "MG_PASSWORD": auth[1],
        "BASE_URL": url,
        "MG_CONFIRM_PUBLIC": url,
        "MG_PROFILE": profile,
        "MG_TRIAL": trial,
        "MG_SMOKE_S": "12",
        "MG_BASE_S": "30",
        "MG_LOAD_S": "45",
        "MG_STRESS_S": "30",
        "MG_BASE_VUS": "1",
        "MG_LOAD_VUS": "3",
        "MG_STRESS_VUS": "6",
        "MG_PAUSE_MS": "500",
        "MG_TIMEOUT_S": "4",
    }
    flags = [x for key in settings for x in ("-e", key)]
    name = "migaraje-h5-" + trial + "-" + profile
    print("k6", profile, "en marcha. Ctrl+C para interrumpir.", flush=True)
    try:
        result = sp.run(
            [
                "docker",
                "run",
                "--rm",
                "--name",
                name,
                "-i",
                *flags,
                K6,
                "run",
                "--quiet",
                "--no-usage-report",
                "-",
            ],
            check=False,
            input=(ROOT / "tests/load/migaraje.js").read_bytes(),
            env=env | settings,
            capture_output=True,
            timeout=210 if profile == "suite" else 60,
        )
    except (KeyboardInterrupt, sp.TimeoutExpired):
        runcmd("docker", "stop", "-t", "3", name)
        raise
    if not result.stdout.strip():
        raise SystemExit(
            "Sin informe k6. Revisa Docker, la versión, el destino y la conectividad."
        )
    report = json.loads(result.stdout)
    require(
        report["profile"] == profile and report["target"] == "https",
        "Destino inesperado.",
    )
    require(
        all(v.encode() not in result.stdout for v in auth), "Resumen no publicable."
    )
    save(path / (profile + ".json"), report)
    for row in report["phases"]:
        print(
            row["phase"],
            row["requests"],
            "lecturas",
            row["rps"],
            "RPS",
            row["failures"],
            "fallos",
        )
    return result.returncode == 0 and report["thresholds_ok"] and not report["aborted"]


def download(instance, doc, path):
    trial = path.name
    count = ssm(instance, doc, "Collect", trial)["parts"]
    require(1 <= count <= 40, "Tamaño de muestreo inesperado")
    text = "".join(
        ssm(instance, doc, "Page", trial, i)["content"] for i in range(count)
    )
    data = json.loads(gzip.decompress(base64.b64decode(text, validate=True)))
    require(
        data["trial"] == trial
        and data["release"] == read(path / "contexto.json")["release"],
        "Muestras de otra ejecución o versión.",
    )
    save(path / "ec2.json", data)


def load_test(instance, doc, meta, sha, args):
    require(
        args.confirm == meta["url"],
        "Vuelve a confirmar la URL propia que muestra check.",
    )
    require(
        re.fullmatch(r"[\wáéíóúÁÉÍÓÚñÑ .,-]{3,70}", args.client),
        "Ubicación genérica sin datos personales.",
    )
    require(
        args.minutes >= 5 and args.minutes <= 180,
        "Se necesitan entre 5 y 180 minutos de margen.",
    )
    require(
        runcmd("docker", "image", "inspect", K6, "--format", "{{.Id}}").returncode == 0,
        "Ejecuta docker pull grafana/k6:2.4.0 antes de comenzar.",
    )
    auth = credentials()
    dataset(meta["url"], auth, False)
    trial = secrets.token_hex(4)
    path = LOCAL / trial
    path.mkdir(parents=True, exist_ok=False)
    print("Identificador del ensayo:", trial, flush=True)
    meta.update(
        trial=trial,
        client=args.client,
        started=utc(),
        k6=K6,
        margin_min=args.minutes,
        state="interrumpida",
        post_check=False,
    )
    save(path / "contexto.json", meta)
    deadline = time.monotonic() + args.minutes * 60
    info = ssm(instance, doc, "Start", trial)
    require(
        info["release"] == meta["release"] and info["sampling"], "Muestreo incorrecto"
    )
    require(
        re.fullmatch(r"[0-9]{1,24}-[0-9]{1,5}", info["cd"]),
        "Identificador de CD incorrecto",
    )
    meta["cd"] = info["cd"]
    save(path / "contexto.json", meta)
    try:
        require(deadline - time.monotonic() > 60, "Margen insuficiente")
        passed = k6("smoke", meta["url"], auth, trial, path)
        if passed:
            before_suite = dict(meta)
            smoke(before_suite, sha)
            require(
                before_suite["release"] == meta["release"],
                "El color cambió antes de la suite.",
            )
            require(
                deadline - time.monotonic() > 220,
                "Margen de tiempo insuficiente para la suite.",
            )
            passed = k6("suite", meta["url"], auth, trial, path)
        meta["state"] = "completa" if passed else "fallida o interrumpida"
        check = dict(meta)
        smoke(check, sha)
        meta["post_check"] = check["release"] == meta["release"]
    finally:
        meta["ended"] = utc()
        save(path / "contexto.json", meta)
        print("Recogiendo muestras. Si falla, usa collect --trial", trial)
        download(instance, doc, path)
        ok = write_report(path)
    require(ok, "Conserva el informe parcial y revisa sus avisos antes de repetir.")


def evidence(path, ci, start, end):
    """Verificar pruebas de Actions sin escribir el registro bruto ni consultar AWS."""
    meta = read(path / "contexto.json")
    require(re.fullmatch(r"[1-9][0-9]{0,20}", ci), "Revisa el identificador de CI.")
    color, sha = meta["release"].split("-")
    cd, attempt = meta["cd"].split("-")
    begin = datetime.strptime(start, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)
    finish = datetime.strptime(end, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)
    require(finish > begin, "El fin de evaluación debe ser posterior al inicio.")
    a = h4.api("/actions/runs/" + ci)
    b = h4.api(f"/actions/runs/{cd}/attempts/{attempt}")
    require(
        a["path"] == ".github/workflows/ci.yml"
        and a["event"] == "push"
        and a["head_branch"] == "main"
        and a["head_sha"] == sha
        and b["path"] == ".github/workflows/cd.yml"
        and b["event"] == "workflow_run"
        and a["conclusion"] == b["conclusion"] == "success",
        "Las ejecuciones no corresponden a este despliegue.",
    )
    log = h4.run("gh", "run", "view", cd, "--attempt", attempt, "--log", "-R", h4.REPO)
    require(
        all(
            s in log
            for s in (
                f"/actions/runs/{ci})",
                "terraform plan -detailed-exitcode = 0",
                "solo TCP 80/443 IPv4",
                "HEALTH_OK frontend gateway live ready auth401 services=7",
                f"DEPLOYED {color} {sha} ",
            )
        ),
        "Revisa el intento, el SHA, la auditoría y el vínculo CI/CD en GitHub.",
    )
    base = "https://github.com/" + h4.REPO
    outfile = path / "publicar/DESPLIEGUE.md"
    require(
        (path / "publicar/README.md").is_file(), "Primero genera el informe de carga."
    )
    text = f"""# MiGaraje · Despliegue público y evaluación

La ventana de evaluación prevista por la autora va de **{start} a {end}** (UTC). La comprobación de {meta["checked_utc"]} acredita un punto de la prueba. Para acreditar el resto del intervalo hay que conservar las comprobaciones y la hora real de retirada.

| Comprobación | Resultado |
|---|---|
| Versión de la prueba | [{sha}]({base}/commit/{sha}) · {color} |
| Origen | [CI {ci}]({base}/actions/runs/{ci}) · push a main |
| Entrega | [CD {cd} · intento {attempt}]({base}/actions/runs/{cd}/attempts/{attempt}) |
| Auditoría | Terraform sin diferencias · TCP 80 y 443 IPv4 |
| Aplicación | Siete servicios verificados en CD · [comprobación HTTPS](contexto.json) |
| Dirección durante la prueba | `{meta["url"]}` · puede reasignarse tras la retirada |
| Entorno | {meta["instance_type"]} en {meta["az"]} · SSM para administración |

[Resultados y muestras por fase](README.md) · [Procedimiento de evaluación y retirada](../../../HITO5_AWS.md)

El laboratorio emplea una EC2 con IPv4 automática y dos discos EBS. El puerto 80 sirve el desafío del certificado. El tráfico de aplicación entra por 443. La carga tiene concurrencia, duración y umbrales de parada limitados. La retirada de recursos se hace por separado, tras la evaluación.
"""
    outfile.write_text(text, encoding="utf-8")
    print("Despliegue:", outfile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    for op in ["ready", "check", "seed", "url", "close"]:
        sub.add_parser(op)
    sub.add_parser("enable").add_argument(
        "--accept-le-tos", required=True, action="store_true"
    )
    sub.add_parser("quiesce").add_argument("--confirm-instance", required=True)
    for op in ("collect", "report"):
        sub.add_parser(op).add_argument("--trial", required=True)
    record = sub.add_parser("evidence")
    for key in ("--trial", "--ci", "--from-utc", "--until-utc"):
        record.add_argument(key, required=True)
    load = sub.add_parser("load")
    load.add_argument("--confirm", required=True)
    load.add_argument("--client", required=True)
    load.add_argument("--minutes", required=True, type=int)
    args = parser.parse_args()
    if args.op in ("collect", "report", "evidence"):
        require(re.fullmatch("[a-f0-9]{8}", args.trial), "Ensayo inválido")
        path = LOCAL / args.trial
        require((path / "contexto.json").is_file(), "Falta el contexto local")
        if args.op == "evidence":
            evidence(path, args.ci, args.from_utc, args.until_utc)
            return
        if args.op == "collect":
            instance, doc, _ = target()
            download(instance, doc, path)
        require(write_report(path), "Evidencia incompleta. Revisa el informe.")
        return
    instance, doc, meta = target()
    if args.op == "url":
        print(meta["url"])
        return
    if args.op in ("ready", "close", "quiesce"):
        if args.op == "quiesce":
            require(args.confirm_instance == instance, "La instancia no coincide.")
            require(
                h4.run("gh", "variable", "get", "H4_ENABLED", "-R", h4.REPO) == "false",
                "Desactiva CD.",
            )
        print(ssm(instance, doc, args.op.capitalize()))
        return
    sha = h4.run("git", "rev-parse", "HEAD")
    require(
        re.fullmatch("[0-9a-f]{40}", sha) and sha == h4.api("/commits/main")["sha"],
        "Actualiza tu copia de main. La versión local no coincide.",
    )
    require(
        not h4.run(
            "git",
            "status",
            "--porcelain",
            "--",
            "scripts",
            "deploy",
            "tests/load",
            "infra/terraform/cd",
        ),
        "Hay cambios locales en los scripts o la infraestructura.",
    )
    if args.op == "enable":
        info = ssm(instance, doc, "Enable")
        require(
            info["release"].endswith("-" + sha)
            and meta["url"] == "https://" + info["ip"],
            "Revisa la IPv4 y el despliegue.",
        )
        print(info["certbot"])
        time.sleep(2)
    smoke(meta, sha)
    if args.op == "seed":
        dataset(meta["url"], credentials(), True)
    if args.op == "load":
        load_test(instance, doc, meta, sha, args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, sp.SubprocessError) as exc:
        sys.exit(
            f"Comprobación fallida ({type(exc).__name__}). Revisa la guía, el estado, TLS y el último paso."
        )

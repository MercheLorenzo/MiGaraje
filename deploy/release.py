"""Programa ejecutado por el documento SSM de MiGaraje. Nunca imprime secretos."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

SERVICES = (
    "vehicles-service",
    "maintenance-service",
    "maintenance-planning-service",
    "statistics-service",
    "gateway-service",
    "notifications-service",
    "frontend",
)
SECRETS = ("POSTGRES_PASSWORD", "JWT_SECRET", "INTERNAL_API_KEY")
PORTS = {"blue": 18081, "green": 28081}
STATE = Path("/opt/migaraje")
CONF = Path("/etc/nginx/conf.d/migaraje.conf")
ACTIVE = STATE / "worker/active"
PG = Path("/mnt/migaraje-data/postgres.image")
PREFIX = "ghcr.io/merchelorenzo/migaraje-"


def valid_manifest(data):
    images = data["images"]
    return (
        re.fullmatch("[a-f0-9]{40}", data["sha"])
        and set(images) == set(SERVICES)
        and all(re.fullmatch("sha256:[0-9a-f]{64}", v) for v in images.values())
    )


def require(ok):
    if not ok:
        raise ValueError("Comprobación fallida")


def atomic(path, content, mode=0o600):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.chmod(mode)
    tmp.replace(path)


def run(*args, env=None, stdin=None, timeout=480):
    # No devolver stdout/stderr de Docker, Alembic o Nginx a CloudTrail/Actions.
    return subprocess.run(
        args,
        check=True,
        input=stdin,
        env=env,
        timeout=timeout,
        text=True,
        capture_output=True,
    ).stdout.strip()


def probe(port, marker=None):
    base = f"http://127.0.0.1:{port}"
    with urlopen(base + "/", timeout=4) as res:
        require(res.status == 200 and b"MiGaraje" in res.read())
        if marker:
            require(res.headers.get("X-MiGaraje-Release") == marker)
    for check in ("live", "ready"):
        with urlopen(base + "/health/" + check, timeout=4) as res:
            require(json.load(res)["status"] == "ok")
    try:
        with urlopen(base + "/api/auth/me", timeout=4):
            raise ValueError("El Gateway permitió acceso anónimo")
    except HTTPError as exc:
        require(exc.code == 401)


def wait_proxy(marker):
    for _ in range(15):
        try:
            probe(8081, marker)
            return
        except (URLError, OSError, ValueError, KeyError):
            time.sleep(1)
    raise RuntimeError("Proxy sin respuesta válida")


def marker(version):
    return version["color"] + "-" + version["sha"]


def route(version):
    if version is None:
        CONF.unlink(missing_ok=True)
    else:
        port = PORTS[version["color"]]
        atomic(
            CONF,
            f"""server {{
    listen 127.0.0.1:8081;
    access_log off;
    add_header X-MiGaraje-Release {marker(version)} always;
    location / {{
        proxy_pass http://127.0.0.1:{port};
        proxy_set_header Host $host;
        proxy_http_version 1.1;
    }}
}}
""",
        )
    run("nginx", "-t")
    run("systemctl", "reload", "nginx")
    if version:
        wait_proxy(marker(version))


def compose(color, *args):
    env = os.environ.copy()
    if color == "db":
        file = "compose.db.yaml"
    else:
        file = "compose.production.yaml"
        env.update(COLOR=color, PORT=str(PORTS[color]))
    return run(
        "docker", "compose", "-p", "migaraje-" + color, "-f", file, *args, env=env
    )


def database():
    # Fijar una sola vez la imagen de infraestructura. Rotación aparte y con copia.
    if not PG.exists():
        run("docker", "pull", "postgres:17")
        digest = run(
            "docker",
            "image",
            "inspect",
            "postgres:17",
            "--format",
            "{{index .RepoDigests 0}}",
        ).split("@")[-1]
        require(re.fullmatch("sha256:[a-f0-9]{64}", digest))
        atomic(PG, "postgres@" + digest)
    pg_image = PG.read_text().strip()
    require(re.fullmatch("postgres@sha256:[a-f0-9]{64}", pg_image))
    os.environ["PG_IMAGE"] = pg_image
    compose(
        "db",
        "up",
        "-d",
        "--no-build",
        "--no-recreate",
        "--wait",
        "--wait-timeout",
        "100",
        "db",
    )
    compose("db", "run", "--rm", "--no-deps", "db-init")


def check_color(color):
    probe(PORTS[color])
    for name in SERVICES:
        service = "frontend-production" if name == "frontend" else name
        cid = compose(color, "ps", "-q", service)
        require(re.fullmatch("[0-9a-f]{12,64}", cid))
        require(
            run("docker", "inspect", "-f", "{{.State.Health.Status}}", cid) == "healthy"
        )


def rollout(data, root=STATE, active=ACTIVE):
    started = time.monotonic()
    current = root / "current.json"
    old = json.loads(current.read_text()) if current.exists() else None
    if old:
        require(valid_manifest(old) and old["color"] in PORTS)
        wait_proxy(marker(old))
    elif CONF.exists():
        raise RuntimeError("Revisar el estado tras una interrupción")
    color = "green" if old and old["color"] == "blue" else "blue"
    new = {k: data[k] for k in ("sha", "images", "run")}
    new["color"] = color
    print("CANDIDATE", color, data["sha"], flush=True)
    switched = False
    try:
        compose(color, "down", "--remove-orphans")
        compose(
            color,
            "up",
            "-d",
            "--no-build",
            "--pull",
            "never",
            "--wait",
            "--wait-timeout",
            "300",
            "frontend-production",
        )
        check_color(color)
        print("CANDIDATE_HEALTHY", flush=True)
        switched = True
        route(new)
        if data.get("simulate"):
            probe(8081, "simulated-invalid-release")
        check_color(color)
        wait_proxy(marker(new))
        if old:
            atomic(root / "previous.json", json.dumps(old))
        atomic(active, color, 0o644)
        atomic(current, json.dumps(new))
    except Exception:
        if switched:
            try:
                route(old)
                atomic(active, old["color"] if old else "", 0o644)
                print("ROLLBACK_OK" if old else "FIRST_RELEASE_REJECTED", flush=True)
            except Exception:
                print("ROLLBACK_FAILED", flush=True)
                raise  # Mantener ambos proyectos para diagnóstico.
        else:
            print("CANDIDATE_REJECTED", flush=True)
        compose(color, "down", "--remove-orphans")
        raise
    if old:
        time.sleep(5)
        try:
            compose(old["color"], "stop", "-t", "30")
        except Exception:
            print("OLD_SLOT_CLEANUP_REQUIRED", flush=True)
            raise
    print("HEALTH_OK", "frontend gateway live ready auth401 services=7", flush=True)
    print("DEPLOYED", color, new["sha"], int(time.monotonic() - started), flush=True)


def receive(run_id):
    import boto3

    require(re.fullmatch("[0-9]{1,24}-[0-9]{1,5}", run_id))
    ssm = boto3.client("ssm", region_name="eu-north-1")
    param = "/migaraje/h4/run/" + run_id
    raw = ssm.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    ssm.delete_parameter(Name=param)
    data = json.loads(raw)
    require(data["run"] == run_id and valid_manifest(data))
    require(re.fullmatch("[A-Za-z0-9-]+(?:\\[bot\\])?", data["actor"]))
    require(all(re.fullmatch("[a-f0-9]{64}", data[key]) for key in SECRETS))
    require(len({data[key] for key in SECRETS}) == 3)
    return data


def main(run_id):
    os.umask(0o077)
    data = receive(run_id)
    print("PAYLOAD_OK", flush=True)
    with tempfile.TemporaryDirectory(dir="/run") as tmp:
        env = dict(os.environ, DOCKER_CONFIG=tmp)
        run(
            "docker",
            "login",
            "ghcr.io",
            "-u",
            data["actor"],
            "--password-stdin",
            stdin=data.pop("token"),
            env=env,
        )
        for key in SERVICES:
            digest = data["images"][key]
            os.environ[key.upper().replace("-", "_") + "_DIGEST"] = digest
            run("docker", "pull", PREFIX + key + "@" + digest, env=env)
    print("PULL_OK", flush=True)
    for key in SECRETS:
        os.environ[key] = data.pop(key)
    database()
    print("DATABASE_OK", flush=True)
    rollout(data)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:  # noqa: BLE001 - omitir mensajes con datos privados.
        print("FAILED", type(exc).__name__, flush=True)
        sys.exit(1)

"""Documento SSM del operador H5, sin entradas de código ni secretos de aplicación."""

import base64
import gzip
import ipaddress
import json
import re
import subprocess as sp
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen

BASE = Path("/run/migaraje-h5")
CURRENT = Path("/opt/migaraje/current.json")
SITE = Path("/etc/nginx/conf.d/migaraje-h5.conf")
WEBROOT = "/var/www/migaraje-acme"
PAGE = 16000
SERVICES = (
    "frontend-production",
    "gateway-service",
    "vehicles-service",
    "maintenance-service",
    "maintenance-planning-service",
    "statistics-service",
    "notifications-service",
)
PHASES = ("smoke", "baseline", "load", "stress", "recovery")


def run(*cmd, timeout=15):
    return sp.run(
        cmd, check=True, capture_output=True, timeout=timeout, text=True
    ).stdout.strip()


def release():
    current = json.loads(CURRENT.read_text())
    if current["color"] not in ("blue", "green") or not re.fullmatch(
        "[a-f0-9]{40}", current["sha"]
    ):
        raise ValueError("release")
    return current["color"] + "-" + current["sha"]


def ip_address():
    base = "http://169.254.169.254/latest/"
    req = Request(
        base + "api/token",
        method="PUT",
        headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"},
    )
    with urlopen(req, timeout=3) as res:
        token = res.read().decode()
    req = Request(
        base + "meta-data/public-ipv4", headers={"X-aws-ec2-metadata-token": token}
    )
    with urlopen(req, timeout=3) as res:
        ip = ipaddress.IPv4Address(res.read().decode().strip())
    if not ip.is_global:
        raise ValueError("IPv4")
    return str(ip)


def nginx(ip, tls):
    # Sin redirección de tráfico HTTP ni reenvío fuera del proxy de H4.
    acme = """server {
    listen 80 default_server;
    server_name _;
    access_log off;
    location ^~ /.well-known/acme-challenge/ { root @ROOT@; try_files $uri =404; }
    location / { return 404; }
}
"""
    https = """limit_req_zone $binary_remote_addr zone=h5auth:1m rate=10r/m;
limit_req_zone $binary_remote_addr zone=h5web:1m rate=50r/s;
server {
    listen 443 ssl default_server;
    server_name @IP@;
    ssl_certificate /etc/letsencrypt/live/migaraje-@IP@/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/migaraje-@IP@/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    server_tokens off;
    access_log off;
    client_max_body_size 1m;
    limit_req_status 429;
    if ($host != "@IP@") { return 421; }
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Internal-Key "";
    proxy_set_header Connection "";
    proxy_connect_timeout 3s;
    proxy_read_timeout 35s;
    location ~ ^/api/auth/(login|register)/?$ {
        limit_req zone=h5auth burst=12 nodelay;
        proxy_pass http://127.0.0.1:8081;
    }
    location / {
        limit_req zone=h5web burst=80 nodelay;
        proxy_pass http://127.0.0.1:8081;
    }
}
"""
    return (
        (acme + (https if tls else "")).replace("@ROOT@", WEBROOT).replace("@IP@", ip)
    )


def reload_site(content):
    previous = SITE.read_text() if SITE.exists() else None

    def write(value):
        if value is None:
            SITE.unlink(missing_ok=True)
        else:
            tmp = SITE.with_suffix(".tmp")
            tmp.write_text(value)
            tmp.replace(SITE)

    write(content)
    try:
        run("nginx", "-t")
        run("systemctl", "reload", "nginx")
    except Exception:
        write(previous)
        raise


def enable():
    ip = ip_address()
    with urlopen("http://127.0.0.1:8081/health/ready", timeout=5) as r:
        if (
            r.headers.get("X-MiGaraje-Release") != release()
            or json.load(r)["status"] != "ok"
        ):
            raise ValueError("Estado")
    certbot = "/snap/bin/certbot"
    if not Path(certbot).exists():
        run("snap", "install", "--classic", "certbot", timeout=300)
    version = run(certbot, "--version", timeout=35)
    match = re.search(r"(\d+)\.(\d+)", version)
    if not match or tuple(map(int, match.groups())) < (5, 4):
        raise ValueError("Certbot")
    Path(WEBROOT).mkdir(mode=0o755, parents=True, exist_ok=True)
    Path(WEBROOT).chmod(0o755)
    if not SITE.exists():
        reload_site(nginx(ip, False))
    hook = Path("/etc/letsencrypt/renewal-hooks/deploy/50-migaraje")
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(
        "#!/bin/sh\n/usr/sbin/nginx -t && /usr/bin/systemctl reload nginx\n"
    )
    hook.chmod(0o700)
    # Certbot necesita que Nginx pueda leer el fichero de verificación.
    import os

    old = os.umask(0o022)
    try:
        run(
            certbot,
            "certonly",
            "--non-interactive",
            "--agree-tos",
            "--register-unsafely-without-email",
            "--preferred-profile",
            "shortlived",
            "--webroot",
            "--webroot-path",
            WEBROOT,
            "--ip-address",
            ip,
            "--cert-name",
            "migaraje-" + ip,
            "--keep-until-expiring",
            timeout=240,
        )
    finally:
        os.umask(old)
    reload_site(nginx(ip, True))
    return {"ip": ip, "release": release(), "certbot": version}


def mib(text):
    number, unit = re.fullmatch(r"([0-9.]+)\s*([KMGTk]?i?B)", text.strip()).groups()
    return round(float(number) * 1024 ** ("BKMGT".index(unit[0].upper()) - 2), 2)


def ticks():
    values = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    return sum(values), values[3] + values[4]


def active(color):
    return ["migaraje-" + color + "-" + name + "-1" for name in SERVICES] + [
        "migaraje-db-db-1"
    ]


def observe(marker):
    names = active(marker.split("-")[0])
    before, idle = ticks()
    byname = {}
    for line in run(
        "docker", "stats", "--no-stream", "--format", "{{json .}}", *names, timeout=10
    ).splitlines():
        row = json.loads(line)
        byname[row["Name"]] = {
            "cpu_pct": float(row["CPUPerc"].rstrip("%")),
            "mem_mib": mib(row["MemUsage"].split("/")[0]),
        }
    # Nunca volcar inspect completo, que incluye el entorno.
    health = run(
        "docker", "inspect", "--format", "{{.Name}} {{.State.Health.Status}}", *names
    )
    for line in health.splitlines():
        name, state = line.split()
        byname[name.lstrip("/")]["health"] = state
    after, idle2 = ticks()
    mem = dict(
        re.findall(
            r"^(MemTotal|MemAvailable):\s+(\d+)",
            Path("/proc/meminfo").read_text(),
            re.MULTILINE,
        )
    )
    containers = {k: byname[n] for k, n in zip((*SERVICES, "db"), names)}
    return {
        "cpu_pct": round(100 * (1 - (idle2 - idle) / max(1, after - before)), 2),
        "ram_pct": round(
            100 * (1 - int(mem["MemAvailable"]) / int(mem["MemTotal"])), 2
        ),
        "containers": containers,
    }


def sample(folder):
    marker = release()
    until = time.monotonic() + 360
    with (folder / "samples").open("x", encoding="ascii") as fp:
        while time.monotonic() < until and not (folder / "stop").exists():
            start = time.monotonic()
            try:
                if release() != marker:
                    raise RuntimeError("Cambio de color")
                row = observe(marker)
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                RuntimeError,
                sp.SubprocessError,
            ):
                row = {"error": True}
            row["utc"] = datetime.now(UTC).isoformat(timespec="milliseconds")
            print(json.dumps(row, separators=(",", ":")), file=fp, flush=True)
            time.sleep(max(0.1, 2.5 - (time.monotonic() - start)))
    (folder / "done").touch()


def filtered_logs(raw, trial, service):
    # Solo lecturas sintéticas. La plantilla de ruta y el UUID tienen lista de admisión.
    routes = {
        "gateway-service": {"/api/vehicles", "/api/statistics/summary"},
        "vehicles-service": {"/vehicles"},
    }
    for line in raw.splitlines():
        try:
            e = json.loads(line)
            if (
                e.get("service") != service
                or e.get("event") != "http.request"
                or e.get("route") not in routes[service]
                or e.get("method") != "GET"
            ):
                continue
            rid = e.get("request_id") or ""
            m = re.fullmatch(
                trial + r"-000([0-4])-4[0-9a-f]{3}-8[0-9a-f]{3}-[0-9a-f]{12}", rid
            )
            if (
                not m
                or e["level"] not in ("INFO", "ERROR")
                or not 100 <= e["status"] <= 599
            ):
                continue
            stamp = datetime.fromisoformat(e["timestamp"]).astimezone(UTC)
            yield {
                "phase": PHASES[int(m[1])],
                "timestamp": stamp.isoformat(),
                "level": e["level"],
                "event": "http.request",
                "service": service,
                "method": "GET",
                "route": e["route"],
                "request_id": rid,
                "status": int(e["status"]),
                "duration_ms": round(float(e["duration_ms"]), 3),
            }
        except (ValueError, TypeError, KeyError, AttributeError):
            continue


def collect(folder, trial):
    (folder / "stop").touch()
    for _ in range(40):
        if (folder / "done").exists():
            break
        time.sleep(0.5)
    marker = (folder / "marker").read_text()
    if release() != marker or not (folder / "done").exists():
        raise ValueError("Muestreo")
    color = marker.split("-")[0]
    since = (folder / "since").read_text()
    examples = {}
    coverage = {}
    for service in ("gateway-service", "vehicles-service"):
        name = f"migaraje-{color}-{service}-1"
        for e in filtered_logs(
            run("docker", "logs", "--since", since, name, timeout=30), trial, service
        ):
            p = e["phase"]
            if service == "gateway-service":
                t = datetime.fromisoformat(e["timestamp"]).timestamp()
                first = t - e["duration_ms"] / 1000
                c = coverage.setdefault(p, {"first": first, "last": t, "hits": 0})
                c.update(
                    first=min(first, c["first"]),
                    last=max(t, c["last"]),
                    hits=c["hits"] + 1,
                )
                key = (p, e["route"])
                if key not in examples or (
                    examples[key]["status"] == 200 and e["status"] >= 400
                ):
                    examples[key] = e
            elif e["request_id"] == examples.get((p, "/api/vehicles"), {}).get(
                "request_id"
            ):
                examples[p, service] = e
    data = {
        "release": marker,
        "trial": trial,
        "windows": coverage,
        "events": list(examples.values()),
        "samples": [
            json.loads(s) for s in (folder / "samples").read_text().splitlines()
        ],
    }
    encoded = base64.b64encode(
        gzip.compress(json.dumps(data, allow_nan=False).encode())
    ).decode()
    (folder / "export").write_text(encoded)
    return {"parts": (len(encoded) + PAGE - 1) // PAGE}


def main(op, trial, part):
    if not re.fullmatch("[0-9a-f]{8}", trial):
        raise ValueError("trial")
    folder = BASE / trial
    if op == "Ready":
        return {
            "ready": True,
            "compose": run("docker", "compose", "version", "--short"),
        }
    if op == "Enable":
        return enable()
    if op == "Start":
        marker = release()
        folder.mkdir(mode=0o700)
        (folder / "since").write_text(str(int(time.time())))
        (folder / "marker").write_text(marker)
        run(
            "systemd-run",
            "--unit=migaraje-h5-" + trial,
            "--collect",
            "--property=RuntimeMaxSec=400",
            "/usr/bin/python3",
            str(BASE / "host.py"),
            "sample",
            trial,
            "0",
        )
        for _ in range(25):
            if (folder / "samples").exists() and (folder / "samples").stat().st_size:
                first = json.loads((folder / "samples").read_text().splitlines()[0])
                if first.get("error") or not all(
                    c["health"] == "healthy" for c in first["containers"].values()
                ):
                    (folder / "stop").touch()
                    raise ValueError("Contenedores")
                return {
                    "release": marker,
                    "sampling": True,
                    "cd": json.loads(CURRENT.read_text())["run"],
                }
            time.sleep(0.5)
        raise TimeoutError("Muestras")
    if op == "sample":
        return sample(folder)
    if op == "Collect":
        return collect(folder, trial)
    if op == "Page":
        return {
            "content": (folder / "export").read_text()[
                int(part) * PAGE : (int(part) + 1) * PAGE
            ]
        }
    if op in ("Close", "Quiesce"):
        reload_site(None)
        if op == "Quiesce":
            # Exclusivamente en la retirada final de esta instancia.
            running = run("docker", "ps", "--format", "{{.Names}}").splitlines()
            for group in ("blue", "green", "db"):
                names = [
                    n
                    for n in running
                    if n in active(group) and n.startswith("migaraje-" + group + "-")
                ]
                if names:
                    run("docker", "stop", "-t", "30", *names, timeout=100)
            run("sync")
            run("umount", "/mnt/migaraje-data")
        return {"public": False, "unmounted": op == "Quiesce"}
    raise ValueError("Operación")


if __name__ == "__main__":
    try:
        print(json.dumps(main(*sys.argv[1:])))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        sp.SubprocessError,
    ) as exc:
        # El operador puede consultar los registros locales mediante Session Manager.
        stage = (
            str(exc.cmd[0])
            if isinstance(exc, sp.SubprocessError) and hasattr(exc, "cmd")
            else sys.argv[1]
        )
        print("Error de H5:", stage, type(exc).__name__, file=sys.stderr)
        sys.exit(1)

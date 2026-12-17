"""Ayudante local opcional. No hace apply, push, merge, destroy ni cambios en la BD."""

import argparse
import json
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
CD = ROOT / "infra/terraform/cd"
REPO = "MercheLorenzo/MiGaraje"
REGION = "eu-north-1"
CONFIG = CD / "terraform.tfvars.json"
APP_KEYS = ["POSTGRES_PASSWORD", "JWT_SECRET", "INTERNAL_API_KEY"]


def run(*args, value=None):
    cmd = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        input=value,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if cmd.returncode:
        # Nunca mostrar la entrada, los valores ni la salida de gh secret.
        if args[:2] == ("gh", "secret"):
            raise SystemExit(
                "Error en gh secret. Comprueba los permisos y los entornos."
            )
        raise SystemExit(cmd.stderr.strip()[:750] or f"Error de {args[0]}")
    return cmd.stdout.strip()


def api(path):
    return json.loads(run("gh", "api", f"repos/{REPO}" + path))


def aws(*args):
    return json.loads(
        run("aws", *args, "--region", REGION, "--output", "json", "--no-cli-pager")
    )


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def prepare():
    # Exclusivamente lectura remota. Solo escribe configuración local ignorada por Git.
    source = CD.parent / "aws/backend.hcl"
    require(
        source.exists(),
        "Falta infra/terraform/aws/backend.hcl. Recupera el nombre del bucket en S3.",
    )
    match = re.search(
        r'(?m)^\s*bucket\s*=\s*"([a-z0-9.-]+)"', source.read_text(encoding="utf-8-sig")
    )
    require(match, "Se esperaba bucket entre comillas en backend.hcl.")
    bucket = match[1]
    account = aws("sts", "get-caller-identity")["Account"]

    def s3(op):
        return aws("s3api", op, "--bucket", bucket, "--expected-bucket-owner", account)

    require(
        s3("get-bucket-location")["LocationConstraint"] == REGION,
        "Región S3 incorrecta.",
    )
    require(
        s3("get-bucket-versioning")["Status"] == "Enabled",
        "Activa el versionado de S3.",
    )
    require(
        all(s3("get-public-access-block")["PublicAccessBlockConfiguration"].values()),
        "Bloquea el acceso público a S3.",
    )
    rules = s3("get-bucket-encryption")["ServerSideEncryptionConfiguration"]["Rules"]
    require(
        any(
            r["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"
            for r in rules
        ),
        "Revisar SSE-S3.",
    )
    check_environments()
    instance_type = "m7i-flex.large"
    types = aws("ec2", "describe-instance-types", "--instance-types", instance_type)[
        "InstanceTypes"
    ]
    require(
        len(types) == 1 and types[0].get("FreeTierEligible") is True,
        "AWS no indica elegibilidad Free Tier de m7i-flex.large. Detente antes de apply.",
    )
    offers = aws(
        "ec2",
        "describe-instance-type-offerings",
        "--location-type",
        "availability-zone",
        "--filters",
        "Name=location,Values=eu-north-1a",
        f"Name=instance-type,Values={instance_type}",
    )["InstanceTypeOfferings"]
    require(offers, "Tipo no ofertado en eu-north-1a. No ejecutes apply.")
    print(
        "S3 verificado. EC2 elegible en el catálogo de eu-north-1a. Revisa saldo y plan en AWS."
    )
    repo = api("")
    require(
        repo["full_name"] == REPO and repo["default_branch"] == "main",
        "Comprobar el nombre y la rama.",
    )
    ids = f"{repo['owner']['id']}-{repo['id']}"
    if CONFIG.exists():
        saved = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
        require(
            saved["bucket"] == bucket and saved["github_ids"] == ids,
            "Ha cambiado la identidad. Revisa terraform.tfvars.json antes de continuar.",
        )
        ami = saved["ami"]
    else:
        images = aws(
            "ec2",
            "describe-images",
            "--owners",
            "099720109477",
            "--filters",
            "Name=name,Values=ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*",
            "Name=state,Values=available",
            "Name=architecture,Values=x86_64",
        )["Images"]
        require(images, "Sin AMI válida en Estocolmo.")
        ami = max(images, key=lambda i: i["CreationDate"])["ImageId"]
    require(re.fullmatch("ami-[a-f0-9]{17}", ami), "AMI inválida.")
    CONFIG.write_text(
        json.dumps({"bucket": bucket, "ami": ami, "github_ids": ids}, indent=2) + "\n",
        encoding="utf-8",
    )
    (CD / "backend.hcl").write_text(f'bucket = "{bucket}"\n', encoding="utf-8")
    print(
        "Configuración local preparada para eu-north-1. AMI fijada. No se han creado recursos."
    )


def tf(key):
    return run("terraform", "-chdir=infra/terraform/cd", "output", "-raw", key)


def check_environments():
    for env in ["h4-audit", "production"]:
        path = "/environments/" + env
        config = api(path)
        restriction = config.get("deployment_branch_policy") or {}
        require(
            restriction.get("custom_branch_policies"),
            f"{env} requiere Selected branches and tags.",
        )
        rules = api(path + "/deployment-branch-policies")
        require(
            rules["total_count"] == 1
            and rules["branch_policies"][0]["name"] == "main"
            and rules["branch_policies"][0].get("type", "branch") == "branch",
            f"{env} debe admitir solo la rama main.",
        )
        require(
            all(
                r.get("type") == "branch_policy"
                for r in config.get("protection_rules", [])
            ),
            f"{env} tiene reglas de aprobación o espera. Revisa antes de automatizar.",
        )
    print("Ambos entornos limitados a la rama main.")


def check_keys(env, role, account, ids):
    # Solo metadatos. Nunca se solicitan ni se imprimen valores secretos.
    user = f"migaraje-h4-{role}-ci"
    data = aws("iam", "get-user", "--user-name", user)["User"]
    tags = {t["Key"]: t["Value"] for t in data.get("Tags", [])}
    require(
        data["Arn"] == f"arn:aws:iam::{account}:user/{user}"
        and tags.get("GitHubEnvironment") == env
        and tags.get("GitHubIds") == ids,
        f"Identidad IAM inesperada para {env}. Revisa la cuenta y el plan.",
    )
    keys = aws("iam", "list-access-keys", "--user-name", user)["AccessKeyMetadata"]
    require(
        len(keys) == 1 and keys[0]["Status"] == "Active",
        f"Se espera una clave activa para {user}. Consulta docs/HITO4_GUIA.md, apartado 12.",
    )
    names = {
        s["name"] for s in api(f"/environments/{env}/secrets?per_page=100")["secrets"]
    }
    require(
        {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"} <= names,
        f"Faltan los secretos AWS de {env}. Consulta el apartado 12 de la guía.",
    )
    print(env, "tiene los dos nombres de secreto y su usuario tiene una clave activa.")


def settings(init):
    check_environments()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    repo = api("")
    require(
        cfg["github_ids"] == f"{repo['owner']['id']}-{repo['id']}",
        "IDs de GitHub distintos.",
    )
    account = aws("sts", "get-caller-identity")["Account"]
    roles = {}
    for env, role in [("h4-audit", "audit"), ("production", "deploy")]:
        arn = tf(role + "_role")
        require(
            arn == f"arn:aws:iam::{account}:role/migaraje-h4-{role}",
            "Cuenta, rol o estado incorrectos.",
        )
        check_keys(env, role, account, cfg["github_ids"])
        roles[env] = arn

    def put(env, key, value):
        run("gh", "secret", "set", key, "--env", env, "-R", REPO, value=value)
        print(env, key, "configurado")

    for env, arn in roles.items():
        put(env, "AWS_ROLE_ARN", arn)
    put("h4-audit", "TF_BUCKET", cfg["bucket"])
    run(
        "gh",
        "variable",
        "set",
        "H4_AMI",
        "--env",
        "h4-audit",
        "-R",
        REPO,
        "--body",
        cfg["ami"],
    )
    names = {
        s["name"]
        for s in api("/environments/production/secrets?per_page=100")["secrets"]
    }
    missing = [k for k in APP_KEYS if k not in names]
    if missing:
        require(
            init,
            "Faltan secretos de aplicación. Solo con una base nueva usa settings --init-secrets.",
        )
        for key in missing:
            put("production", key, secrets.token_hex(32))
    print(
        "Secretos existentes de la aplicación conservados. H4_ENABLED no se ha modificado."
    )


def monitor(seconds):
    require(1 <= seconds <= 7200, "Duración de 1 a 7200 segundos.")
    start = time.monotonic()
    errors = 0
    count = 0
    prev = None
    worst = 0
    while time.monotonic() - start < seconds:
        t = time.monotonic()
        try:
            with urlopen("http://127.0.0.1:8081/health/ready", timeout=2) as res:
                tag = res.headers.get("X-MiGaraje-Release", "")
                ok = (
                    res.status == 200
                    and json.load(res)["status"] == "ok"
                    and re.fullmatch("(blue|green)-[a-f0-9]{40}", tag)
                )
                if not ok:
                    raise ValueError()
                if tag != prev:
                    print(f"{t - start:.1f} s   {tag}", flush=True)
                prev = tag
        except (OSError, ValueError, KeyError):
            errors += 1
            print(f"{t - start:.1f} s   error de sonda", flush=True)
        worst = max(worst, time.monotonic() - t)
        count += 1
        time.sleep(max(0, 0.5 - (time.monotonic() - t)))
    print(
        f"{count} muestras, {errors} errores observados, mayor duración de petición {worst:.3f} s."
    )
    if errors:
        sys.exit(1)


def evidence(ci, cd):
    path = ROOT / "docs/evidencias_hito4" / f"run-{cd}.md"
    require(
        not path.exists(),
        "Ya existe ese informe. Consérvalo o renómbralo antes de repetir.",
    )
    lines = ["# Ejecuciones vinculadas del Hito 4", ""]
    a, b = [api("/actions/runs/" + str(x)) for x in (ci, cd)]
    require(
        a["path"] == ".github/workflows/ci.yml"
        and b["path"] == ".github/workflows/cd.yml",
        "Identificadores incorrectos.",
    )
    require(
        a["head_branch"] == "main"
        and a["event"] == "push"
        and b["event"] == "workflow_run",
        "Eventos incorrectos.",
    )
    require(
        a["status"] == b["status"] == "completed",
        "Espera a que terminen las ejecuciones.",
    )
    log = run("gh", "run", "view", str(cd), "--log", "-R", REPO)
    require(
        f"/actions/runs/{ci})" in log and a["head_sha"] in log,
        "Revisa la relación CI/CD o usa la plantilla para ejecuciones omitidas.",
    )
    lines.extend(["Commit CI `" + a["head_sha"] + "`", ""])
    for kind, job in [("CI", a), ("CD", b)]:
        lines.extend(
            [
                f"[{kind} {job['id']}]({job['html_url']}) — {job['conclusion']}, intento {job['run_attempt']} ({job['created_at']}).",
                "",
            ]
        )
    lines.append("## Resultados de CD\n")
    for job in api(f"/actions/runs/{cd}/jobs?per_page=100")["jobs"]:
        if job["name"] in ("trust", "audit", "images", "deploy"):
            lines.append(f"- {job['name']} — {job['conclusion']}")
    pattern = (
        r"terraform plan -detailed-exitcode = \d+|EC2 en eu-north-1[a-z]\. IMDSv2 obligatorio, sin entradas en el grupo de seguridad\. Dos volúmenes EBS cifrados\.|"
        r"S3 en eu-north-1 con versionado, SSE-S3 y bloqueo del acceso público\.|"
        r"ghcr\.io/merchelorenzo/migaraje-[a-z-]+:sha-[0-9a-f]{40}` → `sha256:[0-9a-f]{64}|"
        r"DEPLOYED (?:blue|green) [a-f0-9]{40} [0-9]+|HEALTH_OK frontend gateway live ready auth401 services=7|"
        r"ROLLBACK_OK|ROLLBACK_FAILED|CANDIDATE_REJECTED|FIRST_RELEASE_REJECTED|HOST_NOT_READY"
    )
    events = list(dict.fromkeys(re.findall(pattern, log)))
    lines.extend(["", "## Extracto filtrado del registro de Actions", "", "```text"])
    lines.extend(e.replace("`", "") for e in events)
    lines.extend(
        [
            "```",
            "",
            "Las cifras tras DEPLOYED indican segundos de la sustitución, no tiempo de caída.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Revisa el informe antes de publicarlo.", path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prepare")
    sub.add_parser("settings").add_argument("--init-secrets", action="store_true")
    sub.add_parser("monitor").add_argument("seconds", type=int)
    ev = sub.add_parser("evidence")
    ev.add_argument("ci", type=int)
    ev.add_argument("cd", type=int)
    args = parser.parse_args()
    if args.cmd == "prepare":
        prepare()
    elif args.cmd == "settings":
        settings(args.init_secrets)
    elif args.cmd == "monitor":
        monitor(args.seconds)
    else:
        evidence(args.ci, args.cd)

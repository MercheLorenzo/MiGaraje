"""Pasos del runner de CD. Solo se registran evidencias permitidas."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from release import PREFIX, SECRETS, SERVICES, require, valid_manifest

ENV = os.environ
REGION = "eu-north-1"


def report(line):
    print(line, flush=True)
    if "GITHUB_STEP_SUMMARY" in ENV:
        with open(ENV["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            print(line + "\n", file=file)


def output(name, value):
    with open(ENV["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
        print(f"{name}={value}", file=file)


def call(*args, cwd=None):
    return subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def aws(service, command, *args):
    raw = call("aws", service, command, "--region", REGION, "--output", "json", *args)
    return json.loads(raw or "{}")


def current():
    sha = ENV["RELEASE_SHA"]
    require(re.fullmatch("[a-f0-9]{40}", sha))
    require(
        call("gh", "api", "repos/MercheLorenzo/MiGaraje/commits/main", "--jq", ".sha")
        == sha
    )
    require(call("git", "rev-parse", "HEAD") == sha)
    report("Commit de main verificado `" + sha + "`")


def audit_plan(cwd):
    # Sin wrapper, sin tee y sin -out. No mostrar el plan en un repositorio público.
    result = subprocess.run(
        [
            "terraform",
            "plan",
            "-detailed-exitcode",
            "-input=false",
            "-no-color",
            "-lock-timeout=90s",
        ],
        check=False,
        cwd=cwd,
        capture_output=True,
    )
    code = result.returncode
    meanings = {
        0: "Sin cambios",
        1: "Error de Terraform. Revisar sesión, permisos, bloqueo y configuración",
        2: "Hay diferencias. Investigar deriva o cambios declarados antes de desplegar",
    }
    report(
        f"**terraform plan -detailed-exitcode = {code}**. "
        + meanings.get(code, "Resultado inesperado")
    )
    if code != 0:
        raise SystemExit(code if code in (1, 2) else 1)


def check_ingress(permissions, public):
    """Solo HTTP-01 y HTTPS con H5 activo. Rechaza reglas extra incluso sin drift."""
    ports = []
    for rule in permissions:
        require(rule["IpProtocol"] == "tcp")
        require(rule["FromPort"] == rule["ToPort"])
        require([ip["CidrIp"] for ip in rule["IpRanges"]] == ["0.0.0.0/0"])
        for key in ("Ipv6Ranges", "PrefixListIds", "UserIdGroupPairs"):
            require(not rule.get(key))
        ports.append(rule["FromPort"])
    require(sorted(ports) == ([80, 443] if public else []))


def audit():
    root = "infra/terraform/cd"
    bucket = ENV["TF_VAR_bucket"]
    require(re.fullmatch("[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket))

    def s3(op):
        return aws("s3api", op, "--bucket", bucket)

    require(s3("get-bucket-location")["LocationConstraint"] == REGION)
    require(s3("get-bucket-versioning")["Status"] == "Enabled")
    flags = s3("get-public-access-block")["PublicAccessBlockConfiguration"]
    require(len(flags) == 4 and all(flags.values()))
    rules = s3("get-bucket-encryption")["ServerSideEncryptionConfiguration"]["Rules"]
    require(
        any(
            r["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"
            for r in rules
        )
    )
    report("S3 en eu-north-1 con versionado, SSE-S3 y bloqueo del acceso público.")
    call(
        "terraform",
        "init",
        "-input=false",
        "-lockfile=readonly",
        "-backend-config=bucket=" + bucket,
        cwd=root,
    )
    call("terraform", "validate", "-no-color", cwd=root)
    audit_plan(root)

    def tf(name):
        return call("terraform", "output", "-raw", name, cwd=root)

    instance, doc = tf("instance_id"), tf("document_name")
    require(re.fullmatch("i-[0-9a-f]{17}", instance))
    require(re.fullmatch("migaraje-h4-release-[a-f0-9]{12}", doc))
    ec2 = aws("ec2", "describe-instances", "--instance-ids", instance)["Reservations"][
        0
    ]["Instances"][0]
    zone = ec2["Placement"]["AvailabilityZone"]
    require(re.fullmatch("eu-north-1[a-z]", zone) and ec2["State"]["Name"] == "running")
    require(ec2["MetadataOptions"]["HttpTokens"] == "required")
    sg = tf("security_group_id")
    require([g["GroupId"] for g in ec2["SecurityGroups"]] == [sg])
    public = ENV.get("TF_VAR_h5_public", "false") == "true"
    permissions = aws("ec2", "describe-security-groups", "--group-ids", sg)[
        "SecurityGroups"
    ][0]["IpPermissions"]
    check_ingress(permissions, public)
    exposure = "solo TCP 80/443 IPv4" if public else "sin entradas"
    volumes = aws(
        "ec2",
        "describe-volumes",
        "--filters",
        f"Name=attachment.instance-id,Values={instance}",
    )["Volumes"]
    require(
        len(volumes) == 2 and tf("data_volume_id") in [v["VolumeId"] for v in volumes]
    )
    require(all(v["Encrypted"] and v["AvailabilityZone"] == zone for v in volumes))
    report(
        f"EC2 en {zone}. IMDSv2 obligatorio, {exposure} en el grupo de seguridad. Dos volúmenes EBS cifrados."
    )
    output("instance", instance)
    output("document", doc)


def verify(directory):
    sha = ENV["RELEASE_SHA"]
    require(re.fullmatch("[0-9a-f]{40}", sha))
    images = {}
    files = list(Path(directory).glob("*"))
    require(
        len(files) == 7 and {p.name for p in files} == {s + ".digest" for s in SERVICES}
    )
    for name in SERVICES:
        file = Path(directory) / (name + ".digest")
        require(not file.is_symlink() and file.stat().st_size < 200)
        digest = file.read_text().strip()
        require(re.fullmatch("sha256:[a-f0-9]{64}", digest))
        tag = PREFIX + name + ":sha-" + sha
        manifest = call("docker", "buildx", "imagetools", "inspect", tag)
        remote = re.search(r"(?m)^Digest:\s+(sha256:[a-f0-9]{64})\s*$", manifest)
        require(remote and remote[1] == digest)
        images[name] = digest
        report(f"- `{tag}` → `{digest}`")
    output("images", json.dumps(images, separators=(",", ":")))


def observe(instance, command, sha):
    end = time.monotonic() + 1320
    while time.monotonic() < end:
        time.sleep(5)
        try:
            status = aws(
                "ssm",
                "get-command-invocation",
                "--instance-id",
                instance,
                "--command-id",
                command,
            )
        except subprocess.CalledProcessError as e:
            if "InvocationDoesNotExist" in e.stderr:
                continue
            raise
        if status["Status"] in ("Pending", "InProgress", "Delayed", "Cancelling"):
            continue
        lines = status.get("StandardOutputContent", "").splitlines()
        for line in lines:
            if re.fullmatch(
                r"(HOST_NOT_READY|BUSY|PAYLOAD_OK|PULL_OK|DATABASE_OK|CANDIDATE_HEALTHY|CANDIDATE_REJECTED|ROLLBACK_OK|ROLLBACK_FAILED|FIRST_RELEASE_REJECTED|OLD_SLOT_CLEANUP_REQUIRED|HEALTH_OK frontend gateway live ready auth401 services=7|(?:DEPLOYED|CANDIDATE) (?:blue|green) [a-f0-9]{40}(?: [0-9]+)?|FAILED [A-Za-z]+)",
                line,
            ):
                report("`" + line + "`")
        require(status["Status"] == "Success" and status["ResponseCode"] == 0)
        require("HEALTH_OK frontend gateway live ready auth401 services=7" in lines)
        require(
            any(
                re.fullmatch(f"DEPLOYED (blue|green) {sha} [0-9]+", line)
                for line in lines
            )
        )
        report("**Despliegue verificado**")
        return
    raise TimeoutError("Comprobar el resultado en SSM")


def deploy():
    current()
    instance, doc = ENV["INSTANCE"], ENV["DOCUMENT"]
    run_id = ENV["GITHUB_RUN_ID"] + "-" + ENV["GITHUB_RUN_ATTEMPT"]
    require(re.fullmatch("[0-9]{1,24}-[0-9]{1,5}", run_id))
    data = {
        "sha": ENV["RELEASE_SHA"],
        "run": run_id,
        "images": json.loads(ENV["IMAGES"]),
        "actor": ENV["GITHUB_ACTOR"],
        "token": ENV.pop("GH_TOKEN"),
        "simulate": ENV.get("SIMULATE") == "true",
    }
    require(valid_manifest(data))
    for key in SECRETS:
        data[key] = ENV.pop(key)
        require(re.fullmatch("[a-f0-9]{64}", data[key]))
    require(len({data[key] for key in SECRETS}) == 3)
    if data["simulate"]:
        report("**Ensayo de fallo habilitado. Se espera un CD fallido.**")
    name = "/migaraje/h4/run/" + run_id
    raw = json.dumps(data, separators=(",", ":"))
    require(len(raw.encode()) <= 4096)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        path = Path(directory) / "send.json"
        path.write_text(
            json.dumps(
                {"Name": name, "Type": "SecureString", "Tier": "Standard", "Value": raw}
            )
        )
        aws("ssm", "put-parameter", "--cli-input-json", "file://" + str(path))
    try:
        job = aws(
            "ssm",
            "send-command",
            "--instance-ids",
            instance,
            "--document-name",
            doc,
            "--parameters",
            json.dumps({"Run": [run_id]}),
            "--timeout-seconds",
            "120",
        )
        observe(instance, job["Command"]["CommandId"], data["sha"])
    finally:
        try:
            aws("ssm", "delete-parameter", "--name", name)
        except subprocess.CalledProcessError as exc:
            if "ParameterNotFound" not in exc.stderr:
                report("**Revisar limpieza del parámetro temporal de esta ejecución.**")
                raise


if __name__ == "__main__":
    try:
        {
            "audit": audit,
            "verify": lambda: verify(sys.argv[2]),
            "deploy": deploy,
            "current": current,
        }[sys.argv[1]]()
    except Exception as exc:  # noqa: BLE001 - omitir mensajes con datos privados.
        step = type(exc).__name__
        if isinstance(exc, subprocess.CalledProcessError):
            step += " " + " ".join(exc.cmd[:3] if exc.cmd[0] == "aws" else exc.cmd[:2])
            errors = re.findall(
                r"An error occurred \(([a-zA-Z0-9.]+)\)", exc.stderr or ""
            )
            if errors:
                step += " " + errors[0]
        report(
            "**CD bloqueado**. Revisar el último paso y la guía de diagnóstico. " + step
        )
        sys.exit(1)

"""Pruebas sin AWS. Con --compose se usa el CLI real y solo valores ficticios."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy"))
import hito4 as setup
import pipeline as pipe
import release as host

TERRAFORM = "--terraform" in sys.argv
if TERRAFORM:
    sys.argv.remove("--terraform")
COMPOSE = "--compose" in sys.argv
if COMPOSE:
    sys.argv.remove("--compose")
SHA = "a" * 40
DIGEST = "sha256:" + "b" * 64
IMAGES = {name: DIGEST for name in host.SERVICES}


def data(sha=SHA):
    return {"sha": sha, "images": IMAGES.copy(), "run": "13-1", "token": "demo"}


class Gate(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"RELEASE_SHA": SHA}))
        self.enterContext(patch.object(pipe, "report"))

    def test_exit_zero(self):
        with patch.object(subprocess, "run", return_value=Mock(returncode=0)) as run:
            pipe.audit_plan("test")
            self.assertEqual(
                run.call_args.args[0][:3], ["terraform", "plan", "-detailed-exitcode"]
            )
            self.assertTrue(run.call_args.kwargs["capture_output"])

    def test_errors_block(self):
        for rc in [1, 2, 127, -9]:
            with (
                patch.object(subprocess, "run", return_value=Mock(returncode=rc)),
                self.assertRaises(SystemExit) as ex,
            ):
                pipe.audit_plan("test")
            self.assertEqual(ex.exception.code, 2 if rc == 2 else 1)

    def test_stale(self):
        with (
            patch.object(pipe, "call", return_value="c" * 40),
            self.assertRaises(ValueError),
        ):
            pipe.current()

    def test_trust_and_dependencies(self):
        cd = (ROOT / ".github/workflows/cd.yml").read_text()
        for rule in [
            "MiGaraje CI",
            "branches: [main]",
            "conclusion == 'success'",
            "event == 'push'",
            "head_branch == 'main'",
            "head_repository.full_name == github.repository",
            "workflow_run.head_sha",
            "needs: trust",
            "needs: audit",
            "needs: [audit, images]",
            "cancel-in-progress: false",
            "terraform_wrapper: false",
            "path == '.github/workflows/ci.yml'",
        ]:
            self.assertIn(rule, cd)
        self.assertNotIn("terraform apply", cd)
        self.assertNotIn("packages: write", cd)
        self.assertNotIn("workflow_dispatch", cd)
        self.assertNotIn("github.sha", cd)

    def test_ghcr(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(
                pipe, "call", return_value="Digest:    " + DIGEST + "\n"
            ) as cmd,
            patch.object(pipe, "output") as output,
        ):
            for n in IMAGES:
                Path(d, n + ".digest").write_text(DIGEST + "\n")
            pipe.verify(d)
            self.assertEqual(cmd.call_count, 7)
            self.assertEqual(json.loads(output.call_args.args[1]), IMAGES)
            self.assertIn(":sha-" + SHA, cmd.call_args.args[-1])
            cmd.return_value = "Digest: sha256:" + "c" * 64
            with self.assertRaises(ValueError):
                pipe.verify(d)
            Path(d, "frontend.digest").unlink()
            with self.assertRaises(ValueError):
                pipe.verify(d)

    def test_no_injection(self):
        for value in ["latest", "sha256:12", "a\n", "$(id)", DIGEST + " extra"]:
            manifest = data()
            manifest["images"]["frontend"] = value
            self.assertFalse(host.valid_manifest(manifest))

    def test_ssm_status_and_output(self):
        with patch.object(pipe.time, "sleep"), patch.object(pipe, "aws") as aws:
            good = {
                "Status": "Success",
                "ResponseCode": 0,
                "StandardOutputContent": "HEALTH_OK frontend gateway live ready auth401 services=7\nDEPLOYED blue "
                + SHA
                + " 42\nprivate-data",
            }
            aws.side_effect = [{"Status": "InProgress"}, good]
            pipe.observe("instance", "command", SHA)
            self.assertNotIn("private-data", str(pipe.report.call_args_list))
            for bad in [
                {"Status": "Failed"},
                {"ResponseCode": 1},
                {"StandardOutputContent": "ROLLBACK_OK"},
            ]:
                aws.side_effect = [{**good, **bad}]
                with self.assertRaises(ValueError):
                    pipe.observe("i", "c", SHA)

    def test_cleanup_if_send_fails(self):
        values = {
            "GH_TOKEN": "example",
            "GITHUB_ACTOR": "example",
            "GITHUB_RUN_ID": "12",
            "GITHUB_RUN_ATTEMPT": "2",
            "INSTANCE": "i",
            "DOCUMENT": "d",
            "IMAGES": json.dumps(IMAGES),
        }
        values.update({k: char * 64 for k, char in zip(host.SECRETS, "abc")})
        with (
            patch.dict(os.environ, values),
            patch.object(pipe, "current"),
            patch.object(pipe, "aws") as aws,
            patch.object(tempfile, "TemporaryDirectory", side_effect=temp_directory),
        ):
            aws.side_effect = [{}, ValueError(), {}]
            with self.assertRaises(ValueError):
                pipe.deploy()
            self.assertEqual(
                aws.call_args.args,
                ("ssm", "delete-parameter", "--name", "/migaraje/h4/run/12-2"),
            )
            self.assertNotIn("a" * 64, str(aws.call_args_list))

    def test_branch_policy(self):
        conf = {
            "deployment_branch_policy": {"custom_branch_policies": True},
            "protection_rules": [{"type": "branch_policy"}],
        }
        policy = {
            "total_count": 1,
            "branch_policies": [{"name": "main", "type": "branch"}],
        }
        with patch.object(setup, "api", side_effect=[conf, policy] * 2):
            setup.check_environments()
        policy["branch_policies"][0]["type"] = "tag"
        with (
            patch.object(setup, "api", side_effect=[conf, policy]),
            self.assertRaises(SystemExit),
        ):
            setup.check_environments()

    def test_free_plan_iam_and_workflow(self):
        iam = (ROOT / "infra/terraform/cd/iam.tf").read_text(encoding="utf-8")
        cd = (ROOT / ".github/workflows/cd.yml").read_text(encoding="utf-8")
        self.assertIn('resource "aws_iam_user" "github"', iam)
        self.assertIn("AWS = aws_iam_user.github[each.key].arn", iam)
        self.assertIn('"sts:AssumeRole"', iam)
        self.assertIn('"${each.key}-*"', iam)
        self.assertNotIn("AssumeRoleWithWebIdentity", iam)
        self.assertNotIn("aws_iam_access_key", iam)
        self.assertNotIn("aws_iam_user_policy", iam)
        self.assertNotIn("id-token:", cd)
        for key in ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_ROLE_ARN"]:
            self.assertEqual(cd.count("secrets." + key), 2)
        for role, environment in [("audit", "h4-audit"), ("deploy", "production")]:
            job = cd.split(f"\n  {role}:\n", 1)[1].split("\n\n  ", 1)[0]
            self.assertIn("environment: " + environment, job)
            self.assertIn(f"role-session-name: {role}-", job)
            self.assertIn("role-skip-session-tagging: true", job)
            self.assertIn("role-to-assume: ${{ secrets.AWS_ROLE_ARN }}", job)

    def test_key_checks(self):
        user = {
            "User": {
                "Arn": "arn:aws:iam::000000000000:user/migaraje-h4-audit-ci",
                "Tags": [
                    {"Key": "GitHubEnvironment", "Value": "h4-audit"},
                    {"Key": "GitHubIds", "Value": "12-34"},
                ],
            }
        }
        item = {"Status": "Active", "AccessKeyId": "NEVER-LOG-THIS"}
        names = [{"name": "AWS_ACCESS_KEY_ID"}, {"name": "AWS_SECRET_ACCESS_KEY"}]
        for keys, secrets, ids, ok in [
            ([item], names, "12-34", True),
            ([], names, "12-34", False),
            ([item, item], names, "12-34", False),
            ([{"Status": "Inactive"}], names, "12-34", False),
            ([item], names[:1], "12-34", False),
            ([item], names, "34-12", False),
        ]:
            log = io.StringIO()
            with (
                patch.object(
                    setup, "aws", side_effect=[user, {"AccessKeyMetadata": keys}]
                ),
                patch.object(setup, "api", return_value={"secrets": secrets}),
                contextlib.redirect_stdout(log),
                contextlib.nullcontext() if ok else self.assertRaises(SystemExit),
            ):
                setup.check_keys("h4-audit", "audit", "000000000000", ids)
            self.assertNotIn("NEVER-LOG-THIS", log.getvalue())

    def test_prepare_free_plan(self):
        def fake_aws(service, op, *args):
            return {
                "get-caller-identity": {"Account": "000000000000"},
                "get-bucket-location": {"LocationConstraint": "eu-north-1"},
                "get-bucket-versioning": {"Status": "Enabled"},
                "get-public-access-block": {
                    "PublicAccessBlockConfiguration": {k: True for k in range(4)}
                },
                "get-bucket-encryption": {
                    "ServerSideEncryptionConfiguration": {
                        "Rules": [
                            {
                                "ApplyServerSideEncryptionByDefault": {
                                    "SSEAlgorithm": "AES256"
                                }
                            }
                        ]
                    }
                },
                "describe-instance-types": {
                    "InstanceTypes": [{"FreeTierEligible": eligible}]
                },
                "describe-instance-type-offerings": {"InstanceTypeOfferings": offers},
                "describe-images": {
                    "Images": [{"ImageId": "ami-" + "a" * 17, "CreationDate": "2026"}]
                },
            }[op]

        for eligible, offers, ok in [
            (False, [{}], False),
            (True, [], False),
            (True, [{}], True),
        ]:
            with tempfile.TemporaryDirectory() as d:
                cd = Path(d) / "cd"
                cd.mkdir()
                (cd.parent / "aws").mkdir()
                (cd.parent / "aws/backend.hcl").write_text('bucket = "lab-test"')
                cfg = cd / "terraform.tfvars.json"
                with (
                    patch.object(setup, "CD", cd),
                    patch.object(setup, "CONFIG", cfg),
                    patch.object(setup, "aws", side_effect=fake_aws) as client,
                    patch.object(
                        setup,
                        "api",
                        return_value={
                            "full_name": setup.REPO,
                            "default_branch": "main",
                            "owner": {"id": 12},
                            "id": 34,
                        },
                    ),
                    patch.object(setup, "check_environments") as check,
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.nullcontext() if ok else self.assertRaises(SystemExit),
                ):
                    setup.prepare()
                check.assert_called_once()
                self.assertEqual(cfg.exists(), ok)
                self.assertEqual((cd / "backend.hcl").exists(), ok)
                for c in client.call_args_list:
                    self.assertTrue(c.args[1].startswith(("describe-", "get-")))
                if ok:
                    self.assertEqual(
                        set(json.loads(cfg.read_text())),
                        {"bucket", "ami", "github_ids"},
                    )

    def test_swapped_roles_are_rejected_before_updating_secrets(self):
        with (
            patch.object(setup, "check_environments"),
            patch.object(setup, "CONFIG") as cfg,
            patch.object(setup, "api", return_value={"owner": {"id": 12}, "id": 34}),
            patch.object(setup, "aws", return_value={"Account": "000000000000"}),
            patch.object(
                setup,
                "tf",
                return_value="arn:aws:iam::000000000000:role/migaraje-h4-deploy",
            ),
            patch.object(setup, "run") as client,
            self.assertRaises(SystemExit),
        ):
            cfg.read_text.return_value = '{"github_ids":"12-34"}'
            setup.settings(True)
        client.assert_not_called()

    def test_iam(self):
        iam = (ROOT / "infra/terraform/cd/iam.tf").read_text()
        self.assertIn('"${local.state}.tflock"', iam)
        self.assertIn("ssm:SendCommand", iam)
        self.assertNotIn("AWS-RunShellScript", iam)
        self.assertNotIn("AdministratorAccess", iam)
        self.assertNotIn("iam:PassRole", iam)
        self.assertNotIn('Action = "*"', iam)
        self.assertNotIn(
            "ssm:SendCommand", iam.split('resource "aws_iam_role_policy" "deploy"')[0]
        )
        self.assertNotIn("s3:", iam.split('resource "aws_iam_role_policy" "deploy"')[1])


temp_directory = lambda **kwargs: TMP()
TMP = tempfile.TemporaryDirectory


@unittest.skipUnless(
    TERRAFORM, "añade --terraform para probar códigos de salida reales"
)
class TerraformLocal(unittest.TestCase):
    def test_gate_with_real_terraform(self):
        # Estado local temporal y proveedor integrado. Nunca se conecta a AWS.
        with tempfile.TemporaryDirectory() as d, patch.object(pipe, "report") as log:
            config = Path(d) / "main.tf"
            config.write_text('resource "terraform_data" "demo" { input = "v1" }\n')
            for args in (["init", "-backend=false"], ["apply", "-auto-approve"]):
                subprocess.run(
                    ["terraform", *args, "-input=false"],
                    cwd=d,
                    check=True,
                    capture_output=True,
                )
            pipe.audit_plan(d)
            self.assertIn("= 0", log.call_args.args[0])
            config.write_text('resource "terraform_data" "demo" { input = "v2" }\n')
            with self.assertRaises(SystemExit) as ex:
                pipe.audit_plan(d)
            self.assertEqual(ex.exception.code, 2)
            config.write_text("invalid syntax {")
            with self.assertRaises(SystemExit) as ex:
                pipe.audit_plan(d)
            self.assertEqual(ex.exception.code, 1)


class Rollout(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.active = self.path / "active"
        self.cur = self.path / "current.json"
        self.old = {**data("b" * 40), "color": "blue"}
        del self.old["token"]
        self.cur.write_text(json.dumps(self.old))
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.compose = self.enterContext(patch.object(host, "compose"))
        self.route = self.enterContext(patch.object(host, "route"))
        self.check = self.enterContext(patch.object(host, "check_color"))
        self.enterContext(patch.object(host, "wait_proxy"))
        self.enterContext(patch.object(host.time, "sleep"))
        self.enterContext(patch.object(host, "CONF", self.path / "nginx.conf"))

    def roll(self, **flags):
        host.rollout({**data(), **flags}, self.path, self.active)

    def test_first_deployment(self):
        self.cur.unlink()
        self.roll()
        self.assertEqual(self.active.read_text(), "blue")
        self.assertNotIn("token", self.cur.read_text())

    def test_update(self):
        self.roll()
        self.assertEqual(json.loads(self.cur.read_text())["color"], "green")
        self.assertEqual(
            json.loads((self.path / "previous.json").read_text()), self.old
        )
        self.compose.assert_called_with("blue", "stop", "-t", "30")
        self.assertIn("HEALTH_OK", self.output.getvalue())

    def test_check_before_switch(self):
        self.check.side_effect = ValueError
        with self.assertRaises(ValueError):
            self.roll()
        self.route.assert_not_called()
        self.assertEqual(json.loads(self.cur.read_text()), self.old)

    def test_failed_probe_after_switch(self):
        self.check.side_effect = [None, ValueError()]
        with self.assertRaises(ValueError):
            self.roll()
        self.route.assert_called_with(self.old)
        self.assertEqual(self.active.read_text(), "blue")
        self.assertIn("ROLLBACK_OK", self.output.getvalue())
        self.assertNotIn("DEPLOYED", self.output.getvalue())

    def test_simulation(self):
        with (
            patch.object(host, "probe", side_effect=ValueError),
            self.assertRaises(ValueError),
        ):
            self.roll(simulate=True)
        self.assertIn("ROLLBACK_OK", self.output.getvalue())
        self.assertEqual(json.loads(self.cur.read_text()), self.old)

    def test_failed_recovery_keeps_both(self):
        self.route.side_effect = [ValueError(), ValueError()]
        with self.assertRaises(ValueError):
            self.roll()
        self.assertIn("ROLLBACK_FAILED", self.output.getvalue())
        self.assertEqual(
            self.compose.call_args_list.count(
                call("green", "down", "--remove-orphans")
            ),
            1,
        )

    def test_anonymous_auth(self):
        def answer(body):
            item = io.BytesIO(body)
            item.status = 200
            return item

        def responses(status):
            return [
                answer(b"MiGaraje"),
                answer(b'{"status":"ok"}'),
                answer(b'{"status":"ok"}'),
                HTTPError("url", status, "", {}, None),
            ]

        with patch.object(host, "urlopen", side_effect=responses(401)):
            host.probe(8081)
        with (
            patch.object(host, "urlopen", side_effect=responses(500)),
            self.assertRaises(ValueError),
        ):
            host.probe(8081)


@unittest.skipUnless(COMPOSE, "añade --compose para validar la configuración real")
class Compose(unittest.TestCase):
    def config(self, kind):
        cmd = (
            [os.environ["COMPOSE_BIN"]]
            if os.getenv("COMPOSE_BIN")
            else ["docker", "compose"]
        )
        env = {
            **os.environ,
            "PORT": "18081",
            "COLOR": "blue",
            "PG_IMAGE": "postgres@" + DIGEST,
            **{k: "fake" for k in host.SECRETS},
            **{k.upper().replace("-", "_") + "_DIGEST": DIGEST for k in host.SERVICES},
        }
        raw = subprocess.check_output(
            [
                *cmd,
                "-p",
                "test",
                "-f",
                str(ROOT / f"deploy/compose.{kind}.yaml"),
                "config",
                "--format",
                "json",
            ],
            env=env,
        )
        return json.loads(raw)["services"]

    def test_production(self):
        services = self.config("production")
        self.assertEqual(len(services), 12)
        self.assertEqual(
            {s["image"] for s in services.values()},
            {host.PREFIX + n + "@" + DIGEST for n in IMAGES},
        )
        self.assertEqual(sum("healthcheck" in s for s in services.values()), 7)
        self.assertEqual(
            [n for n, s in services.items() if "ports" in s], ["frontend-production"]
        )
        self.assertEqual(
            services["frontend-production"]["ports"][0]["host_ip"], "127.0.0.1"
        )
        for name, service in services.items():
            self.assertNotIn("build", service)
            if name.endswith("-migrations"):
                self.assertEqual(service["command"], ["alembic", "upgrade", "head"])

    def test_db(self):
        services = self.config("db")
        self.assertNotIn("ports", services["db"])
        self.assertEqual(
            services["db"]["volumes"][0]["source"], "/mnt/migaraje-data/postgres"
        )
        self.assertEqual(set(services["db"]["networks"]), {"blue", "green"})


if __name__ == "__main__":
    unittest.main(verbosity=2)

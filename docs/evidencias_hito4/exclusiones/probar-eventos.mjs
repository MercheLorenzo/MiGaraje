// Prueba local. Lee el YAML como datos y evalúa únicamente la expresión de trust.
// El argumento es la ruta a cd.yml. No ejecuta acciones, comandos del workflow ni llamadas a AWS.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { parse } from "yaml";
import { Lexer, Parser, Evaluator, data } from "@actions/expressions";

const raw = readFileSync(process.argv[2] ?? ".github/workflows/cd.yml", "utf8").replaceAll("\r\n", "\n");
const { on, jobs } = parse(raw);
assert.deepEqual(on.workflow_run.workflows, ["MiGaraje CI"]);
assert.deepEqual(on.workflow_run.types, ["completed"]);
assert.deepEqual(on.workflow_run.branches, ["main"]);
assert.deepEqual(Object.keys(on), ["workflow_run"]);
assert.deepEqual(jobs.audit.needs, "trust");
assert.deepEqual(jobs.images.needs, "audit");
assert.deepEqual(jobs.deploy.needs, ["audit", "images"]);
for (const name of ["audit", "images", "deploy"]) {
  assert.equal(jobs[name].if, undefined, name + " tiene una condición adicional, revisar la cadena");
}
const tokens = new Lexer(jobs.trust.if.trim()).lex().tokens;
const expr = new Parser(tokens, ["github", "vars"], []).parse();
const repo = "MercheLorenzo/MiGaraje";
const base = {
  head_branch: "main", conclusion: "success", event: "push",
  head_repository: { full_name: repo }, path: ".github/workflows/ci.yml"
};
function toContext(value) {
  if (typeof value === "string") return new data.StringData(value);
  return new data.Dictionary(...Object.entries(value).map(([key, item]) => ({key, value: toContext(item)})));
}
const cases = [
  ["push válido", {}, true],
  ["CI fallida", {conclusion: "failure"}, false],
  ["CI cancelada", {conclusion: "cancelled"}, false],
  ["rama feature", {head_branch: "feature/prueba"}, false],
  ["pull request", {event: "pull_request"}, false],
  ["CI manual", {event: "workflow_dispatch"}, false],
  ["origen externo", {head_repository: {full_name: "externo/MiGaraje"}}, false],
  ["otro workflow", {path: ".github/workflows/otro.yml"}, false],
  ["CD desactivado", {}, false, "false"],
  ["variable ausente", {}, false, null],
  ["otra copia del repositorio", {}, false, "true", "externo/MiGaraje"]
];
console.log("SHA-256 cd.yml (LF) " + createHash("sha256").update(raw).digest("hex"));
console.log("workflow_run y dependencias de audit, images y deploy verificados");
for (const [label, change, expected, enabled = "true", repository = repo] of cases) {
  const ctx = toContext({
    vars: enabled === null ? {} : {H4_ENABLED: enabled},
    github: {repository, event: {workflow_run: {...base, ...change}}}
  });
  const result = new Evaluator(expr, ctx).evaluate().coerceString();
  assert.equal(result, String(expected), label);
  console.log(label + "  trust.if=" + result);
}
console.log(cases.length + " casos correctos. Simulación local sin ejecución de jobs.");

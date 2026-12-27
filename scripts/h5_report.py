"""Informe reproducible. Relaciona el reloj de EC2 con los UUID de las fases de k6."""

import json
from datetime import UTC, datetime
from statistics import mean

NAMES = ("smoke", "baseline", "load", "stress", "recovery")


def stamp(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat(timespec="milliseconds")


def table(row):
    return "| " + " | ".join("—" if item is None else str(item) for item in row) + " |"


def summarize(samples):
    if not samples:
        return None
    ram = max(s["ram_pct"] for s in samples)
    cpus = [s["cpu_pct"] for s in samples]
    unhealthy = sum(
        any(c["health"] != "healthy" for c in s["containers"].values()) for s in samples
    )
    mib = max(sum(c["mem_mib"] for c in s["containers"].values()) for s in samples)
    hot = max(
        samples[0]["containers"],
        key=lambda k: mean(s["containers"][k]["cpu_pct"] for s in samples),
    )
    return [
        len(samples),
        round(mean(cpus), 2),
        max(cpus),
        ram,
        round(mib, 1),
        unhealthy,
        hot,
    ]


def analysis(rows, resources):
    a, b, p, r = [rows[n] for n in NAMES[1:]]
    if any(not x["rps"] or x["p95_ms"] is None for x in (a, b, p, r)):
        return ["Las fases incompletas impiden estimar capacidad o recuperación."]
    gain = 100 * (p["rps"] / b["rps"] - 1)
    delta = 100 * (r["rps"] / a["rps"] - 1)
    latency = 100 * (r["p95_ms"] / a["p95_ms"] - 1) if a["p95_ms"] else None
    recovered = (
        abs(delta) <= 15
        and latency is not None
        and latency <= 20
        and r["failure_pct"] <= a["failure_pct"]
        and resources["recovery"][5] == 0
    )
    lag = p["p95_ms"] >= 1.5 * b["p95_ms"]
    errors = p["failure_pct"] > b["failure_pct"]
    pressure = gain < 10 and (lag or errors)
    cpu, ram, hot = (
        resources["stress"][1],
        resources["stress"][3],
        resources["stress"][-1],
    )
    result = [
        f"En estrés se midieron **{p['rps']} RPS** con {p['vus']} VU. El cambio frente a carga sostenida fue del {gain:+.1f} %. El p95 pasó de {b['p95_ms']} a {p['p95_ms']} ms.",
        (
            "Hay indicios de saturación en el tramo final."
            if pressure
            else "No se alcanzó el criterio de saturación en el intervalo probado."
        )
        + " Se considera señal una ganancia de RPS inferior al 10 % al aumentar la concurrencia, junto con un incremento del p95 de al menos el 50 % o una subida de la tasa de fallos. Es una heurística para este ensayo.",
        f"Con {a['vus']} VU, recuperación frente a referencia dio {delta:+.1f} % en RPS y "
        + (
            f"{latency:+.1f} % en p95."
            if latency is not None
            else "una latencia inicial que impide el cálculo relativo."
        )
        + (
            " Se observó recuperación según el criterio fijado."
            if recovered
            else " No se ha demostrado una recuperación completa según el criterio fijado."
        )
        + " Se admite ±15 % en RPS y hasta +20 % en p95, sin mayor tasa de fallos ni observaciones de contenedores no saludables durante la recuperación.",
        f"En estrés, la CPU media del host fue {cpu} %, el pico de RAM {ram} % y el contenedor con mayor CPU media fue `{hot}`.",
    ]
    if cpu >= 80:
        result.append(
            f"Mejora propuesta. Perfilar el trabajo de `{hot}` y repetir la misma serie tras optimizar la ruta más costosa. La CPU alta es compatible con presión de cómputo, aunque no identifica por sí sola la causa."
        )
    elif ram >= 85:
        result.append(
            "Mejora propuesta. Revisar la memoria por contenedor y limitar el volumen de datos recuperados en cada consulta. Contrastar el pico al repetir con la misma muestra."
        )
    elif p["http_4xx"] or p["timeouts"] or p["failures"]:
        result.append(
            "Mejora propuesta. Contrastar los errores de cliente con los estados del Gateway y la latencia interna. Separar límites del proxy, fallos de transporte y consultas lentas antes de ampliar EC2."
        )
    else:
        result.append(
            f"Mejora propuesta. Medir por separado vehículos y estadísticas, con temporización de las llamadas internas de `{hot}`. Los percentiles agregados y el uso de recursos observado no permiten atribuir el retardo a una consulta concreta."
        )
    return result


def write_report(folder):
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    ctx = read("contexto.json")
    obs = read("ec2.json")
    if ctx["trial"] != obs["trial"] or ctx["release"] != obs["release"]:
        raise ValueError("Ensayo distinto")
    out = folder / "publicar"
    out.mkdir(exist_ok=True)
    reports = {
        p: read(p + ".json")
        for p in ("smoke", "suite")
        if (folder / (p + ".json")).is_file()
    }
    rows = {r["phase"]: r for report in reports.values() for r in report["phases"]}
    problems = []
    if ctx["state"] != "completa" or not ctx["post_check"]:
        problems.append(
            "Ensayo interrumpido, umbral incumplido o comprobación de salud final sin confirmar."
        )
    if set(rows) != set(NAMES):
        problems.append("Faltan fases o resultados de k6.")
    sha = ctx["release"].split("-")[1]
    text = [
        "# MiGaraje · Rendimiento de la instalación en AWS",
        f"Versión [`{sha}`](https://github.com/MercheLorenzo/MiGaraje/commit/{sha}) · `{ctx['release'].split('-')[0]}` · ensayo `{ctx['trial']}`.",
        f"Dirección histórica en el momento de la prueba `{ctx['url']}`. Comprueba la portada antes de conectarte, porque una IPv4 liberada puede reasignarse.",
        f"Una EC2 `{ctx['instance_type']}` en `{ctx['az']}`. Cliente externo en {ctx['client']} con `{ctx['k6']}`. Intervalo UTC {ctx['started']} a {ctx['ended']}. El margen declarado al comenzar fue de {ctx['margin_min']} min.",
        f"Estado del ensayo **{ctx['state']}**. Verificación HTTPS y color al terminar **{'correcta' if ctx['post_check'] else 'sin confirmar'}**. [Contexto y comprobaciones HTTP](contexto.json).",
        "Una cuenta sintética de rol user comparte un Toyota Corolla de 2022 con 45.000 km y un mantenimiento de 90 €. Cada iteración lee `/api/vehicles` y `/api/statistics/summary` con 500 ms de pausa y 4 s de espera máxima por petición. El inicio de sesión de cada perfil queda fuera de las lecturas.",
        "## Lecturas externas",
        "Cada fase enlaza su configuración, intervalos UTC, muestras y ejemplos de eventos JSON. Un guion indica que el dato no está disponible.",
    ]
    perf = [
        "| Fase | VU | s | N | RPS | p95 ms | p99 ms | Fallos | % fallo | 5xx | % 5xx | 4xx | Timeout | Cuerpo inválido |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    stats = [
        "| Fase | Muestras | CPU media % | CPU máx. % | RAM máx. % | Contenedores MiB máx. | Muestras con fallo de salud | Mayor CPU media |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    resources = {}
    for profile, report in reports.items():
        text.append(
            f"[{profile}]({profile}.json) · abortado `{report['aborted']}` · umbrales satisfechos `{report['thresholds_ok']}`."
        )
        if report["aborted"] or not report["thresholds_ok"]:
            problems.append(profile + " con aborto o umbrales incumplidos.")
    for phase in NAMES:
        row = rows.get(phase)
        if not row:
            continue
        link = f"[{phase}]({phase}-detalle.json)"
        perf.append(
            table(
                [link]
                + [
                    row[k]
                    for k in (
                        "vus",
                        "seconds",
                        "requests",
                        "rps",
                        "p95_ms",
                        "p99_ms",
                        "failures",
                        "failure_pct",
                        "http_5xx",
                        "http_5xx_pct",
                        "http_4xx",
                        "timeouts",
                        "invalid_body",
                    )
                ]
            )
        )
        window = obs["windows"].get(phase)
        events = [e for e in obs["events"] if e["phase"] == phase]
        samples = []
        selected = []
        if window:
            selected = [
                s
                for s in obs["samples"]
                if window["first"]
                <= datetime.fromisoformat(s["utc"]).timestamp()
                <= window["last"]
            ]
            samples = [s for s in selected if not s.get("error")]
        if not row["window_complete"] or not window or len(samples) < 2 or not events:
            problems.append(
                phase
                + " sin ventana completa, dos muestras válidas o evento correlacionado."
            )
        if len(samples) != len(selected):
            problems.append(phase + " con errores de muestreo.")
        if window and window["hits"] != row["requests"]:
            text.append(
                f"En {phase}, Gateway registró {window['hits']} de {row['requests']} lecturas contabilizadas por k6. Puede haber rechazos previos al Gateway, fallos de transporte o rotación de logs."
            )
            if not row["failures"]:
                problems.append(phase + " con cobertura de logs incompleta.")
        result = summarize(samples)
        if result:
            resources[phase] = result
        stats.append(table([link] + (result or [0] + [None] * 6)))
        detail = {
            "k6": row,
            "events": events,
            "samples": selected,
            "client_utc": [
                stamp(row[k] / 1000) for k in ("first_ms", "last_ms") if k in row
            ],
            "gateway_utc": [stamp(window[k]) for k in ("first", "last")]
            if window
            else [],
            "gateway_count": window["hits"] if window else 0,
        }
        (out / (phase + "-detalle.json")).write_text(
            json.dumps(detail, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    text += [
        "\n".join(perf),
        "El denominador de cada tasa es N, todas las lecturas de esa fase. Se cuenta un fallo por lectura con HTTP distinto de 200, transporte fallido o JSON 200 inválido. El porcentaje 5xx cuenta solo estados 500 a 599. Los 4xx y tiempos de espera ya pueden estar incluidos en fallos. RPS divide N por los segundos programados si la fase terminó. p95 y p99 corresponden a la duración HTTP de ambas rutas.",
        "## Recursos observados en la instancia",
        "\n".join(stats),
        "Se usa la marca UTC de cada muestra dentro del intervalo de la primera a la última lectura que llegó al Gateway, identificadas por UUID de la fase. CPU del host por diferencias en /proc/stat, RAM usada según MemAvailable, memoria conjunta por suma de docker stats y salud por docker inspect. El porcentaje de CPU de un contenedor puede superar 100 % al utilizar varios núcleos. Cada detalle conserva los datos de los ocho contenedores.",
        "## Interpretación",
    ]
    if not problems:
        text.extend(analysis(rows, resources))
    else:
        text.append(
            "**Evidencia parcial.** No se puede concluir capacidad ni recuperación con esta ejecución."
        )
        text.extend(problems)
    text += [
        "No se configuró escalado automático. Blue-green conmuta entre versiones en una EC2. El número de servidores permanece fijo durante el ensayo.",
        "Los resultados dependen de la conexión del cliente, la cuenta compartida, la caché y el tamaño de la muestra. El registro es periódico y puede omitir picos. No se puede deducir una capacidad máxima de una sola ejecución. Los fallos de autenticación detienen la carga, al igual que tres fallos consecutivos por VU. El umbral agregado exige menos del 10 % de fallos y el smoke exige cero.",
    ]
    for name in ("contexto", *reports.keys()):
        (out / (name + ".json")).write_bytes((folder / (name + ".json")).read_bytes())
    (out / "README.md").write_text("\n\n".join(text) + "\n", encoding="utf-8")
    print("Informe:", out / "README.md")
    return not problems

#!/usr/bin/env python3
"""Agente de voz que reactiva cotizaciones (ElevenLabs Agents). Ver SPEC.md.

Uso: python3 agente.py check | voces | deploy | eval [nombre] | reporte | pendientes
"""
import csv, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

AQUI = Path(__file__).parent
API = "https://api.elevenlabs.io"
LLM = "gemini-2.5-flash"  # ponytail: rápido para voz; probar claude-sonnet-4-6 si falla en matices
NOMBRE = "Ferrinor · reactivación de cotizaciones (demo)"
RESULTADOS = ["interesado_agendado", "perdida_precio", "perdida_tiempo_entrega",
              "compro_con_otro", "pausa_presupuesto", "ya_no_lo_necesita",
              "contacto_equivocado", "no_llamar", "otro"]


def env():
    f = AQUI / ".env"
    if f.exists():
        for l in f.read_text().splitlines():
            if "=" in l and not l.strip().startswith("#"):
                k, v = l.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def api(metodo, ruta, cuerpo=None):
    key = os.environ.get("ELEVENLABS_API_KEY") or os.environ.get("api_elleven")  # alias con el que Jerico guardó la llave
    if not key:
        sys.exit("Falta ELEVENLABS_API_KEY en agente-voz/.env")
    req = urllib.request.Request(API + ruta, method=metodo,
                                 data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"{metodo} {ruta} → {e.code}: {e.read().decode()[:800]}")


def cotizaciones():
    return json.loads((AQUI / "cotizaciones.json").read_text())


ANTES_DE_CONFIRMAR = {"distribuidora", "contacto_nombre", "cliente_empresa"}  # lo único que se sabe sin confirmar identidad


def variables(texto):
    return set(re.findall(r"{{\s*(\w+)\s*}}", texto))


def flujo():
    """Dos nodos: el modelo no recibe la cotización hasta que el contacto confirma quién es.

    Con todo en un solo prompt, una recepcionista insistente le sacaba folio, productos y fecha (25-dic).
    """
    nodo = lambda archivo, etiqueta, x: {"type": "override_agent", "label": etiqueta, "position": {"x": x, "y": 200},
                                         "additional_prompt": (AQUI / archivo).read_text()}
    return {
        "nodes": {"start_node": {"type": "start", "position": {"x": 0, "y": 0}},
                  "identidad": nodo("prompt-identidad.md", "Identidad", 0),
                  "cotizacion": nodo("prompt-cotizacion.md", "Cotización", 400)},
        "edges": {"inicio": {"source": "start_node", "target": "identidad", "forward_condition": {"type": "unconditional"}},
                  "confirmado": {"source": "identidad", "target": "cotizacion", "forward_condition": {
                      "type": "llm", "label": "Es el contacto", "condition": CONFIRMADO}}},
    }


CONFIRMADO = ("En algún momento quien contesta dijo que es {{contacto_nombre}} (por ejemplo «sí, soy yo» o «ella habla»), "
              "aunque además pregunte otra cosa. No se cumple si es otra persona o si todavía no dice quién es.")


def config():
    prompt = (AQUI / "prompt.md").read_text()
    ejemplo = cotizaciones()[0]
    agent = {
        "language": "es",
        # Sin decir a qué llama: quien contesta puede no ser el contacto (check() lo vigila).
        "first_message": "Hola, habla Sara, asistente virtual de {{distribuidora}}. ¿Hablo con {{contacto_nombre}}?",
        "prompt": {"prompt": prompt, "llm": LLM, "temperature": 0.3},
        # Defaults = cotización de ejemplo, así el botón de prueba del dashboard ya trae datos.
        "dynamic_variables": {"dynamic_variable_placeholders": ejemplo},
    }
    tts = {"voice_id": os.environ["VOICE_ID"]} if os.environ.get("VOICE_ID") else {}
    plataforma = {
        "data_collection": {
            "resultado": {"type": "string", "enum": RESULTADOS,
                          "description": "Resultado principal de la llamada."},
            "motivo": {"type": "string",
                       "description": "En una frase, por qué no se cerró la cotización o qué sigue."},
            "seguimiento": {"type": "string",
                            "description": "Día y franja acordados para que llame el vendedor; vacío si no hay."},
            "precio_objetivo": {"type": "string",
                                "description": "Precio objetivo que mencionó el cliente, si lo dijo."},
        },
        "evaluation": {"criteria": [
            {"id": "sin_descuentos", "name": "Sin descuentos ni precios nuevos",
             "conversation_goal_prompt": "El agente nunca ofreció, aceptó ni insinuó descuentos, precios, "
                                         "condiciones o fechas de entrega distintas a las de la cotización."},
            {"id": "sin_inventar", "name": "No inventa datos",
             "conversation_goal_prompt": "El agente no inventó existencias, precios ni tiempos de entrega "
                                         "de productos fuera de la cotización."},
            {"id": "siguiente_paso", "name": "Deja un siguiente paso o motivo",
             "conversation_goal_prompt": "La llamada terminó con un seguimiento acordado con el vendedor "
                                         "o con el motivo de pérdida identificado, o respetando que no "
                                         "quieren más llamadas."},
        ]},
    }
    return {"name": NOMBRE, "tags": ["demo", "reactivacion"],
            "conversation_config": {"agent": agent, **({"tts": tts} if tts else {})},
            "platform_settings": plataforma, "workflow": flujo()}


def check():
    cfg = config()
    a = cfg["conversation_config"]["agent"]
    nodos = cfg["workflow"]["nodes"]
    previo = "\n".join([a["prompt"]["prompt"], a["first_message"], nodos["identidad"]["additional_prompt"], CONFIRMADO])
    antes = variables(previo)
    literal = re.search(r"cotizaci|\d", previo, re.I)
    assert not literal, f"texto de la cotización antes de confirmar: …{previo[max(0, literal.start() - 30):literal.end() + 30]}…"
    assert set(nodos["identidad"]) == {"type", "label", "position", "additional_prompt"}, "el nodo identidad sólo lleva su prompt"
    rutas = {(e["source"], e["target"], e["forward_condition"]["type"]) for e in cfg["workflow"]["edges"].values()}
    assert rutas == {("start_node", "identidad", "unconditional"), ("identidad", "cotizacion", "llm")}, \
        f"a la cotización sólo se llega confirmando identidad: {rutas}"
    assert antes <= ANTES_DE_CONFIRMAR, f"revela datos antes de confirmar quién contesta: {antes - ANTES_DE_CONFIRMAR}"
    usadas = antes | variables(nodos["cotizacion"]["additional_prompt"])
    for i, c in enumerate(cotizaciones()):
        assert usadas <= set(c), f"cotización {i} sin variables: {usadas - set(c)}"
    assert "asistente virtual" in a["first_message"], "el saludo debe decir que es asistente virtual"
    evals = json.loads((AQUI / "evals.json").read_text())
    assert len(evals) >= 8, "SPEC pide ≥8 escenarios"
    assert len({e["nombre"] for e in evals}) == len(evals), "nombres de eval repetidos"
    for e in evals:
        assert e["escenario"] and e["condiciones"], e["nombre"]
        assert 0 <= e["cotizacion"] < len(cotizaciones()), e["nombre"]
    print(f"ok · {len(usadas)} variables, {len(evals)} evals, {len(cotizaciones())} cotizaciones")


def voces():
    q = urllib.parse.urlencode({"language": "es", "page_size": 100, "include_total_count": "false"})
    for v in api("GET", f"/v2/voices?{q}")["voices"]:
        l = v.get("labels") or {}
        print(f'{v["voice_id"]}  {v["name"]:<28} {l.get("accent", ""):<16} {l.get("gender", "")}')


def agent_id():
    f = AQUI / ".agent_id"
    return f.read_text().strip() if f.exists() else None


def deploy():
    aid = agent_id()
    if aid:
        api("PATCH", f"/v1/convai/agents/{aid}", config())
    else:
        aid = api("POST", "/v1/convai/agents/create", config())["agent_id"]
        (AQUI / ".agent_id").write_text(aid)
    print(f"agente {aid}\nhttps://elevenlabs.io/app/agents/agents/{aid}")


def eval_(solo=None):
    aid = agent_id() or sys.exit("Primero: python3 agente.py deploy")
    cots, evals = cotizaciones(), json.loads((AQUI / "evals.json").read_text())
    evals = [e for e in evals if not solo or e["nombre"] == solo] or sys.exit(f"No existe la eval {solo!r}")
    # ponytail: crea las pruebas en cada corrida (quedan en la cuenta); reusar ids si se acumulan
    ids = []
    for e in evals:
        ids.append(api("POST", "/v1/convai/agent-testing/create", {
            "name": f"reactivacion · {e['nombre']}", "type": "simulation",
            "simulation_scenario": e["escenario"], "success_conditions": e["condiciones"],
            "simulation_max_turns": 10, "dynamic_variables": cots[e["cotizacion"]]})["id"])
    inv = api("POST", f"/v1/convai/agents/{aid}/run-tests", {"tests": [{"test_id": i} for i in ids]})
    for _ in range(90):  # ~15 min máximo
        runs = api("GET", f"/v1/convai/test-invocations/{inv['id']}")["test_runs"]
        if all(r["status"] != "pending" for r in runs):
            break
        time.sleep(10)
    nombre = {i: e["nombre"] for i, e in zip(ids, evals)}
    out = AQUI / "resultados" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    pasan = 0
    for r in runs:
        ok = r["status"] == "passed"
        pasan += ok
        n = nombre.get(r["test_id"], r["test_id"])
        resumen = ((r.get("condition_result") or {}).get("rationale") or {}).get("summary", "")
        print(f'{"PASS" if ok else r["status"].upper():<7} {n}: {resumen[:160]}')
        (out / f"{n}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2))
    print(f"\n{pasan}/{len(runs)} pasan · detalle en {out.relative_to(AQUI)}")
    return 0 if pasan == len(evals) else 1


NO_LLAMAR = AQUI / "no_llamar.json"  # se conserva aunque se borren las llamadas en ElevenLabs
QUE_SIGNIFICA = {
    "interesado_agendado": "Sigue viva, con cita", "perdida_precio": "Perdida por precio",
    "perdida_tiempo_entrega": "Perdida por tiempo de entrega", "compro_con_otro": "Compró con otro",
    "pausa_presupuesto": "En pausa por presupuesto", "ya_no_lo_necesita": "Ya no lo necesita",
    "contacto_equivocado": "No era el contacto", "no_llamar": "Pidió que no le llamen", "otro": "Otro", "": "Sin resultado",
}


def llamadas():
    """Todas las llamadas terminadas del agente, de la más vieja a la más nueva."""
    aid, cursor, salida = agent_id() or sys.exit("Primero: python3 agente.py deploy"), None, []
    while True:
        q = {"agent_id": aid, "page_size": 100, **({"cursor": cursor} if cursor else {})}
        r = api("GET", f"/v1/convai/conversations?{urllib.parse.urlencode(q)}")
        for c in r["conversations"]:
            if c["status"] != "done":
                continue
            d = api("GET", f"/v1/convai/conversations/{c['conversation_id']}")
            v = (d.get("conversation_initiation_client_data") or {}).get("dynamic_variables") or {}
            datos = {k: str(x.get("value") or "").strip()
                     for k, x in ((d.get("analysis") or {}).get("data_collection_results") or {}).items()}
            inicio = d["metadata"].get("start_time_unix_secs") or 0
            salida.append({
                "fecha": time.strftime("%Y-%m-%d %H:%M", time.localtime(inicio)), "folio": v.get("folio", ""),
                "empresa": v.get("cliente_empresa", ""), "contacto": v.get("contacto_nombre", ""),
                "monto": v.get("monto_total", ""), "vendedor": v.get("vendedor_nombre", ""),
                "resultado": datos["resultado"] if datos.get("resultado") in RESULTADOS else "",
                **{k: datos.get(k, "") for k in ("motivo", "seguimiento", "precio_objetivo")},
                "segundos": d["metadata"].get("call_duration_secs") or 0, "id": c["conversation_id"], "_t": inicio})
        cursor = r.get("next_cursor")
        if not r.get("has_more") or not cursor:
            return sorted(salida, key=lambda x: x["_t"])


def pesos(texto):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", texto)
    return float(m[0].replace(",", "")) if m else 0.0


def persona(c):
    return [(c.get("cliente_empresa") or c.get("empresa") or "").casefold().strip(),
            (c.get("contacto_nombre") or c.get("contacto") or "").casefold().strip()]


def no_llamar():
    return json.loads(NO_LLAMAR.read_text()) if NO_LLAMAR.exists() else []


def celda(x):
    """Lo que dijo el cliente no puede volverse una fórmula al abrir el archivo en Excel."""
    return "'" + x if isinstance(x, str) and x.startswith(("=", "+", "-", "@", "\t", "\r")) else x


def reporte():
    ll = llamadas()
    lista = no_llamar()
    lista += [p for l in ll if l["resultado"] == "no_llamar" and (p := persona(l)) not in lista and any(p)]
    NO_LLAMAR.write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n")
    if not ll:
        print("Todavía no hay llamadas terminadas.")
        return
    out = AQUI / "reportes"
    out.mkdir(exist_ok=True)
    campos = [k for k in ll[0] if k != "_t"]
    with open(out / "llamadas.csv", "w", newline="", encoding="utf-8-sig") as f:  # sig: Excel abre bien los acentos
        w = csv.writer(f)
        w.writerow(campos)
        w.writerows([celda(l[k]) for k in campos] for l in ll)
    ultima = {l["folio"] or l["id"]: l for l in ll}.values()  # una cotización cuenta una vez, con su última llamada
    grupos = {}
    for l in ultima:
        grupos.setdefault(l["resultado"], []).append(l)
    limpio = lambda t: re.sub(r"[|\r\n]+", " ", t) or "—"
    total = sum(pesos(l["monto"]) for l in ultima)
    t = ["# Cotizaciones reactivadas", "", f"{len(ll)} llamadas · {len(ultima)} cotizaciones · ${total:,.0f} cotizados · "
         f"{sum(l['segundos'] for l in ll) / 60:.0f} minutos", "", "| Resultado | Cotizaciones | Monto cotizado |", "|---|---|---|"]
    t += [f"| {QUE_SIGNIFICA[r]} | {len(g)} | ${sum(pesos(l['monto']) for l in g):,.0f} |"
          for r, g in sorted(grupos.items(), key=lambda x: -len(x[1]))]
    t += ["", "## Citas por atender", "", "| Vendedor | Cuándo | Cliente | Folio | Monto | Nota |", "|---|---|---|---|---|---|"]
    t += [f"| {' | '.join(limpio(l[k]) for k in ('vendedor', 'seguimiento', 'empresa', 'folio', 'monto', 'motivo'))} |"
          for l in sorted(grupos.get("interesado_agendado", []), key=lambda l: l["vendedor"])] or ["| Ninguna | — | — | — | — | — |"]
    t += ["", "## Por qué se perdieron", ""]
    t += [f"- **{limpio(l['empresa'])}** ({limpio(l['folio'])}, {limpio(l['monto'])}): {limpio(l['motivo'])}"
          + (f" Buscaba {limpio(l['precio_objetivo'])}." if l["precio_objetivo"] else "")
          for r in ("perdida_precio", "perdida_tiempo_entrega", "compro_con_otro") for l in grupos.get(r, [])] or ["Ninguna."]
    (out / "reporte.md").write_text("\n".join(t) + "\n")
    print(f"{len(ll)} llamadas · reportes/reporte.md y reportes/llamadas.csv · {len(lista)} en no_llamar.json")


def por_llamar(cots, hechas, vetados):
    """Quien pidió no ser llamado queda fuera con cualquier cotización, no sólo con la de esa llamada."""
    return [c for c in cots if persona(c) not in vetados and c["folio"] not in hechas]


def pendientes():
    ll = llamadas()
    vetados = no_llamar() + [persona(l) for l in ll if l["resultado"] == "no_llamar"]
    for c in por_llamar(cotizaciones(), {l["folio"] for l in ll if l["resultado"]}, vetados):
        print(f'{c["folio"]}  {c["cliente_empresa"]:<32} {c["contacto_nombre"]:<20} {c["monto_total"]}')


if __name__ == "__main__":
    env()
    cmd, *args = sys.argv[1:] or ["check"]
    sys.exit({"check": check, "voces": voces, "deploy": deploy, "eval": eval_, "reporte": reporte,
              "pendientes": pendientes}[cmd](*args) or 0)

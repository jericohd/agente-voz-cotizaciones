#!/usr/bin/env python3
"""Agente de voz que reactiva cotizaciones (ElevenLabs Agents). Ver SPEC.md.

Uso: python3 agente.py check | voces | deploy | eval [nombre]
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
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


if __name__ == "__main__":
    env()
    cmd, *args = sys.argv[1:] or ["check"]
    sys.exit({"check": check, "voces": voces, "deploy": deploy, "eval": eval_}[cmd](*args) or 0)

"""Corre con: python3 test_reporte.py. API falsa con la forma del esquema oficial de ElevenLabs."""
import csv, json, tempfile
from pathlib import Path

import agente

COT = agente.json.loads((agente.AQUI / "cotizaciones.json").read_text())
AQUI = agente.AQUI = Path(tempfile.mkdtemp())
agente.NO_LLAMAR = AQUI / "no_llamar.json"
(AQUI / ".agent_id").write_text("a1")
(AQUI / "cotizaciones.json").write_text(json.dumps(COT))


def conv(i, cot, t, **datos):
    return {"conversation_id": f"c{i}", "status": "done", "metadata": {"start_time_unix_secs": t, "call_duration_secs": 90},
            "conversation_initiation_client_data": {"dynamic_variables": COT[cot]},
            "analysis": {"data_collection_results": {k: {"value": v} for k, v in datos.items()}}}


C = [conv(1, 0, 100, resultado="otro", motivo="No contestó"),
     conv(2, 0, 200, resultado="interesado_agendado", seguimiento="jueves | en la mañana", motivo="=HYPERLINK(\"x\")"),
     conv(3, 1, 150, resultado="perdida_precio", motivo="15% más barato", precio_objetivo="55 mil"),
     conv(4, 2, 160, resultado="no_llamar"),
     conv(5, 1, 50, resultado="inventado", motivo=None),
     {"conversation_id": "c6", "status": "in-progress"}]


def api(metodo, ruta, cuerpo=None):
    assert metodo == "GET"  # el reporte nunca cambia nada en la cuenta
    if "?" in ruta:
        return {"conversations": C[3:], "has_more": False, "next_cursor": None} if "cursor=dos" in ruta else \
            {"conversations": C[:3], "has_more": True, "next_cursor": "dos"}
    return next(c for c in C if c["conversation_id"] == ruta.rsplit("/", 1)[1])


agente.api = api
agente.reporte()
md = (AQUI / "reportes/reporte.md").read_text()
assert "5 llamadas · 3 cotizaciones · $124,700 cotizados" in md, md
assert "| Sigue viva, con cita | 1 | $38,600 |" in md and "| Adrián Elizondo | jueves   en la mañana |" in md, md
assert "Buscaba 55 mil." in md and "Sin resultado" not in md  # cuenta la última llamada de cada folio
filas = list(csv.DictReader(open(AQUI / "reportes/llamadas.csv", encoding="utf-8-sig")))
assert len(filas) == 5 and filas[0]["resultado"] == "" and any(f["motivo"].startswith("'=") for f in filas)
assert agente.no_llamar() == [["herrajes y troquelados de león", "sofía bernal"]]

# Aunque ElevenLabs borre las llamadas, quien pidió no ser llamado sigue fuera, también con otra cotización
C.clear()
C.append(conv(7, 0, 300))
agente.reporte()
otra = {**COT[2], "folio": "COT-NUEVA", "contacto_nombre": " Sofía Bernal "}
assert [c["folio"] for c in agente.por_llamar(COT + [otra], set(), agente.no_llamar())] == [COT[0]["folio"], COT[1]["folio"]]
C.clear()
agente.reporte()
print("ok · reporte, citas, no llamar")

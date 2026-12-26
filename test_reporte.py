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
     {**conv(6, 0, 400), "status": "in-progress"}]


def api(metodo, ruta, cuerpo=None):
    assert metodo == "GET"  # el reporte nunca cambia nada en la cuenta
    if "?" in ruta:
        return {"conversations": C[3:], "has_more": False, "next_cursor": None} if "cursor=dos" in ruta else \
            {"conversations": C[:3], "has_more": True, "next_cursor": "dos"}
    if ruta.endswith("/rota"):
        raise SystemExit("404")
    return next(c for c in C if c["conversation_id"] == ruta.rsplit("/", 1)[1])


agente.api = api
agente.reporte()
md = (AQUI / "reportes/reporte.md").read_text()
assert "5 llamadas · 3 cotizaciones · $124,700 cotizados" in md, md
assert "| Sigue viva, con cita | 1 | $38,600 |" in md and "| Adrián Elizondo | jueves   en la mañana |" in md, md
assert "Buscaba 55 mil." in md and "Sin resultado" not in md  # cuenta la última llamada de cada folio
filas = list(csv.DictReader(open(AQUI / "reportes/llamadas.csv", encoding="utf-8-sig")))
assert len(filas) == 5 and filas[0]["resultado"] == "" and any(f["motivo"].startswith("'=") for f in filas)
VETO = {"empresa": "herrajes y troquelados de leon", "contacto": "sofia bernal", "folio": COT[2]["folio"]}
assert agente.no_llamar() == [VETO]

# Aunque ElevenLabs borre las llamadas, quien pidió no ser llamado sigue fuera, también con otra cotización
C.clear()
agente.reporte()
folios = lambda cots, ll=(): [c["folio"] for c in agente.por_llamar(cots, ll, agente.no_llamar())]
for empresa, contacto in [("Herrajes y Troquelados de León", " Sofía  Bernal "), ("HERRAJES Y TROQUELADOS DE LEON, S.A. DE C.V.", "Sofia Bernal"),
                          ("Herrajes y Troquelados de León SA de CV", "Sofi\u0301a Bernal")]:
    assert folios([{**COT[2], "folio": "NUEVA", "cliente_empresa": empresa, "contacto_nombre": contacto}]) == [], empresa
assert folios([{**COT[2], "folio": "OTRA", "cliente_empresa": "Aceros SA", "contacto_nombre": "Sofía Bernal"}]) == ["OTRA"]  # homónima
assert folios(COT) == [COT[0]["folio"], COT[1]["folio"]]

# El veto se guarda desde `pendientes`, aunque otra llamada no se pueda leer; y entonces no da la lista
agente.NO_LLAMAR.unlink()
C[:] = [conv(8, 2, 10, resultado="no_llamar"), {"conversation_id": "rota", "status": "done"}]
api_real = agente.api
agente.api = lambda m, r, c=None: {"conversations": C, "has_more": True, "next_cursor": "igual"} if "?" in r else api_real(m, r, c)
for _ in range(2):  # también prueba que un cursor repetido no se cicla
    try:
        agente.pendientes()
        raise AssertionError("debía negarse")
    except SystemExit as e:
        assert "No doy la lista" in str(e)
assert agente.no_llamar() == [VETO]
agente.api = api_real

# En curso o fallida: ese folio no está libre. Con cita previa y luego veto: sin cita en el reporte
C[:] = [{**conv(9, 0, 10), "status": "processing"}, {**conv(10, 1, 10), "status": "failed"}]
assert folios(COT, agente.llamadas()[0]) == []
C[:] = [{**conv(11, 2, 10, resultado="interesado_agendado", motivo="<img src=x> [clic](http://x)", seguimiento="lunes")}]
C[0]["conversation_initiation_client_data"] = {"dynamic_variables": {**COT[2], "folio": "VIEJA", "monto_total": 21900}}
agente.reporte()
assert "| Ninguna |" in (AQUI / "reportes/reporte.md").read_text()
C[:] = [conv(12, 0, 10, resultado="perdida_precio", motivo="<img src=x> [clic](http://x)")]
agente.reporte()
assert "<img" not in (md := (AQUI / "reportes/reporte.md").read_text()) and "[clic]" not in md

for texto, n in [("38,600 pesos más IVA", 38600), ("38.600", 38600), ("1 200 000 pesos", 1.2e6), ("55 mil", 55000), ("1.2 millones", 1.2e6),
                 ("$1,200.50", 1200.5), (21900, 21900), (None, 0), ("sin monto", 0)]:
    assert agente.pesos(texto) == n, (texto, agente.pesos(texto))

agente.NO_LLAMAR.write_text('[{"empresa": "a"')
try:
    agente.pendientes()
    raise AssertionError("debía detenerse")
except SystemExit as e:
    assert "dañado" in str(e)
print("ok · reporte, citas, no llamar")

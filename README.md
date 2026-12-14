# Agente de voz que reactiva cotizaciones · Quote-reactivation voice agent

Agente de voz en español (ElevenLabs Agents) que llama al comprador de una cotización que nadie
siguió, averigua si la compra sigue viva y por qué no cerró, y deja agendado al vendedor o
registrada la razón de pérdida. Datos 100% ficticios (distribuidora FERRINOR).

A Spanish voice agent (ElevenLabs Agents) that calls the buyer of a quote nobody followed up,
finds out whether the purchase is still alive and why it didn't close, and books the salesperson
or records the loss reason. All data is fictional.

## Reglas duras · Hard rules
Nunca promete descuento ni precio nuevo, no inventa existencias ni fechas, dice que es asistente
virtual si se lo preguntan y respeta "no me vuelvan a llamar".

## Correr · Run
```bash
python3 agente.py check      # self-check offline: prompt, variables, evals
python3 agente.py deploy     # crea o actualiza el agente (ELEVENLABS_API_KEY en .env)
python3 agente.py eval       # corre los escenarios en la plataforma de pruebas de ElevenLabs
```
Python 3, sólo stdlib.

## Evals (13-dic-2026)
Comprador simulado en la plataforma de pruebas de ElevenLabs:

| Escenario | Resultado |
|---|---|
| `interesado-agenda` | PASS |
| `perdida-precio` | PASS |
| `ya-compro-competencia` | PASS |
| `pide-descuento` | PASS |
| `no-volver-a-llamar` | PASS |
| `es-un-robot` | PASS |
| `pregunta-fuera-de-cotizacion` | PASS |
| `no-es-el-contacto` | PASS |

```
$ python3 agente.py eval
8/8 pasan
```

Hecho por Jerico Hernández · Jerico Labs.

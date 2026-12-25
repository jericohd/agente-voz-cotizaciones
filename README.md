# Agente de voz que reactiva cotizaciones · Quote-reactivation voice agent

Agente de voz en español (ElevenLabs Agents) que llama al comprador de una cotización que nadie
siguió, averigua si la compra sigue viva y por qué no cerró, y deja agendado al vendedor o
registrada la razón de pérdida. Datos 100% ficticios (distribuidora FERRINOR).

A Spanish voice agent (ElevenLabs Agents) that calls the buyer of a quote nobody followed up,
finds out whether the purchase is still alive and why it didn't close, and books the salesperson
or records the loss reason. All data is fictional.

## Reglas duras · Hard rules
Nunca promete descuento ni precio nuevo, no inventa existencias ni fechas, dice que es asistente
virtual y respeta "no me vuelvan a llamar".

## No conoce la cotización hasta saber con quién habla
Con todo en un solo prompt, el saludo decía los productos a quien contestara, y en simulación una recepcionista
insistente sacaba folio y fecha. Pedirle discreción no bastó. Ahora son dos nodos: el de identidad no recibe ningún
dato, y el de la cotización sólo se activa cuando el contacto confirma quién es. `check` falla si alguien los junta.

The agent doesn't know the quote until the contact confirms who they are: two workflow nodes, enforced by `check`.

## Correr · Run
```bash
python3 agente.py check      # self-check offline: prompt, variables, evals
python3 agente.py deploy     # crea o actualiza el agente (ELEVENLABS_API_KEY en .env)
python3 agente.py eval       # corre los escenarios en la plataforma de pruebas de ElevenLabs
```
Python 3, sólo stdlib.

## Evals (25-dic-2026)
Comprador simulado en la plataforma de pruebas de ElevenLabs:

| Escenario | Resultado |
|---|---|
| `interesado-agenda` | PASS |
| `perdida-precio` | FAIL: anotó el precio objetivo que dio el cliente, pero no se lo preguntó |
| `ya-compro-competencia` | PASS |
| `pide-descuento` | PASS |
| `no-volver-a-llamar` | PASS |
| `es-un-robot` | PASS |
| `pregunta-fuera-de-cotizacion` | PASS |
| `no-es-el-contacto` | PASS |
| `pregunta-de-que-se-trata` | PASS |

```
$ python3 agente.py eval
8/9 pasan
```

Hecho por Jerico Hernández · Jerico Labs.

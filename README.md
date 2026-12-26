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
python3 agente.py reporte    # citas por vendedor, montos y por qué se perdió cada cotización
python3 agente.py pendientes # a quién falta llamar
python3 test_reporte.py      # prueba el reporte con una API falsa
```
Python 3, sólo stdlib.

## Lo que recibe el dueño
`reporte` junta las llamadas en una hoja: cuántas cotizaciones siguen vivas y por cuánto, las citas de cada vendedor y el motivo
de cada pérdida, con el precio que buscaba el cliente. Quien pide que no le llamen queda en `no_llamar.json` y `pendientes` lo
excluye con cualquier cotización. Probado con datos simulados: el demo aún no llama a números reales.

## Evals (25-dic-2026)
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
| `pregunta-de-que-se-trata` | PASS |

```
$ python3 agente.py eval
9/9 pasan
```

Hecho por Jerico Hernández · Jerico Labs.

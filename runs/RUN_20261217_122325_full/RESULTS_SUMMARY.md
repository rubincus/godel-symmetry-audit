# Resultados de la corrida RUN_20261217_122325_full

Modo: full. Configuracion: cpu. Tiempo de pared: 6 min 16 s.

## Experimentos

| Exp | Estado | Dispositivo | Tiempo | Titulo |
|---|---|---|---|---|
| E10 | CIERRA | cpu | 6 min 16 s | Codificador SMT contra la semantica literal, por mundo y por axioma retirado |

## Matriz de cierre

| Enunciado | Clase | Estado | Evidencia |
|---|---|---|---|
| A1 | axioma | SIN_EVIDENCIA |  |
| A2 | axioma | SIN_EVIDENCIA |  |
| A3 | axioma | SIN_EVIDENCIA |  |
| A4 | axioma | SIN_EVIDENCIA |  |
| A5 | axioma | SIN_EVIDENCIA |  |
| D1 | definicion | SIN_EVIDENCIA |  |
| D2 | definicion | SIN_EVIDENCIA |  |
| D3 | definicion | SIN_EVIDENCIA |  |
| A1a | axioma | SIN_EVIDENCIA |  |
| A4b | axioma | SIN_EVIDENCIA |  |
| D1A | definicion | SIN_EVIDENCIA |  |
| D2A | definicion | SIN_EVIDENCIA |  |
| T0 | teorema (conocido) | SIN_EVIDENCIA |  |
| T1 | teorema | SIN_EVIDENCIA |  |
| L2 | lema | SIN_EVIDENCIA |  |
| L1 | lema | SIN_EVIDENCIA |  |
| L3 | lema | SIN_EVIDENCIA |  |
| L4 | lema | SIN_EVIDENCIA |  |
| L5 | lema | SIN_EVIDENCIA |  |
| T2 | teorema de estructura | SIN_EVIDENCIA |  |
| C2 | contraejemplo | SIN_EVIDENCIA |  |
| C3 | contraejemplo | SIN_EVIDENCIA |  |
| T3 | teorema | SIN_EVIDENCIA |  |
| T4 | teorema | SIN_EVIDENCIA |  |
| T5 | teorema | SIN_EVIDENCIA |  |
| T6 | proposicion | SIN_EVIDENCIA |  |
| M1 | afirmacion empirica | SIN_EVIDENCIA |  |
| M2 | afirmacion empirica | SIN_EVIDENCIA |  |
| M3 | afirmacion empirica | SIN_EVIDENCIA |  |
| T7 | teorema | SIN_EVIDENCIA |  |
| T8 | teorema | SIN_EVIDENCIA |  |
| T9 | teorema | SIN_EVIDENCIA |  |
| T10 | teorema | SIN_EVIDENCIA |  |
| T11 | teorema | SIN_EVIDENCIA |  |
| T12 | teorema | SIN_EVIDENCIA |  |
| T13 | teorema | SIN_EVIDENCIA |  |
| M4 | afirmacion empirica | SIN_EVIDENCIA |  |
| V1 | empirica | SIN_EVIDENCIA |  |
| V2 | empirica | CIERRA | E10: desacuerdos entre la semantica literal y el codificador SMT (se espera 0) = 0 (<= 0) OK; E10: comparaciones realizadas (teoria con modelo, y enunciado por mundo) = 21025 (>= 5000) OK; E10: mutacion: desacuerdos de la codificacion local sin A2 frente a la literal (se espera >= 1) = 1 (>= 1) OK; E10: desacuerdos entre la codificacion local y la completa con todos los axiomas (se espera 0) = 0 (<= 0) OK |
| V3 | proposicion | CIERRA | E10: testigo de Anderson con P(~G): axiomas literales, G solo en 1, C* falla en 0 (1 = si) = 1 (>= 1) OK |
| V4 | proposicion | SIN_EVIDENCIA |  |

## Metricas

- E10: `{"comparaciones": 21025, "desacuerdos": 0}`

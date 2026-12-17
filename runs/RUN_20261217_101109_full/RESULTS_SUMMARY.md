# Resultados de la corrida RUN_20261217_101109_full

Modo: full. Configuracion: cpu. Tiempo de pared: 2 h 07 min.

## Experimentos

| Exp | Estado | Dispositivo | Tiempo | Titulo |
|---|---|---|---|---|
| E06 | CIERRA | cpu | 1 h 19 min | Postulados necesarios por ablacion y nucleos insatisfacibles |
| E09 | CIERRA | cpu | 2 min 31 s | Censo exhaustivo de marcos en GPU con el criterio estructural de S |
| E10 | NO_CIERRA | cpu | 45 min 02 s | Codificador SMT contra la semantica literal, por mundo y por axioma retirado |
| E11 | CIERRA | cpu | 26 s | Espejo de clausura en Anderson: positividad vacia y desglose por axiomas |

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
| T7 | teorema | CIERRA | E06: P1 valido en S/K (1 = si) = 1 (>= 1) OK; E06: A5 es necesario para P1 en S/K (1 = si) = 1 (>= 1) OK |
| T8 | teorema | CIERRA | E06: MC valido en S/KB (1 = si) = 1 (>= 1) OK; E06: postulados necesarios para el colapso contenidos en {A1, A2, A5} (1 = si) = 1 (>= 1) OK; E06: A5 necesario para el colapso (1 = si) = 1 (>= 1) OK |
| T9 | teorema | CIERRA | E06: postulados necesarios para T1 contenidos en {A1, A2} (1 = si) = 1 (>= 1) OK |
| T10 | teorema | SIN_EVIDENCIA |  |
| T11 | teorema | SIN_EVIDENCIA |  |
| T12 | teorema | SIN_EVIDENCIA |  |
| T13 | teorema | CIERRA | E09: marcos etiquetados donde el criterio estructural y z3 discrepan (se espera 0) = 0 (<= 0) OK |
| M4 | afirmacion empirica | CIERRA | E09: marcos evaluados por segundo en el censo (se espera >= 1e5 en GPU, >= 1e4 en CPU) = 1.15432e+06 (>= 10000.0) OK; E09: diferencia entre el censo exhaustivo y la recurrencia por bloques (se espera 0) = 0 (<= 0) OK; E09: desviacion de MC = 1 y C = 1 en mundos de marcos simetricos que admiten S = 0 (<= 1e-12) OK |
| V1 | empirica | CIERRA | E06: z3 halla un contramodelo de C en A sin A2 sobre R = identidad, tamano (2,2) (1 = si) = 1 (>= 1) OK; E06: el modelo P_0 = P_1 = {f : f_1(a)} cumple A1a, A3, A4a, A4b, A5, viola A2 y falsa C en 0 (1 = si) = 1 (>= 1) OK; E06: A2 individualmente necesario para C en A/KB posibilista (1 = si) = 1 (>= 1) OK |
| V2 | empirica | NO_CIERRA | E10: desacuerdos entre la semantica literal y el codificador SMT (se espera 0) = 0 (<= 0) OK; E10: comparaciones realizadas (teoria con modelo, y enunciado por mundo) = 3322 (>= 5000) FALLA; E10: mutacion: desacuerdos de la codificacion local sin A2 frente a la literal (se espera >= 1) = 1 (>= 1) OK; E10: desacuerdos entre la codificacion local y la completa con todos los axiomas (se espera 0) = 0 (<= 0) OK |
| V3 | proposicion | CIERRA | E10: testigo de Anderson con P(~G): axiomas literales, G solo en 1, C* falla en 0 (1 = si) = 1 (>= 1) OK |
| V4 | proposicion | CIERRA | E11: combinaciones sin modelo de {A1a, A2, A2*} (positividad vacia; se espera 0) = 0 (<= 0) OK; E11: combinaciones con modelo de {A1a, A2, A2*} mas A3, mas A5 o mas todo A (se espera 0) = 0 (<= 0) OK |

## Metricas

- E06: `{"n_tareas": 136, "A_KB_C_pos_necesarios": ["A1", "A2", "A3"]}`
- E09: `{"marcos": 33620480, "tasa_marcos_s": 1154315.0740484733, "desacuerdos": 0, "device": "cpu"}`
- E10: `{"comparaciones": 3322, "desacuerdos": 0}`
- E11: `{"combinaciones_por_teoria": 70}`

# Pack de experimentos: simetría en los argumentos ontológicos de orden superior

Once experimentos cierran con cálculo los 41 enunciados de `closure_matrix.csv`: axiomas y definiciones de las variantes de Scott (S), Anderson (A) y positividad extensional (F) del argumento de Gödel, cinco lemas de reducción, el teorema de inconsistencia del espejo de clausura, el teorema de estructura de la positividad principal, y las proposiciones sobre qué postulados producen la asimetría entre `nec(exists x. G x)` y `nec(not exists x. G x)` en las clases K, KT, KB, S4 y S5.

El motor es `common/homl.py`: codifica la lógica modal de orden superior sobre marcos de Kripke finitos como un problema SMT (z3), con las intensiones representadas como máscaras de bits sobre pares (mundo, individuo). Las dos preguntas básicas son `satisfiable` (existe un modelo de los axiomas en este marco) y `valid_in_class` (el enunciado vale en todo modelo de todo marco de la clase hasta el tamaño dado). Un enunciado falso devuelve el contramodelo.

## Revisión 1.1 (15-12-2026)

La auditoría independiente del dossier (verificador por fuerza bruta con la semántica literal) detectó que la versión 1.0 codificaba A2 en modo actualista con la lectura posibilista: la inclusión `nec(all x. f x -> g x)` se exigía sobre todos los pares de R(w) × D, incluidos los individuos que no existen en el mundo evaluado. La revisión 1.1 aserta la implicación par a par con la condición dependiente de E, igual que en la variante F. Tras el cambio, z3 y el verificador por fuerza bruta coinciden en el número de marcos etiquetados con modelo para S, A y F en modo actualista (tamaños (2, 2) y (3, 1)), y desaparece un contramodelo espurio de P1 para Anderson actualista en S5. La fila T6 de `closure_matrix.csv` se reescribió: el espejo c es inconsistente en F solo con cuantificación posibilista; en F actualista tiene modelos.

## Revisión 1.5 (17-12-2026)

Responde al dictamen del 17-12-2026. Cambios:

- E06 (ablaciones) codifica Scott y Anderson sobre intensiones completas. La codificación local, con una variable por restricción a R(w) × D, presupone el lema de localidad, que depende de A2; al retirar A2 seguía imponiéndolo y perdía contramodelos. El caso que lo mostró es el de C en Anderson sobre R = {(0,0),(1,1)} con dos individuos y P_0 = P_1 = {f : f_1(a)}. E06 lo reproduce y lo verifica de forma explícita (enunciado V1).
- E10, nuevo: semántica literal por fuerza bruta (`common/literal.py`, sin lemas ni formas cerradas) contra el codificador, enunciado por enunciado, mundo por mundo y con cada axioma retirado. Incluye una prueba de mutación (la codificación local sin A2 debe discrepar) y la comparación de la codificación local con la completa (enunciados V2 y V3).
- E11, nuevo: el espejo de clausura en Anderson, desglosado por axiomas. {A1a, A2, A2*} tiene modelo con positividad vacía; deja de tenerlo al agregar A3 o A5 (enunciado V4).
- E09 compara el censo exhaustivo con la recurrencia por bloques a(n) = Σ C(n−1, m−1) b(m) a(n−m).
- E01 a E05, E07 y E08 no cambian respecto de la versión 1.4, y su codificador tampoco.

Para regenerar solo lo que cambió: `python EJECUTAR_TODO.py --mode full --device cpu --workers 64 --yes --no-estimate --only E06,E09,E10,E11`. Para una corrida única de todo el pack, la misma orden sin `--only`. La carpeta pasa a llamarse `PACK_EXPERIMENTOS_SIMETRIA_GODEL_v1_5`.

## Revisión 1.4 (16-12-2026)

En la corrida full de la versión 1.3, E04 y E07 quedaban horas al 99 %: cada tarea cubría una clase entera de marcos (3044 en K con cuatro mundos) y recodificaba la teoría para cada enunciado y cada mundo, en un solo proceso. Ahora E04 y E07 reparten los marcos en bloques entre los procesos del pool, igual que E05, y `valid_in_class` codifica la teoría una vez por marco. Los resultados del piloto no cambian en E04, E05 ni en las columnas `valido` y `necesarios` de E06. La columna `nucleo_union` de E06 puede variar entre versiones porque los núcleos insatisfacibles de z3 no son mínimos; la cifra firme es `necesarios`, que sale de la ablación.

## Revisión 1.3 (15-12-2026)

La calibración de tiempos en modo full no terminaba. Dos causas: al cortar la medición, los procesos del pool seguían calculando tareas largas y el intérprete esperaba a que acabaran; y la primera unidad de progreso podía tardar horas porque cada tarea de E05 cubría una clase entera de marcos. Cambios: el corte termina los procesos del pool y sale de inmediato; un vigilante cierra la medición a los 80 s si el experimento no informa progreso; en calibración las tareas se toman en orden aleatorio reproducible; E05 reparte cada celda en bloques de marcos y codifica la teoría una vez por marco (push/pop por enunciado). La clausura A2 se aserta agregando un par cada vez (n·2^n implicaciones en lugar de 3^n) y su lectura actualista usa invariancia frente a pares inexistentes. El motor nuevo coincide con el verificador por fuerza bruta en los marcos con modelo (S 5/61, A 6/71, F 9/343) y reproduce sin diferencias las 90 celdas de la rejilla piloto de la versión 1.2. Calibración full medida en dos núcleos: 4 min 30 s; estimación de la corrida completa en esos dos núcleos: 4 h 52 min, de las que E05 ocupa 3 h 04 min.

## Revisión 1.2 (15-12-2026)

E09 ya no exige torch. Si torch no está instalado, el censo de marcos corre en numpy sobre CPU con aritmética entera exacta y entrega los mismos números; con torch y CUDA usa la GPU. 

## Experimentos

| Id | Qué hace | Cierra | Tipo | Dispositivo | Tiempo full estimado |
|----|----------|--------|------|-------------|----------------------|
| E01 | Busca modelos finitos de S, A y F en todas las clases y comprueba que G0 (la versión de 1970 sin la conjunción `f x` en la esencia) no tiene ninguno | A1 a A5, D1 a D3, A1a, A4b, D1A, D2A, T0 | ejemplo | CPU | 7 min en 2 núcleos |
| E02 | Muestra que {A1, A2, A2*} es insatisfacible, extrae el núcleo mínimo con z3 y enumera las familias intersecantes maximales (OEIS A007363) | T1, L2 | contraejemplo | CPU | 23 min en 2 núcleos |
| E03 | Compara la codificación local de P con la codificación sobre intensiones completas, y las formas cerradas de esencia y NE con fuerza bruta | L1, L3, L4, L5 | ejemplo | CPU | 11 s |
| E04 | Verifica que todo modelo finito de S tiene positividad principal y que la propiedad cae al quitar A3 | T2, C2, C3 | ejemplo | CPU | 18 min en 2 núcleos |
| E05 | Rejilla variante × clase × cuantificación × espejo × enunciado × tamaño; es el experimento central y el más largo | T3 a T6, M1 a M3 | modelación | CPU | 3 h en 2 núcleos |
| E06 | Ablación de axiomas y unión de núcleos insatisfacibles: qué postulados consume cada derivación | T7, T8, T9 | contraejemplo | CPU | 47 min en 2 núcleos |
| E07 | Ateísmo gödeliano: consistencia de S y A con P(¬G) y validez del argumento inverso | T10, T11, T12 | contraejemplo | CPU | 11 min en 2 núcleos |
| E08 | Contramodelos de tamaño mínimo para P1*, C, MC y la principalidad, dibujados | T3, T4, T5, C3, T11 | contraejemplo | CPU | 5 min |
| E10 | Semántica literal por fuerza bruta contra el codificador, por mundo y por axioma retirado | V2, V3 | modelación | CPU | 10 a 40 min |
| E11 | Espejo de clausura en Anderson, desglose por axiomas | V4 | contraejemplo | CPU | minutos |
| E09 | Censo exhaustivo de marcos hasta nw = 5 con el criterio estructural de S vectorizado; contrasta criterio y z3 en marcos etiquetados | T13, M4 | modelación | GPU o CPU | 1 min |

Los tiempos son extrapolaciones desde la prueba piloto en dos núcleos. El lanzador calibra 8 s de cada experimento en el equipo real y muestra la estimación antes de pedir confirmación. E05 reparte los marcos entre procesos con `ctx.pool_workers()`, así que en 64 núcleos la corrida completa debería tomar menos de una hora; en modo híbrido E09 ocupa una GPU y el resto del equipo queda para E05.

Tamaños (nw, ni) del modo full: hasta (4, 2) en K (3044 marcos no isomorfos), (4, 3), (5, 1) y (5, 2) en KB y S5, y (5, 1) además en KT y S4. El tamaño (4, 3) cuesta cerca de 100 s por marco denso en S y por eso queda fuera de KT y S4, que tienen 218 y 33 marcos con nw = 4.

## Uso en el equipo de cálculo

1. Guarda el ZIP en una carpeta de trabajo y descomprímelo ahí.
2. Ejecuta `INSTALAR_DEPENDENCIAS.bat` (Windows) o `INSTALAR_DEPENDENCIAS.sh` (Linux). Crea `.venv`, instala torch con CUDA 12.8 y `z3-solver` desde `requirements.txt`.
3. Ejecuta `python EJECUTAR_TODO.py --mode pilot`. Termina en pocos minutos y confirma que z3 y torch funcionan en el equipo.
4. Ejecuta `python EJECUTAR_TODO.py --mode full --device hybrid --workers 64`.
5. Sube a la conversación el archivo `RUN_..._full_PARA_SUBIR.zip` que queda dentro de `Results_of_Modelation`.

Solo E09 usa la GPU, y solo para el criterio estructural vectorizado; z3 corre en CPU. Si torch no reconoce la GPU, E09 cae a CPU y el censo tarda más pero entrega los mismos números. La ruta CUDA no se probó en el entorno donde se construyó el pack (sin GPU); por eso conviene la corrida piloto antes de la completa.

## Qué hace el lanzador

Lo primero que parte es `gpu_turbo.py` (fase 0). Muestra el inventario de GPU, driver, enlace PCIe, potencia y temperatura, y fija para la corrida `CUDA_DEVICE_ORDER=PCI_BUS_ID` y `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`. Revisa en solo lectura el TDR, el plan de energía y las variables de máquina. Si falta algún ajuste y la consola es de administrador, pregunta antes de aplicarlo; si no lo es, muestra el comando. Los límites de potencia siguen siendo manuales: `python gpu_turbo.py potencia --ti 250 --no-ti 210`.

Después verifica sistema operativo, Python, CPU, RAM, paquetes (incluido `z3-solver`), driver y cada GPU con una operación real. Luego calibra 8 s de cada experimento, extrapola la duración y muestra el tiempo de pared de cada configuración. Durante la corrida hay una barra total y una barra por dispositivo.

Cada experimento corre en un proceso propio. Si uno falla, los demás siguen y el error queda en su `log.txt`.

## Opciones

    python EJECUTAR_TODO.py --check-only                 solo verificación de software y hardware
    python EJECUTAR_TODO.py --mode pilot --device auto --yes
    python EJECUTAR_TODO.py --mode full --device hybrid --workers 64 --yes
    python EJECUTAR_TODO.py --only E05,E06 --device cpu
    python EJECUTAR_TODO.py --no-estimate                 omite la calibración de tiempos
    python EJECUTAR_TODO.py --results-dir D:\otra\ruta
    python EJECUTAR_TODO.py --turbo-configurar            aplica TDR, plan de energía y variables (consola admin)
    python EJECUTAR_TODO.py --no-turbo                    omite la fase 0

## Resultados

`Results_of_Modelation` se crea al lado de la carpeta del pack. Cada corrida deja una subcarpeta `RUN_fecha_hora_modo` con `hardware_report.json`, `run_config.json`, `gpu_monitor.csv`, una carpeta por experimento (`metrics.json`, tablas CSV, figuras PNG y PDF, `log.txt`), `summary.csv`, `closure_matrix_result.csv`, `RESULTS_SUMMARY.md` y `MANIFEST.sha256`.

Archivos que el artículo citará: `E05_rejilla_simetria/E05_rejilla.csv` (validez de cada enunciado por celda), `E06_postulados_consumidos/E06_postulados.csv` (axiomas necesarios y núcleos), `E07_ateismo_godeliano/E07_ateismo.csv`, `E08_contramodelos_minimos/*.pdf` (figuras de contramodelos), `E09_censo_marcos_gpu/E09_censo.csv` (fracción de marcos que admiten S y en los que valen P1, P1*, P2, P2*, C y MC) y `E02_espejo_clausura_inconsistente/E02_familias.csv`.

Estados de un enunciado: `CIERRA` (todas sus verificaciones cumplen en modo full), `CIERRA_PILOTO` (cumple en piloto, sin valor para el artículo), `NO_CIERRA` (alguna verificación falla) y `SIN_EVIDENCIA` (su experimento no entregó verificaciones).

## Notación en los archivos

`P1` es `nec(exists x. G x)` evaluado en el mundo inicial; `P1s` su espejo `nec(not exists x. G x)`; `P2` y `P2s` son `pos(exists x. G x)` y `pos(not exists x. G x)`; `C` es la conclusión `exists x. G x`; `Cs` su espejo; `MC` el colapso modal `f -> nec f` para toda proposición; `PG` es `P(G)`; `T1` y `T2` son los pasos intermedios de Gödel (`P(f) -> pos(exists x. f x)` y `G x -> G ess x`); `PRIN` afirma que la positividad es principal. Los espejos de axiomas son `a` (A2*: la negatividad cerrada hacia arriba), `b` (A3*: P(¬G)) y `c` (A5*: P(¬NE)); `conj` añade A6 (positividad cerrada bajo conjunción). `pos` y `act` son cuantificación posibilista y actualista.

## Contrato de un experimento

Cada archivo `experiments/Exx_nombre.py` define `META` (id, título, claims, tipo, prefiere) y una función `run(ctx)`. Las librerías pesadas se importan dentro de `run`. El contexto entrega `ctx.device`, `ctx.threads`, `ctx.mode`, `ctx.vram_gb`, `ctx.torch_device(tf32=False)`, `ctx.pool_workers()`, `ctx.pick(pilot, full)`, `ctx.progress(k, n)`, `ctx.check(claim_id, descripcion, valor, tolerancia, op)`, `ctx.save_csv`, `ctx.save_json` y `ctx.savefig`.

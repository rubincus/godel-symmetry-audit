# What breaks the symmetry?

Computational materials for *A finite-model audit of positivity postulates in Gödel-style ontological arguments*, by Luis Rojas-Valdivia and José García.

The experiments compare Scott’s system (S), two Anderson formulations and a rigid extensional variant (F). They test the direct axioms and changes to positivity, over five Kripke frame classes and two quantification regimes. The search is bounded. A checked countermodel refutes a universal statement. Failure to find one only establishes the reported bound.

**Snapshot** `audit-v1.6.0` adds a paired Anderson grid, independent finite comparisons and witness verification for both grids. The previous [snapshot](https://github.com/rubincus/godel-symmetry-audit/tree/audit-v1.5.1) remains available. This version retains the original v1.5 experiment pack, two archived invocations and additional checks. The historical run A from version 1.4 is unavailable. The independently rerun grid below covers 936 of the 1,224 cases described for A. It uses the v1.5 encoder and a new aggregation driver. The other 288 cases are outside this snapshot. No manuscript or editorial correspondence is included.

## Verify the deposited results

From the repository root with Python 3.12, run the following command. It needs only the standard library, no network access or solver.

```sh
python checks/verify.py
```

This checks file hashes and totals, recomputes cell summaries and evaluates 2,002 main-grid and 794 additional countermodels at the recorded worlds. It reruns the finite enumerations below and compares both grids by class, regime, theory and size. Witness replay alone cannot establish the absence of a model.

## Three comparisons in v1.6.0

The archived encoder and experiment folders keep their original names. The labels for the two Anderson theories are as follows.

| Manuscript | CSV and JSON | Persistence clauses | Evidence |
|---|---|---|---|
| A⁺ | `A` | A4a and A4b | [Main grid](verification/grid/cases.csv) and archived E06, E10, E11 |
| A | `A0` | A4a only | [Supplement](verification/anderson_a4a/cases.csv), [cells](verification/anderson_a4a/cells.csv), [witnesses](verification/anderson_a4a/witnesses.json) |

* **Anderson (Proposition 6.2).** A4a preserves positivity along arrows. A4b preserves non-positivity. The [1990 formulation](https://doi.org/10.5840/faithphil19907325) gives A4a as axiom 4. On symmetric frames the reverse arrow yields A4b. Removing A4b changes the count of frame representatives admitting models in 24 of 312 paired cases (18 direct, 6 mirror b). Across 26,070 instances per formulation, 2,680 admit models with A4b and 2,784 without it. All 3,120 case–target outcomes agree. A separate literal enumeration with three labelled worlds and one individual finds models on 29 of 29 S4 relations with A4a alone and 26 with both clauses. The three excluded relations are the labellings of the branching example. The 312 additional cases vary the theory and do not fill any of the 288 missing historical sizes.
* **Wernhard (Proposition 4.12).** On Scott-admissible frames, [Macro 37 in Section 4](https://arxiv.org/pdf/2110.11108#page=10) with its initial world fixed agrees with the unique-successor criterion at all 9,446 frame–world pairs on one to four labelled worlds. This comparison is restricted to admissible frames.
* **Reverse premise (Proposition 5.5).** With A1, A2, A4 and D1 only, literal enumeration on one to three labelled worlds with one individual gives 673 model–world pairs. In every pair P(G) agrees with ◇Q and P(¬G) with □¬Q. In 464 pairs ◇¬Q holds but P(¬G) fails. The [possibility premise](https://doi.org/10.1093/analys/anab077) can therefore differ from the mirrored axiom. These small counts give no frequency estimate for arbitrary models.

[Source](checks/comparisons.py) · [Finite results and the 24 changed counts](verification/comparisons.json). The paired grid counts representatives up to isomorphism at each size, whereas the separate small enumerations count labelled relations. A frame can occur in several grid cases. The manuscript supplies the general proofs.

## Evidence map

| Question | Evidence | Scope |
|---|---|---|
| Can closure also be mirrored in Anderson? | [E11](runs/RUN_20261217_101109_full/E11_espejo_a_anderson/E11_resumen.csv) | Empty positivity works in 70 of 70 combinations. Adding A3 or A5 leaves zero. |
| Which axioms are individually necessary? | [E06](runs/RUN_20261217_101109_full/E06_postulados_consumidos/E06_postulados.csv) | 136 rows. Full intensions for S and A. A2 is necessary for C in A on KB and S5. |
| Does the encoding match literal semantics? | [E10](runs/RUN_20261217_122325_full/E10_verificador_literal/E10_resumen.json) | 21,025 literal comparisons with zero disagreements. A deliberately invalid reduction yields one disagreement. |
| How many frames admit Scott's system? | [Census](runs/RUN_20261217_101109_full/E09_censo_marcos_gpu/E09_censo.csv) and [recurrence](runs/RUN_20261217_101109_full/E09_censo_marcos_gpu/E09_recurrencia.csv) | 340,601 of 33,554,432 labelled relations on five worlds. |
| Which systems have countermodels? | [Grid cases](verification/grid/cases.csv), [cell summaries](verification/grid/cells.csv), [witnesses](verification/grid/witnesses.json) | 90 cells, 936 cases, 78,210 frame instances. |
| Are the four-world tests representative? | [Orbit check](verification/four_worlds.json) | All 3,044 isomorphism classes at domain sizes 1 and 2. The 120 admitting orbits account for 2,313 labelled relations. |
| Where are the small models and reduction checks? | [E08 models](verification/full/E08_contramodelos_minimos) and [E03 reductions](verification/full/E03_lemas_reduccion/metrics.json) | 15 small witnesses. The reduction checks include 244 frames for locality. |

### Provenance and limits

* [B1](runs/RUN_20261217_101109_full) supplies E06, E09 and E11. Its earlier E10 recorded 3,322 comparisons, below the 5,000 minimum, with zero disagreements. The original `NO_CIERRA` entry is preserved.
* [B2](runs/RUN_20261217_122325_full) supersedes **only E10** with expanded coverage. The selected E06, E09, E11 and E10 checks total 20 passes. The original manifests cover 25 and 10 files. Times include the initial E10 in B1.
* [Additional checks](verification) were run separately on Windows with Python 3.12.10, z3-solver 5.5.0.0, NumPy 2.4.6 and Matplotlib 3.11.1. These include full E03, E08, E09, E10 and E11, plus pilot E01, E02, E04, E05, E06 and E07. Pilot checks do not extend the full bounds. Only numerical outputs and JSON records are deposited for these reruns. The two original run folders retain their own environments.
* Original E09 compares 21,536 relation–domain pairs. At four worlds and two individuals its stride of 16 sets the first row to zero, testing only nonserial frames. The additional orbit check covers all four-world relations up to permutation with both domain sizes. The exhaustive census itself does not use the subsampling.
* Original E05 selects a largest tested size in its summary. The new grid aggregates over **every** size and aborts on an unknown result. A cell is refuted when any size yields a countermodel. Otherwise it is valid within the bound if there is a model at any tested size. The new driver records one full assignment per refuted case and target.
* The original Spanish documentation is preserved with the pack. For this snapshot use the paths and commands here. The original E05 and E06 tables contain compact witness summaries. The new grid and E08 contain full assignments.

## Regenerate on CPU

Create and activate a fresh Python 3.12 virtual environment. The commands below use the active interpreter. They run the numerical modules directly, without GPU tuning. Use a new output directory for each command.

```sh
python -m pip install -r requirements-cpu.txt
python checks/run_cpu.py local-smoke --mode pilot --only E05 E06 --workers 4
python checks/four_worlds.py --workers 4
python checks/grid.py local-grid --workers 4
python checks/replay.py local-grid
python checks/grid.py local-anderson --a4a-only --workers 4
python checks/replay.py local-anderson
python checks/comparisons.py --supplement local-anderson --with-z3
python checks/run_cpu.py local-review --mode review --workers 4
```

The option `--a4a-only` invokes the archived encoder with `drop=("A4b",)` and records variant `A0`. The comparisons script reads the main grid from `verification/grid/` and prints the paired results as JSON. Its optional `--with-z3` flag additionally checks 58 full-encoding decisions for the labelled S4 experiment. Without arguments it uses both deposited grids and the standard library only. Use `python checks/replay.py verification/anderson_a4a` for the supplemental witnesses alone.

The review profile uses the five full and six pilot modules listed above. The following commands rerun the four main v1.5 modules at full size or request the complete original v1.5 search, respectively. These can require hours and substantial memory. A new v1.5 run has its own provenance.

```sh
python checks/run_cpu.py local-main --mode full --only E06 E09 E10 E11 --workers 4
python checks/run_cpu.py local-all --mode full --workers 4
```

The original [launcher and modules](experiments_v1_5) are supplied for reference. The lightweight CPU commands above avoid system configuration changes. The scripts in `checks/` were developed with OpenAI Codex assistance during verification. Solver witnesses and timings may vary between installations.

## Read the main grid

A case fixes system, frame class, regime, mirror, number of worlds and domain size. All classes use domain sizes 1–4 at one world, 1–3 at two, 1–2 at three, and 1 at four. KB and S5 also use five worlds with one individual. The 52 class–size pairs are crossed with 18 choices of system, regime and theory. Each of the 936 cases has ten targets.

* `x` means a refutation, `V` means a model exists and no refutation was found within the bound, and `-` means no model in the tested range. The ten targets give 2,002, 3,448 and 3,910 entries respectively.
* `pos` uses the whole domain at every world. `act` allows arbitrary nonempty existence sets, including constant ones. `none` is the direct theory. Mirrors `b` and `c` replace positivity of G and NE by positivity of their complements. Mirror `a` adds closure of negative properties and is handled separately.
* Write Q for the existence of a God-like individual. P1, P1s are Q → □Q and ¬Q → □¬Q. P2, P2s are ◇Q and ◇¬Q. C, Cs are □Q and □¬Q. MC is the frame condition FC. PG tests positivity of G, T1 tests possible instantiation of every positive property and T2 tests whether G is an essence of every God-like individual. A1 denotes A1a in the Anderson files.
* Each witness key is `system|class|regime|mirror|worlds|individuals`. In S, A and A0, bit i of a positive-property index corresponds to entry i of the recorded list of world–individual pairs for that world. In F, bit i denotes individual i. The replay script reconstructs the full property space.

For citation use [CITATION.cff](CITATION.cff) and the tagged snapshot. The repository does not assign a new software license.

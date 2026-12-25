# Scientific method

What the simulator does, what the AI Scientist is allowed to see, and how its claims are checked.

## 1. Question and hypothesis

> Can an uncertainty-aware neural-symbolic scientist discover the underlying rules of emergent artificial life,
> predict its behaviour, and generalise its discoveries to previously unseen environmental conditions?

Hypothesis under test: *uncertainty-guided active experiment selection improves the recovery and generalisation
of hidden artificial-life dynamics compared with random experiment selection under limited and noisy
observations.* The benchmark design is in [experimental_protocol.md](../research/experimental_protocol.md).

## 2. Three different things called a "rule"

| | meaning | here |
|---|---|---|
| Simulated rule | what the program actually does each tick | the laws below, written for this project |
| Learned relationship | what a model fitted to observations | the Scientist's hypotheses |
| Physical or biological law | what nature does | **none is studied or claimed** |

The neural network that grows bodies is trained, not a law to be rediscovered, and is never a target.

## 3. The artificial universe

A periodic 2D grid (96 × 96 cells by default) holds a resource field, rocks, and organisms. Temperature varies with
height: `T(y) = base + gradient · sin(2πy/H)`, plus heat waves. Each organism has a position, velocity, energy, an
11-gene genome and a body: a 20 × 20 patch of cells updated by the neural cellular automaton.

One tick, in order: expire disturbances → develop bodies (half the population each tick) → sum body cells into a
biomass field → feed and update the resource field (law 1) → metabolism and locomotion from the state at the start
of the tick (laws 2 and 3) → predation → deaths → reproduction with mutation → regeneration tracking and statistics.

### Hidden laws (default coefficients)

**Law 1, resource per cell:** ΔR = D∇²R + ρR(1 − R/K) + σ − κBR/(h + R)

D = 0.15, ρ = 0.016, K = 1.0, σ = 0.0015, κ = 0.06, h = 0.25. ∇² is the five-point stencil; nothing flows into rock.

**Law 2, energy per organism:** ΔE = εF − βM·exp(a(T − 1)) − γs²

ε = 0.8, β = 0.022, a = 1.2, γ = 0.6.

**Law 3, velocity per axis:** Δv = −λv + χg ∂R − μc ∂B + ξ

λ = 0.2, χ = 1.5, μ = 0.15, ξ ~ N(0, 0.02²). Gradients are central differences two cells to either side.

**Safety clamps** keep the simulation finite: resource in [0, 2.5], no organism eats more than a cell holds, stored
energy at most 8 × body mass, speed at most 1.5, rocks block movement. **Transitions where a clamp acted are not
recorded as observations**, so the data obey the laws exactly (plus law 3's jitter).

**Positive control, Gray–Scott:** Δu = D_u∇²u − uv² + F(1 − u), Δv = D_v∇²v + uv² − (F + k)v, with D_u = 0.16,
D_v = 0.08, F = 0.0545, k = 0.062. The Scientist is asked for the substrate equation (Δu).

### Bodies, genes and evolution

- Cell rule: 12 channels per cell (RGBA + 8 hidden). Each cell perceives its neighbourhood (identity, Sobel x, Sobel y,
  Laplacian), adds the organism's 6 morphology genes (54 inputs) and passes them through 96 ReLU units to a change of
  its 12 channels. Cells update at random (rate 0.5) and die unless some neighbour has alpha above 0.1
  (after Mordvintsev et al., 2020). It was trained once on this laptop: 7000 iterations, 3.8 CPU-hours, final mean
  squared error 0.00048 against six hand-designed body plans, with wounds applied during training so bodies regrow.
Regrowth is good but not guaranteed: in 240 head-less runs that cut away one side
(`scripts/measure_regrowth.py`), 98 % were back to 90 % of their mass within 300 steps.
- Genome: 6 morphology weights (a mixture of body plans) plus size, chemosensitivity, crowd aversion, aggression and
  fertility.
- Reproduction: from age 80, with at least 55 % of adult mass and energy ≥ 2.0 × fertility × mass. The child gets 40 %
  of the energy, the parent keeps 45 %. Genes mutate with a set rate and step size.
- Death: no energy (starvation, or predation if recently bitten), old age, or a body that fails to develop.
- "Health" in the interface means body mass relative to a typical adult; "fitness" lists offspring, food per unit
  mass and net energy rate. Neither is used to select who reproduces: selection happens only through survival and
  reproduction.

## 4. The four discovery problems

Units are simulation units: **length** in grid cells, **time** in ticks, **resource** in resource per cell
(carrying capacity 1.0), **mass** as alpha-weighted body area in cells², **energy** in energy units,
**temperature** dimensionless with 1.0 as reference.

### Metabolism (law 2)

| variable | meaning | unit |
|---|---|---|
| F | food eaten this tick | resource |
| M | body mass | cells² |
| T | temperature | – |
| s | speed | cells / tick |
| E | stored energy (irrelevant to the law) | energy |
| A | age (irrelevant to the law) | ticks |
| **ΔE** | target: energy change | energy / tick |

E and A are deliberate distractors.

### Resource field (law 1)

| variable | meaning | unit |
|---|---|---|
| R | resource in the cell | resource |
| L = ∇²R | five-point Laplacian of R | resource |
| B | biomass in the cell | mass |
| **ΔR** | target: resource change | resource / tick |

### Locomotion (law 3)

| variable | meaning | unit |
|---|---|---|
| v | velocity along one axis | cells / tick |
| G = ∂R/∂x | resource gradient | resource / cell |
| H = ∂B/∂x | biomass gradient | mass / cell |
| g | chemosensitivity gene | – |
| c | crowd-aversion gene | – |
| **Δv** | target: velocity change | cells / tick² |

### Gray–Scott (positive control)

| variable | meaning |
|---|---|
| u, w | substrate and activator concentrations (dimensionless) |
| L = ∇²u | five-point Laplacian of the substrate |
| **Δu** | target: substrate change per step |

### What an experimenter may set

Each problem has factors with a **usual range** (what experiments in the pool use) and a **shifted range** (used only
for the out-of-distribution hold-out). For most factors the shifted range lies beyond the usual one; for a few it is
the upper end of it.

| problem | factor | usual | shifted |
|---|---|---|---|
| Metabolism | temperature | 0.75–1.25 | 1.45–1.75 |
| | resource level | 0.05–1.0 | 1.2–1.5 |
| | body-size gene | 0.8–1.3 | 1.15–1.35 |
| | initial speed | 0–0.7 | 0.9–1.4 |
| | organisms | 3–14 | 6–14 |
| | initial energy | 5–60 | 60–90 |
| | initial age | 0–600 | 600–900 |
| Resource field | resource level | 0.05–1.0 | 1.2–1.7 |
| | resource patches | 0–10 | 8–20 |
| | organisms | 1–26 | 30–44 |
| | colony spread | 0.3–1.0 | 0.25–0.4 |
| Locomotion | resource level | 0.2–1.0 | 1.2–1.7 |
| | resource patches | 0–12 | 10–22 |
| | organisms | 3–24 | 26–40 |
| | initial speed | 0–0.6 | 0.8–1.4 |
| | chemosensitivity | 0.3–2.0 | 1.5–2.0 |
| | crowd aversion | 0–1.5 | 1.1–1.5 |
| Gray–Scott | development steps before looking | 0–100 | 0–100 |
| | seeded spots | 1–24 | 30–45 |
| | spot radius | 1.5–6 | 6–9 |

Experiments run in small closed worlds (48 × 48, no reproduction, predation or rocks): three ticks for metabolism
and locomotion, one tick and up to 200 cells for the resource field, 200 cells of a developed chamber for Gray–Scott.

## 5. What the Scientist sees

- A pool of 120 possible experiments per problem and seed. Running one returns up to 24 measured units.
- Measurement noise is independent Gaussian, with standard deviation equal to the noise level (default 0.05) times
  that quantity's spread over the pool, added to every input and to the outcome; non-negative inputs are clipped at 0.
- Choosing actively, it sees the noisy **inputs** every unused experiment would record (pool-based active learning),
  never their outcomes. A real laboratory would have to predict those inputs from the settings.
- It never receives coefficients or the form of any law. Ground truth is used only to score it.
- It **is** told which quantities to measure (for example the resource gradient, not the raw field). Discovering the
  right variables is not part of this project.

## 6. How hypotheses are formed, ranked and tested

Four methods share one interface; details and fairness notes are in [baselines.md](../research/baselines.md).

- **SINDy**: polynomial library (degree 2; 3 for the resource field and Gray–Scott) with PySINDy's sequentially
  thresholded least squares over six thresholds; 24 bootstrap refits.
- **Symbolic regression**: multi-gene genetic programming written for this project (+ − × ÷, square, exp).
- **Neural dynamics**: five small networks (two layers of 32 tanh units), each on its own resampling of the data.
- **Neural-symbolic hybrid**: SINDy, plus a motif search over polynomial, saturating `x/(x+θ)` and exponential
  `exp(θ(x − x̄))` factors on the raw data and on the neural ensemble's denoised predictions, plus genetic programming
  on the denoised predictions. Constants are fitted by variable projection with exponents bounded to |θ|·std ≤ 2.
  Every candidate is refitted and scored on the raw data.

**Ranking.** BIC = n·ln(RSS/n) + k·ln n. Candidates with more than one parameter per two observations are discarded.
Weights are proportional to exp(−ΔBIC/2). The leader is the *simplest* candidate within ΔBIC ≤ 6 of the best (the
range Kass and Raftery call less than strong evidence). A leader is listed as refuted when a newer experiment's error
is more than twice its fitted error and it is replaced.

**Uncertainty.** The four most plausible structures, each with eight bootstrap refits, form a weighted ensemble; its
spread is the epistemic variance.

**Choosing the next experiment.** Score = mean over the experiment's inputs of ½·ln(1 + σ²_ensemble / σ²_noise),
where σ²_noise is the leader's residual variance (out-of-bag error for the neural method). The first two experiments
are random and shared with the random strategy; no experiment repeats.

## 7. Scoring

Hold-out sets are fresh experiments (24 usual, 24 shifted, at most 40 points each, seeded by the run seed) with
noiseless outcomes computed from the true law. Definitions of every metric and its limits are in
[metrics.md](../research/metrics.md). A law counts as *recovered* when the error on the shifted hold-out, divided by
the spread of the true values, is below 0.05.

## 8. Limitations and threats to validity

- One simulator, with laws written for the project. Results say how these methods behave on these rules.
- Low-dimensional algebraic laws, correct variables given, no hidden variables, delays or confounders.
- The hybrid's motif families and the per-problem library degree encode knowledge of what ecological laws look like.
- Observations exclude clamped transitions, which needs knowledge a real instrument might not have.
- Method settings (for example the exponent bound and the parameter limit) were chosen while looking at seeds 0–5;
  reported benchmark numbers use seeds 10–15.
- During development some laws were harder to identify than others: Gray–Scott needs about 1 % noise because its
  terms nearly cancel; locomotion carries process noise; at a few hundred noisy points an exponential and a linear
  temperature term in metabolism can be statistically indistinguishable.
- Small ensembles make the uncertainty approximate.
- The cell rule is a small network. After losing one side, the star-shaped body plan stayed below 90 % of its mass
  after 300 steps in 10 % of 40 runs, and had grown more than 15 % too large after 1,200 steps in 10 %. The other
  five plans recovered in every run.

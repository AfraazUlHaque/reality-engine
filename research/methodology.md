# Methodology

The formal statement of the discovery problem and the hybrid procedure. Plain-language description and the hidden
laws: [SCIENTIFIC_METHOD.md](../docs/SCIENTIFIC_METHOD.md).

## Problem

An unknown map f: ℝᵈ → ℝ gives the change of one state variable over one simulator tick. An experimenter chooses an
experiment e from a finite pool E. Running it yields pairs (x̃ᵢ, ỹᵢ), with x̃ᵢ = xᵢ + ηᵢ and ỹᵢ = f(xᵢ) + ξᵢ + εᵢ,
where η, ε are instrument noise and ξ is process noise (locomotion only). The inputs xᵢ arise from the simulator's
dynamics under the conditions of e; they cannot be chosen directly. The goal after n experiments is a model f̂ with
small error on inputs from conditions outside those of E, preferably in closed form.

## Procedure (hybrid)

```
D ← ∅
for round r = 1 … 10:
    if r ≤ 2 or strategy = random:  e ← next experiment in the seed's random order
    else:                           e ← argmax over unused e of  mean_{x ∈ inputs(e)} ½ ln(1 + Var_M[f̂(x)] / σ²)
    D ← D ∪ observe(e)
    g ← neural ensemble fitted to D
    C ← SINDy(D) ∪ motifs(D) ∪ motifs(X, g(X)) ∪ genetic(X, g(X))
    refit every candidate in C to D; merge equal structures
    rank C by BIC; drop candidates with 2k > |D|; leader ← simplest within ΔBIC ≤ 6
    M ← weighted bootstrap ensemble of the four most plausible structures
    σ² ← residual variance of the leader
```

Two steps deserve a note.

**Motif search.** Columns are monomials up to the problem's degree and, per variable, x/(x+θ) (non-negative
variables) and exp(θ(x − x̄)), alone or multiplied by one variable. A beam search selects the support using
orthogonal projections on the Gram matrix; θ is then refined by variable projection with the Kaufman
approximation to the Jacobian, with |θ|·std(x) ≤ 2 for exponents.

**Proposing from a surrogate.** Structures found on the network's predictions g(X) are only proposals: they are
refitted and scored on the observations, so the surrogate can suggest a form but cannot vouch for it.

## Uncertainty

Var_M is the weighted variance over 4 structures × 8 bootstrap refits, covering both which terms and which
coefficients. It omits uncertainty about forms outside the candidate set, and is therefore a lower bound. Its
calibration is measured (nominal against observed coverage) rather than assumed.

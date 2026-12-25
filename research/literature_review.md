# Literature review

A working map of the work this project builds on. It is not a systematic review.

**Verification status.** Entries marked ✔ had their authors, title and venue confirmed by a web search during
development (December 2026); their full texts were not re-read. Entries marked ◻ are cited from memory and
**must be checked against the source before any of this is used in a publication**.

## Artificial life and neural cellular automata

- ✔ A. Mordvintsev, E. Randazzo, E. Niklasson, M. Levin. *Growing Neural Cellular Automata.* Distill, 2020.
  [doi:10.23915/distill.00023](https://distill.pub/2020/growing-ca). The cell rule, the sample pool and the damage
  training used here follow this recipe. The difference here is that one network is conditioned on six
  "morphology genes", so a population of different body plans shares one rule.
- ✔ B. W.-C. Chan. *Lenia — Biology of Artificial Life.* Complex Systems, 2019 (arXiv:1812.05433; the journal issue
  was not confirmed). Continuous cellular automata as artificial organisms.
- ◻ T. S. Ray. *An approach to the synthesis of life* (Tierra). Artificial Life II, 1991.
- ◻ C. Ofria, C. O. Wilke. *Avida: a software platform for research in computational evolutionary biology.*
  Artificial Life, 2004.

## Reaction–diffusion (the positive control)

- ◻ P. Gray, S. K. Scott. *Autocatalytic reactions in the isothermal, continuous stirred tank reactor.* Chemical
  Engineering Science, 1983–1985 (series of papers).
- ◻ J. E. Pearson. *Complex patterns in a simple system.* Science 261, 1993.

## Discovering equations from data

- ✔ S. L. Brunton, J. L. Proctor, J. N. Kutz. *Discovering governing equations from data by sparse identification
  of nonlinear dynamical systems.* PNAS 113(15):3932–3937, 2016. SINDy, the first baseline.
- ◻ S. H. Rudy, S. L. Brunton, J. L. Proctor, J. N. Kutz. *Data-driven discovery of partial differential equations.*
  Science Advances, 2017.
- ✔ U. Fasel, J. N. Kutz, B. W. Brunton, S. L. Brunton. *Ensemble-SINDy: robust sparse model discovery in the
  low-data, high-noise limit, with active learning and control.* Proc. R. Soc. A 478:20210904, 2022. The SINDy
  ensemble here is bootstrap refits in this spirit, and the paper already uses ensemble statistics for active
  learning.
- ◻ B. de Silva et al. *PySINDy: a Python package for the sparse identification of nonlinear dynamical systems from
  data.* JOSS, 2020. Used here for the sparsity step.
- ◻ J. R. Koza. *Genetic Programming.* MIT Press, 1992. Symbolic regression here is a small multi-gene genetic
  programme written for this project (PySR is not used: see DEVELOPMENT.md).
- ◻ M. Schmidt, H. Lipson. *Distilling free-form natural laws from experimental data.* Science 324, 2009.
- ✔ M. Cranmer. *Interpretable machine learning for science with PySR and SymbolicRegression.jl.*
  arXiv:2305.01582, 2023.
- ✔ M. Cranmer, A. Sanchez-Gonzalez, P. Battaglia, R. Xu, K. Cranmer, D. Spergel, S. Ho. *Discovering symbolic
  models from deep learning with inductive biases.* NeurIPS 33, 2020. The idea behind proposing structures from a
  neural network's denoised predictions.
- ◻ S.-M. Udrescu, M. Tegmark. *AI Feynman: a physics-inspired method for symbolic regression.* Science Advances,
  2020.
- ◻ G. Golub, V. Pereyra. *The differentiation of pseudo-inverses and nonlinear least squares problems whose
  variables separate.* SIAM J. Numer. Anal., 1973; L. Kaufman. *A variable projection method for solving separable
  nonlinear least squares problems.* BIT, 1975. How the saturation and exponent constants are fitted.
- ◻ G. Schwarz. *Estimating the dimension of a model.* Annals of Statistics, 1978 (BIC); R. E. Kass, A. E. Raftery.
  *Bayes factors.* JASA, 1995 (the evidence scale behind the parsimony window).

## Neural dynamics, uncertainty and experiment selection

- ◻ R. T. Q. Chen, Y. Rubanova, J. Bettencourt, D. Duvenaud. *Neural ordinary differential equations.* NeurIPS,
  2018. The neural baseline here is simpler: it predicts the change per tick of a discrete-time simulator.
- ✔ B. Lakshminarayanan, A. Pritzel, C. Blundell. *Simple and scalable predictive uncertainty estimation using deep
  ensembles.* NeurIPS 30, 2017.
- ✔ D. J. C. MacKay. *Information-based objective functions for active data selection.* Neural Computation
  4(4):590–604, 1992. The experiment-selection score is an ensemble approximation of expected information gain.
- ◻ N. Houlsby, F. Huszár, Z. Ghahramani, M. Lengyel. *Bayesian active learning for classification and preference
  learning.* arXiv:1112.5745, 2011.
- ✔ Medina, White. *Active learning in symbolic regression with physical constraints.* arXiv:2305.10379 (authors'
  initials not confirmed). Chooses the next measurement by disagreement among equations on the Pareto front: the
  closest published relative of the selection rule used here.

## Automated science and equation learning for agent-based models

- ✔ R. D. King et al. *The automation of science.* Science 324(5923):85–89, 2009 (the Robot Scientist "Adam").
- ✔ J. T. Nardini, R. E. Baker, M. J. Simpson, K. B. Flores. *Learning differential equation models from stochastic
  agent-based model simulations.* J. R. Soc. Interface 18:20200987, 2021. Equation learning applied to the output
  of agent-based models, as this project does with its organisms.

## Where this project sits

It combines known pieces: neural cellular automata for bodies, sparse and symbolic regression for equations, deep
and bootstrap ensembles for uncertainty, and ensemble disagreement for experiment selection. **No novelty is
claimed for the combination.** Active selection from ensemble statistics is already in Fasel et al. (2022), and
committee-based selection for symbolic regression in Medina and White.

A possible contribution would be an empirical one: how much uncertainty-guided selection helps, on laws that act
inside a simulated ecology where the experimenter can only set up conditions rather than choose inputs directly.
Whether that has been studied needs a proper search (terms: "active learning" + "equation discovery" +
"agent-based model"; "optimal experimental design" + "SINDy"; "artificial life" + "symbolic regression") before
anything is claimed.

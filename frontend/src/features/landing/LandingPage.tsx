/** What Reality Engine is, what it found, and organisms that are being computed as you read. */
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Logo } from '../../components/Logo'
import { useCellRule } from '../../hooks/useCellRule'
import { useMeta } from '../../hooks/useMeta'
import { api } from '../../services/api'
import type { Aggregate, Comparison, SummaryRow } from '../../types/research'
import { Specimens } from './Specimens'

const SCREENS = [
  { to: '/universe', label: 'Universe', text: 'Watch a world run. Inspect, wound, seed and disturb it.' },
  { to: '/laboratory', label: 'Laboratory', text: 'Grow one body in a dish, or change the rules of a world.' },
  { to: '/scientist', label: 'Scientist', text: 'Follow equations as they are proposed, tested and rejected.' },
  { to: '/multiverse', label: 'Multiverse', text: 'Start several worlds alike and give each different rules.' },
  { to: '/experiments', label: 'Experiments', text: 'Compare methods over several random seeds.' },
  { to: '/observatory', label: 'Observatory', text: 'Population, family trees, survival and benchmark results.' },
]

const STEPS = [
  ['A body grows', 'Each organism is a patch of 20 × 20 cells. One small neural network tells every cell how to change from what its neighbours show, so the shape is built up, not copied from a picture.'],
  ['The world runs', 'Bodies eat, move, bite, heal, reproduce and mutate. Food, energy and movement follow equations written into the simulator.'],
  ['The program measures', 'The discovery code never reads those equations. It sets up small experiments, takes noisy measurements and fits candidate formulas.'],
  ['The formula is marked', 'A formula counts as recovered only if it predicts conditions it was not fitted on. Methods are compared over several random seeds.'],
] as const

const RULES: Array<[string, string]> = [
  ['metabolism', 'Energy use'],
  ['resource_field', 'Food regrowth'],
  ['locomotion', 'Movement'],
  ['gray_scott', 'Gray–Scott (known equation, control)'],
]

interface Study extends Aggregate {
  pooled?: Comparison | null
}

/** The active-selection study, read from the same files the Observatory shows. */
function useStudy() {
  const [study, setStudy] = useState<Study | null>(null)
  useEffect(() => {
    let live = true
    api.benchmarks().then(
      (files) => live && setStudy((files.active_selection as Study | undefined) ?? null),
      () => undefined, // the section is left out when the server cannot be reached
    )
    return () => {
      live = false
    }
  }, [])
  return study
}

function Results({ study }: { study: Study }) {
  const median = (row: SummaryRow | undefined) => row?.metrics.ood_nrmse?.median?.toFixed(3) ?? 'n/a'
  const row = (problem: string, strategy: string) => study.summary.find((s) => s.problem === problem && s.strategy === strategy)
  const pooled = study.pooled
  return (
    <section aria-labelledby="results-heading" className="grid gap-x-12 gap-y-4 border-t border-line py-12 lg:grid-cols-[minmax(220px,1fr)_3fr]">
      <div>
        <h2 id="results-heading" className="font-display text-[20px]">
          What the benchmark found
        </h2>
        <p className="mt-2 max-w-md text-ink-2">
        Can the program learn faster by choosing its own experiments? Median error on conditions it had not seen, over
        six random seeds. Lower is better; below 0.05 counts as recovered.
        </p>
      </div>
      <div className="min-w-0">
        <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse text-left">
          <thead>
            <tr className="border-b border-line-strong text-[12px] text-ink-3">
              <th className="py-2 pr-4 font-medium">Rule being recovered</th>
              <th className="py-2 pr-4 text-right font-medium">Random experiments</th>
              <th className="py-2 pr-4 text-right font-medium">Chosen experiments</th>
              <th className="py-2 pr-4 text-right font-medium">Only watching</th>
              <th className="py-2 text-right font-medium">Seeds where choosing won</th>
            </tr>
          </thead>
          <tbody className="font-mono text-[12.5px]">
            {RULES.map(([problem, label]) => {
              const compared = study.comparisons.find((c) => c.problem === problem)
              return (
                <tr key={problem} className="border-b border-line">
                  <th scope="row" className="py-2 pr-4 font-sans text-[13.5px] font-normal">
                    {label}
                  </th>
                  <td className="num py-2 pr-4 text-right">{median(row(problem, 'random'))}</td>
                  <td className="num py-2 pr-4 text-right">{median(row(problem, 'active'))}</td>
                  <td className="num py-2 pr-4 text-right text-ink-3">{median(row(problem, 'passive'))}</td>
                  <td className="num py-2 text-right">{compared ? `${compared.active_wins_final} of ${compared.pairs}` : 'n/a'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        </div>
      {pooled && pooled.p_final !== null && (
        <p className="mt-4 max-w-2xl text-[12.5px] text-ink-3">
          Over the three simulated rules together, choosing won {pooled.active_wins_final} of {pooled.pairs} seed pairs
          (signed-rank p = {pooled.p_final.toFixed(2)}, a secondary analysis).
          {pooled.p_final >= 0.05 && ' Six seeds are too few to call that an established effect.'}
        </p>
      )}
      </div>
    </section>
  )
}

export default function LandingPage() {
  const { meta } = useMeta()
  const { cells, error } = useCellRule()
  const study = useStudy()

  return (
    <div className="h-full overflow-y-auto">
      <header className="sticky top-0 z-10 border-b border-line bg-surface">
        <div className="flex h-[76px] items-center gap-3 px-[clamp(20px,4vw,88px)]">
          <Logo size={34} />
          <span className="font-display text-[21px] whitespace-nowrap">Reality Engine</span>
          <nav aria-label="Sections" className="ml-auto flex h-full text-[16px] text-ink-2 max-lg:hidden">
            {SCREENS.map((screen) => (
              <Link key={screen.to} to={screen.to} className="flex items-center border-b-2 border-transparent px-4 hover:border-ink hover:text-ink">
                {screen.label}
              </Link>
            ))}
          </nav>
          <Link to="/universe" className="ml-4 rounded-md bg-ink px-4 py-2 text-[15px] font-semibold whitespace-nowrap text-bg hover:bg-white max-lg:ml-auto">
            Open app
          </Link>
        </div>
      </header>

      <main className="px-[clamp(20px,4vw,88px)]">
        <section className="grid items-center gap-[clamp(32px,4vw,88px)] py-10 lg:min-h-[calc(100vh-4.75rem)] lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <div>
            <h1 className="font-display text-[clamp(30px,3.4vw,60px)] leading-[1.15]">
              A small simulated world, and a program that tries to work out its rules
            </h1>
            <p className="mt-6 max-w-[36em] text-[clamp(15px,1.15vw,19px)] leading-relaxed text-ink-2">
              Organisms grow from single cells and compete for food under equations built into the simulator. A second
              program runs experiments on that world, proposes its own equations and is checked against the real ones.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to="/universe" className="rounded-md bg-ink px-4 py-2 font-semibold text-bg hover:bg-white">
                Open the simulation
              </Link>
              <Link to="/scientist" className="rounded-md border border-line-strong px-4 py-2 hover:bg-raised">
                Run an investigation
              </Link>
            </div>
            <p className="mt-6 text-[12.5px] text-ink-3">
              Runs on your own computer, on the processor alone. No account and no paid service.
            </p>
          </div>

          {/* Capped by the window height too, so both rows of bodies are on screen at once. */}
          <figure className="m-0 w-full justify-self-end lg:max-w-[calc((100vh-12rem)*1.5)]">
            <div className="border border-line bg-black">
              {cells && meta ? (
                <Specimens cells={cells} archetypes={meta.archetypes} />
              ) : (
                <p className="p-10 text-center text-[13px] text-ink-3">
                  {error ? 'Start the simulation server to watch organisms grow here.' : 'Preparing the organisms…'}
                </p>
              )}
            </div>
            <figcaption className="mt-2 text-[12px] text-ink-3">
              Six body plans grown by one cell rule, computed live in this page. Click one to cut it in half.
            </figcaption>
          </figure>
        </section>

        {study && <Results study={study} />}

        <section aria-labelledby="how-heading" className="grid gap-x-12 gap-y-4 border-t border-line py-12 lg:grid-cols-[minmax(220px,1fr)_3fr]">
          <h2 id="how-heading" className="font-display text-[20px]">
            How a run works
          </h2>
          <ol className="min-w-0">
            {STEPS.map(([name, text], i) => (
              <li key={name} className="grid gap-x-8 gap-y-1 border-b border-line py-4 sm:grid-cols-[220px_1fr] first:pt-0">
                <h3 className="font-medium">
                  <span className="num mr-3 font-mono text-[12px] text-ink-3">{i + 1}</span>
                  {name}
                </h3>
                <p className="max-w-2xl text-ink-2">{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="grid gap-x-12 gap-y-4 border-t border-line py-12 lg:grid-cols-[minmax(220px,1fr)_3fr]">
          <h2 className="font-display text-[20px]">The research question</h2>
          <div className="max-w-3xl">
            <p className="text-[18px] leading-relaxed">
              Can an uncertainty-aware neural-symbolic scientist discover the underlying rules of emergent artificial
              life, predict its behaviour, and generalise its discoveries to conditions it has never seen?
            </p>
            <p className="mt-3 text-[12.5px] text-ink-3">
              The laws here are rules written into this simulation. Recovering them says something about methods of
              discovery, not about biology or physics.
            </p>
          </div>
        </section>

        <nav aria-label="Screens" className="grid gap-x-8 border-t border-line py-8 sm:grid-cols-2 xl:grid-cols-3">
          {SCREENS.map((screen) => (
            <Link key={screen.to} to={screen.to} className="group grid grid-cols-[110px_1fr] gap-3 border-b border-line py-3">
              <span className="font-medium underline-offset-4 group-hover:underline">{screen.label}</span>
              <span className="text-[13px] text-ink-3">{screen.text}</span>
            </Link>
          ))}
        </nav>
      </main>
    </div>
  )
}

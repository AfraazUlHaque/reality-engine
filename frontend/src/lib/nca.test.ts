// @vitest-environment node
import { describe, expect, it } from 'vitest'
import fixture from './nca.fixture.json'
import { cellMass, decodeFloats, decodeRule, mulberry32, seedState, stepCells, wound } from './nca'

const rule = decodeRule(fixture.rule)

describe('the browser cell rule', () => {
  it('matches the Python rule cell for cell', () => {
    let state = decodeFloats(fixture.before)
    const expected = decodeFloats(fixture.after)
    const random = mulberry32(1) // unused: every living cell fires at rate 1
    for (let i = 0; i < fixture.steps; i++) state = stepCells(rule, state, fixture.genes, fixture.settings, random)
    let worst = 0
    for (let i = 0; i < expected.length; i++) worst = Math.max(worst, Math.abs(state[i]! - expected[i]!))
    expect(cellMass(rule, expected)).toBeGreaterThan(5) // the fixture must contain a body
    expect(worst).toBeLessThan(1e-3)
  })

  it('grows a body from a single cell and replays identically from the same seed', () => {
    const settings = { fireRate: 0.5, gain: 1, rotationDeg: 0, noise: 0 }
    const grow = () => {
      const random = mulberry32(3)
      let state = seedState(rule)
      for (let i = 0; i < 60; i++) state = stepCells(rule, state, [1, 0, 0, 0, 0, 0], settings, random)
      return state
    }
    const body = grow()
    expect(cellMass(rule, body)).toBeGreaterThan(20)
    expect(grow()).toEqual(body)
  })

  it('removes mass when wounded and leaves the original untouched', () => {
    const state = decodeFloats(fixture.before)
    const hurt = wound(rule, state, rule.patch / 2, rule.patch / 2, 3)
    expect(cellMass(rule, hurt)).toBeLessThan(cellMass(rule, state))
    expect(cellMass(rule, state)).toBeGreaterThan(cellMass(rule, hurt))
  })
})

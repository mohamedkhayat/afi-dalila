import { describe, expect, it } from 'vitest'
import { silenceGate } from './voice.js'

describe('silenceGate (continuous voice)', () => {
  const opts = { silenceMs: 1200, maxMs: 15000, threshold: 0.02 }
  it('waits through silence before the visitor speaks', () => {
    const g = silenceGate(opts, 0)
    expect(g(0.001, 5000)).toBe(false)
  })
  it('ends the turn after speech then 1.2 s of quiet, not before', () => {
    const g = silenceGate(opts, 0)
    expect(g(0.2, 1000)).toBe(false)
    expect(g(0.001, 2100)).toBe(false)
    expect(g(0.001, 2300)).toBe(true)
  })
  it('never runs past the maximum length', () => {
    expect(silenceGate(opts, 0)(0.001, 15100)).toBe(true)
  })
})

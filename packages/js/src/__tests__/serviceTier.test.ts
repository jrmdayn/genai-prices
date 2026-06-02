import { describe, expect, it } from 'vitest'

import type { ModelInfo } from '../types'

import { getActiveModelPrice } from '../engine'
import { calcPrice } from '../index'

const MILLION = 1_000_000

describe('service tiers', () => {
  describe('public calcPrice with real Google data', () => {
    const usage = { input_tokens: MILLION, output_tokens: MILLION }

    it('defaults to the standard tier', () => {
      const std = calcPrice(usage, 'gemini-3.5-flash', { providerId: 'google' })
      // standard: input 1.5 + output 9 = 10.5
      expect(std?.total_price).toBeCloseTo(10.5, 6)
    })

    it('applies the discounted batch tier', () => {
      const batch = calcPrice(usage, 'gemini-3.5-flash', { providerId: 'google', serviceTier: 'batch' })
      expect(batch?.total_price).toBeCloseTo(5.25, 6)
    })

    it('falls back to standard for an unknown tier', () => {
      const priority = calcPrice(usage, 'gemini-3.5-flash', { providerId: 'google', serviceTier: 'priority' })
      expect(priority?.total_price).toBeCloseTo(10.5, 6)
    })
  })

  describe('getActiveModelPrice tier + date selection', () => {
    const model: ModelInfo = {
      id: 'combined',
      match: { equals: 'combined' },
      prices: [
        { prices: { input_mtok: 10 } },
        { constraint: { start_date: '2026-01-01', type: 'start_date' }, prices: { input_mtok: 12 } },
        { prices: { input_mtok: 5 }, service_tier: 'batch' },
        { constraint: { start_date: '2026-01-01', type: 'start_date' }, prices: { input_mtok: 6 }, service_tier: 'batch' },
      ],
    }
    const before = new Date('2025-06-01T00:00:00Z')
    const after = new Date('2026-06-01T00:00:00Z')

    it('selects standard tier by date', () => {
      expect(getActiveModelPrice(model, before).input_mtok).toBe(10)
      expect(getActiveModelPrice(model, after).input_mtok).toBe(12)
    })

    it('selects batch tier by date', () => {
      expect(getActiveModelPrice(model, before, 'batch').input_mtok).toBe(5)
      expect(getActiveModelPrice(model, after, 'batch').input_mtok).toBe(6)
    })

    it('falls back to standard for an unknown tier', () => {
      expect(getActiveModelPrice(model, after, 'priority').input_mtok).toBe(12)
    })
  })
})

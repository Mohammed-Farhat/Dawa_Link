import { describe, expect, it } from 'vitest'

import { ApiFailure, mustBeAnId, worthAskingAgain } from './client'

describe('Which failed reads are asked again (the break hunt)', () => {
  it("never asks again what the API refused on purpose: the answer would be the same", () => {
    for (const [code, status] of [
      ['NOT_FOUND', 404],
      ['VALIDATION_ERROR', 422],
      ['FORBIDDEN', 403],
      ['RATE_LIMITED', 429],
    ] as const) {
      expect(worthAskingAgain(0, new ApiFailure(code, status))).toBe(false)
    }
  })

  it('asks again a few times when the network or the server failed', () => {
    expect(worthAskingAgain(0, new TypeError('Failed to fetch'))).toBe(true)
    expect(worthAskingAgain(0, new ApiFailure('INTERNAL_ERROR', 500))).toBe(true)
    expect(worthAskingAgain(2, new ApiFailure('INTERNAL_ERROR', 503))).toBe(true)
    expect(worthAskingAgain(3, new ApiFailure('INTERNAL_ERROR', 503))).toBe(false)
  })
})

describe('An address whose ID has no ID shape', () => {
  it('is a page that is not there', () => {
    for (const id of ['', 'not-a-uuid', '999999999999', '-1', '00000000-0000-0000-0000-00000000000g']) {
      expect(() => mustBeAnId(id)).toThrow(ApiFailure)
      try {
        mustBeAnId(id)
      } catch (error) {
        expect((error as ApiFailure).code).toBe('NOT_FOUND')
      }
    }
  })

  it('lets a real ID through, in either case', () => {
    expect(() => mustBeAnId('77777777-7777-4777-8777-777777777777')).not.toThrow()
    expect(() => mustBeAnId('ABCDEF01-2345-4789-ABCD-EF0123456789')).not.toThrow()
  })
})

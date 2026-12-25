import { beforeEach, describe, expect, it } from 'vitest'
import { forgetRecentRecords, readRecentRecords, rememberRecord } from '../recentRecords'

describe('recently opened records', () => {
  beforeEach(() => sessionStorage.clear())

  it('keeps only type and ID, newest first, without duplicates', () => {
    for (let id = 1; id <= 8; id++) rememberRecord({ kind: 'member', id, title: 'Lena Krüger' } as never)
    rememberRecord({ kind: 'member', id: 5 })
    expect(readRecentRecords().map(entry => entry.id)).toEqual([5, 8, 7, 6, 4, 3])
    expect(JSON.stringify({ ...sessionStorage })).not.toContain('Krüger')
  })

  it('ignores damaged data and forgets on request', () => {
    sessionStorage.setItem('jf.recentRecords', '{"a":1}')
    expect(readRecentRecords()).toEqual([])
    rememberRecord({ kind: 'item', id: 1 })
    forgetRecentRecords()
    expect(readRecentRecords()).toEqual([])
  })
})

import { describe, expect, it } from 'vitest'
import axios from 'axios'
import { libraryParams } from '../training'

describe('libraryParams', () => {
  it('drops empty values and keeps a plain object for the request interceptor', () => {
    const params = libraryParams({
      search: 'knoten', category: null, tag: [1, 4], duration: ['short'], usage: [], ordering: '-last_used_date', limit: 24,
    })
    expect(params).toEqual({ search: 'knoten', tag: [1, 4], duration: ['short'], ordering: '-last_used_date', limit: 24 })
  })

  it('sends lists as repeated keys, as django-filter expects', () => {
    const url = axios.getUri({
      url: '/training/library/', params: { ...libraryParams({ tag: [1, 4] }), department: 2 }, paramsSerializer: { indexes: null },
    })
    expect(url).toBe('/training/library/?tag=1&tag=4&department=2')
  })
})

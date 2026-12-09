import { afterEach, describe, expect, it } from 'vitest'
import type { InternalAxiosRequestConfig } from 'axios'
import apiClient from '@/api'

type Handler = { fulfilled: (config: InternalAxiosRequestConfig) => InternalAxiosRequestConfig }
const intercept = (config: Partial<InternalAxiosRequestConfig>) => {
  const handlers = (apiClient.interceptors.request as unknown as { handlers: Handler[] }).handlers
  return handlers.reduce((current, handler) => handler.fulfilled(current), config as InternalAxiosRequestConfig)
}

describe('aktive Abteilung an GET-Anfragen', () => {
  afterEach(() => localStorage.removeItem('activeDepartmentId'))

  it('behält Filter aus URLSearchParams (Bestand, Fälligkeitsliste)', () => {
    localStorage.setItem('activeDepartmentId', '1')
    const search = new URLSearchParams([['group', 'KLD'], ['type', 'a'], ['type', 'b']])
    const params = intercept({ method: 'get', url: '/equipment/assets/', params: search }).params as URLSearchParams
    expect(params.get('group')).toBe('KLD')
    expect(params.getAll('type')).toEqual(['a', 'b'])
    expect(params.get('department')).toBe('1')
    expect(search.has('department')).toBe(false) // Aufrufer-Objekt bleibt unverändert
  })

  it('überschreibt eine ausdrücklich gewählte Abteilung nicht', () => {
    localStorage.setItem('activeDepartmentId', '1')
    const params = intercept({ method: 'get', url: '/x/', params: new URLSearchParams('department=7') }).params as URLSearchParams
    expect(params.get('department')).toBe('7')
    expect(intercept({ method: 'get', url: '/x/', params: { q: 'a' } }).params).toEqual({ q: 'a', department: '1' })
  })
})

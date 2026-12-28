import { describe, expect, it } from 'vitest'
import { getApiErrorMessage } from '../apiError'

const FALLBACK = 'Formular konnte nicht gespeichert werden'

function httpError(status: number, data: unknown) {
  return { message: `Request failed with status code ${status}`, response: { status, data } }
}

describe('getApiErrorMessage', () => {
  it('uses the detail of a DRF error', () => {
    expect(getApiErrorMessage(httpError(403, { detail: 'Keine Berechtigung.' }), FALLBACK)).toBe('Keine Berechtigung.')
  })

  it('uses the first field message', () => {
    expect(getApiErrorMessage(httpError(400, { title: ['Pflichtfeld.'] }), FALLBACK)).toBe('Pflichtfeld.')
  })

  it('reads schema errors given as path and message', () => {
    const data = { draft_schema: [{ path: 'pages.0', message: 'Jede Seite braucht Abschnitte.' }] }
    expect(getApiErrorMessage(httpError(400, data), FALLBACK)).toBe('Jede Seite braucht Abschnitte.')
  })

  it('never shows an HTML error page, which would render as an empty message', () => {
    // Django's 500 page starts with a line break: its first character used to become the message.
    const html = '\n<!doctype html>\n<html lang="en"><body><h1>Server Error (500)</h1></body></html>\n'
    expect(getApiErrorMessage(httpError(500, html), FALLBACK)).toBe(`${FALLBACK} (HTTP 500)`)
  })

  it('falls back when the body has no readable message', () => {
    expect(getApiErrorMessage(httpError(400, { detail: '  ', other: [] }), FALLBACK)).toBe(FALLBACK)
    expect(getApiErrorMessage(httpError(502, ''), FALLBACK)).toBe(`${FALLBACK} (HTTP 502)`)
  })

  it('reports a lost connection in plain words', () => {
    const expected = `${FALLBACK}: keine Verbindung zum Server.`
    expect(getApiErrorMessage({ message: 'Network Error' }, `${FALLBACK}.`)).toBe(expected)
    expect(getApiErrorMessage({ code: 'ECONNABORTED', message: 'timeout of 1000ms exceeded' }, FALLBACK)).toBe(expected)
    expect(getApiErrorMessage({}, FALLBACK)).toBe(FALLBACK)
    expect(getApiErrorMessage(new TypeError('x is undefined'), FALLBACK)).toBe(FALLBACK)
  })
})

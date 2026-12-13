import { describe, expect, it } from 'vitest'
import { emptyContact, telHref, webHref } from '../contacts'

describe('contacts helpers', () => {
  it('builds dialable tel links', () => {
    expect(telHref('06201 / 12-34')).toBe('tel:062011234')
    expect(telHref('+49 621 123')).toBe('tel:+49621123')
  })

  it('adds a scheme to bare web addresses', () => {
    expect(webHref('www.example.org')).toBe('https://www.example.org')
    expect(webHref('http://example.org')).toBe('http://example.org')
  })

  it('starts new contacts empty and as plain address', () => {
    const contact = emptyContact()
    expect(contact.is_supplier).toBe(false)
    expect(contact.people).toEqual([])
    expect(contact.categories).toEqual([])
  })
})

import { describe, expect, it } from 'vitest'
import { moduleOfPath } from '../useSearchShortcuts'

describe('module of the current page', () => {
  it.each([
    ['/members/7', 'members'],
    ['/members/document-templates', 'documents'],
    ['/aufnahme/antraege/3', 'admissions'],
    ['/qualifications/specialtasks/2', 'qualifications'],
    ['/groups', 'groups'],
    ['/einsaetze/4', 'operations'],
    ['/geraete/bestand', 'equipment'],
    ['/werkstaetten/2', 'equipment'],
    ['/adressbuch', 'contacts'],
    ['/listsomething', ''],
  ])('%s belongs to "%s"', (path, module) => {
    expect(moduleOfPath(path)).toBe(module)
  })
})

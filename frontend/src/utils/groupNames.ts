/** Group names of a member for lists and labels ("Gruppe 1, Leistungsgruppe"); '' without groups. */
export function groupNames(groups: ReadonlyArray<{ name: string }> | null | undefined): string {
  if (!groups?.length) return ''
  return [...groups].map((group) => group.name).sort((a, b) => a.localeCompare(b, 'de')).join(', ')
}

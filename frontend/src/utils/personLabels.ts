import type { AdminUserRole } from '@/types/admin'

export function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  const first = parts[0]
  const last = parts[parts.length - 1]
  if (!first || !last) return '?'
  if (parts.length === 1) return first.slice(0, 2).toUpperCase()
  return `${first[0]}${last[0]}`.toUpperCase()
}

/** "Betreuer in Jugend Nord · Jugendwart überall" */
export function rolesSummary(roles: AdminUserRole[]): string {
  const places = new Map<string, string[]>()
  for (const role of roles) {
    const place = role.department_id === null ? 'überall' : `in ${role.department}`
    places.set(place, [...(places.get(place) ?? []), role.name])
  }
  return [...places].map(([place, names]) => `${names.join(', ')} ${place}`).join(' · ')
}

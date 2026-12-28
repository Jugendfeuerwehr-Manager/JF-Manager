/**
 * What a gesture on the group board means for a member's groups (issue #76).
 *
 * Several groups allowed (the group's `allows_multiple`): dragging adds, Shift + drag moves, ✕
 * removes from that group. One group: dragging and the menu move within the department. The
 * server checks the same rules again; this only decides which request to send.
 */
import type { Group, Member } from '@/types/members'

export interface GroupChange {
  add: number[]
  remove: number[]
  /** Toast text, e.g. „Mia Becker zu „Leistungsspange“ hinzugefügt.“ */
  message: string
}

export interface GroupRefusal {
  refused: string
}

export type GroupGesture = GroupChange | GroupRefusal | null

export function isRefusal(gesture: GroupGesture): gesture is GroupRefusal {
  return gesture !== null && 'refused' in gesture
}

function sameDepartment(member: Member, department: number | null | undefined): number[] {
  const wanted = department ?? null
  return member.groups.filter((group) => (group.department ?? null) === wanted).map((group) => group.id)
}

function isForeign(member: Member, group: Group): boolean {
  if (group.department == null) return false
  return !member.department_ids.includes(group.department)
}

function hasGroup(member: Member, groupId: number): boolean {
  return member.groups.some((group) => group.id === groupId)
}

interface DropInput {
  member: Member
  /** Column the card was dragged from; null for „Ohne Gruppe“. */
  from: Group | null
  /** Column it was dropped on; null for „Ohne Gruppe“. */
  to: Group | null
  shift: boolean
}

export function resolveDrop({ member, from, to, shift }: DropInput): GroupGesture {
  const name = member.full_name
  if ((from?.id ?? null) === (to?.id ?? null)) return null
  if (to === null) {
    if (from === null) return null
    const remove = from.allows_multiple ? [from.id] : sameDepartment(member, from.department)
    return { add: [], remove, message: `${name} aus „${from.name}“ entfernt.` }
  }
  if (isForeign(member, to)) return { refused: `${name} gehört nicht zur Abteilung der Gruppe „${to.name}“.` }
  if (hasGroup(member, to.id)) return { refused: `${name} ist bereits in „${to.name}“.` }
  if (to.allows_multiple && !shift && from !== null) {
    return { add: [to.id], remove: [], message: `${name} zu „${to.name}“ hinzugefügt.` }
  }
  let remove: number[] = []
  if (!to.allows_multiple) remove = sameDepartment(member, to.department)
  else if (from !== null) remove = [from.id]
  const verb = remove.length ? 'verschoben' : 'hinzugefügt'
  const preposition = remove.length ? 'in' : 'zu'
  return { add: [to.id], remove, message: `${name} ${preposition} „${to.name}“ ${verb}.` }
}

/** Menu entry for one group: tick or untick (several allowed), or switch to it (one group). */
export function resolveToggle(member: Member, group: Group): GroupGesture {
  const name = member.full_name
  if (isForeign(member, group)) return { refused: `${name} gehört nicht zur Abteilung der Gruppe „${group.name}“.` }
  if (hasGroup(member, group.id)) return { add: [], remove: [group.id], message: `${name} aus „${group.name}“ entfernt.` }
  if (group.allows_multiple) return { add: [group.id], remove: [], message: `${name} zu „${group.name}“ hinzugefügt.` }
  const remove = sameDepartment(member, group.department)
  if (!remove.length) return { add: [group.id], remove: [], message: `${name} zu „${group.name}“ hinzugefügt.` }
  return { add: [group.id], remove, message: `${name} in „${group.name}“ verschoben.` }
}

/** ✕ on a card: leave the group of that column. */
export function resolveRemove(member: Member, group: Group): GroupGesture {
  if (!hasGroup(member, group.id)) return null
  return { add: [], remove: [group.id], message: `${member.full_name} aus „${group.name}“ entfernt.` }
}

/** „Ohne Gruppe“ in the menu: leave every group of the department. */
export function resolveClear(member: Member, department: number | null): GroupGesture {
  const remove = sameDepartment(member, department)
  if (!remove.length) return null
  return { add: [], remove, message: `${member.full_name} ist jetzt ohne Gruppe.` }
}

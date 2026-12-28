<template>
  <div
    class="member-group-card"
    :class="{ 'is-dragging': isDragging, 'is-readonly': !canEdit }"
    :draggable="canEdit"
    @dragstart.stop="onDragStart"
    @dragend.stop="emit('dragend')"
  >
    <Avatar
      :image="member.avatar_url ?? undefined"
      :label="initials"
      shape="circle"
      size="small"
      class="member-avatar"
    />

    <div class="member-info">
      <span class="member-name">{{ member.full_name }}</span>
      <span class="member-meta">
        <MemberStatusBadge v-if="member.status" :status="member.status" class="status-tag" />
        <span v-if="otherNames.length" class="other-groups" :title="`Auch in: ${otherNames.join(', ')}`">
          <i class="pi pi-clone" aria-hidden="true"></i>
          <span class="other-groups__text">{{ othersLabel }}</span>
        </span>
      </span>
    </div>

    <Button
      v-if="canEdit && currentGroup"
      icon="pi pi-times"
      text
      rounded
      severity="secondary"
      class="card-btn"
      :aria-label="`${member.full_name} aus ${currentGroup.name} entfernen`"
      v-tooltip.top="'Aus dieser Gruppe entfernen'"
      @click.stop="emit('remove')"
    />
    <Button
      v-if="canEdit && menuItems.length"
      icon="pi pi-ellipsis-v"
      text
      rounded
      severity="secondary"
      class="card-btn"
      :aria-label="menuLabel"
      aria-haspopup="true"
      @click.stop="toggleMenu"
    />
    <Menu ref="menuRef" :model="menuItems" popup />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Avatar from '@/components/common/PrivateAvatar.vue'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import MemberStatusBadge from '@/components/members/atoms/MemberStatusBadge.vue'
import type { MenuItem } from 'primevue/menuitem'
import type { Member, Group } from '@/types/members'

interface Props {
  member: Member
  /** Groups shown on the board. */
  groups: Group[]
  /** Group of the board column the card sits in; null in „Ohne Gruppe“. */
  currentGroupId: number | null
  /** Department name per id, for menu headings when the board shows several departments. */
  departmentNames?: Record<number, string>
  canEdit?: boolean
  isDragging?: boolean
}

const props = withDefaults(defineProps<Props>(), { departmentNames: () => ({}), canEdit: true, isDragging: false })

const emit = defineEmits<{
  dragstart: [event: DragEvent]
  dragend: []
  /** Menu: tick, untick or switch to this group. */
  toggle: [groupId: number]
  /** ✕: leave the group of this column. */
  remove: []
  /** Menu „Ohne Gruppe“: leave every group of this department. */
  clear: [departmentId: number | null]
}>()

const menuRef = ref()

const initials = computed(() => {
  const first = props.member.name?.[0] ?? ''
  const last = props.member.lastname?.[0] ?? ''
  return `${first}${last}`.toUpperCase() || '?'
})

const currentGroup = computed(() => props.groups.find((group) => group.id === props.currentGroupId) ?? null)
const memberGroupIds = computed(() => new Set(props.member.groups.map((group) => group.id)))

/** Further board groups of the member; only cards inside a group column mention them. */
const otherNames = computed(() => {
  if (props.currentGroupId === null) return []
  return props.groups
    .filter((group) => group.id !== props.currentGroupId && memberGroupIds.value.has(group.id))
    .map((group) => group.name)
})

const othersLabel = computed(() => {
  if (otherNames.value.length === 1) return `auch ${otherNames.value[0]}`
  return `+${otherNames.value.length} Gruppen`
})

/** Board groups the member may join: central ones and those of its departments. */
const ownGroups = computed(() =>
  props.groups.filter((group) => group.department == null || props.member.department_ids.includes(group.department)),
)

const allowsMultiple = computed(() => ownGroups.value.some((group) => group.allows_multiple))
const menuLabel = computed(() => `${allowsMultiple.value ? 'Gruppen' : 'Gruppe'} von ${props.member.full_name} wählen`)

function groupItem(group: Group): MenuItem {
  const checked = memberGroupIds.value.has(group.id)
  const icon = group.allows_multiple
    ? (checked ? 'pi pi-check-square' : 'pi pi-stop')
    : (checked ? 'pi pi-circle-fill' : 'pi pi-circle')
  return { label: group.name, icon, class: checked ? 'is-checked' : undefined, command: () => emit('toggle', group.id) }
}

function departmentItems(department: number | null, groups: Group[]): MenuItem[] {
  const multiple = groups.some((group) => group.allows_multiple)
  if (multiple) return groups.map(groupItem)
  const none = !groups.some((group) => memberGroupIds.value.has(group.id))
  return [
    { label: 'Ohne Gruppe', icon: none ? 'pi pi-circle-fill' : 'pi pi-circle', command: () => emit('clear', department) },
    ...groups.map(groupItem),
  ]
}

const menuItems = computed<MenuItem[]>(() => {
  const byDepartment = new Map<number | null, Group[]>()
  ownGroups.value.forEach((group) => {
    const key = group.department ?? null
    byDepartment.set(key, [...(byDepartment.get(key) ?? []), group])
  })
  if (byDepartment.size <= 1) {
    const [entry] = [...byDepartment.entries()]
    return entry ? departmentItems(entry[0], entry[1]) : []
  }
  return [...byDepartment.entries()].map(([department, groups]) => ({
    label: department === null ? 'Zentrale Gruppen' : (props.departmentNames[department] ?? 'Abteilung'),
    items: departmentItems(department, groups),
  }))
})

function onDragStart(event: DragEvent) {
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'copyMove'
    event.dataTransfer.setData('text/plain', String(props.member.id))
  }
  emit('dragstart', event)
}

function toggleMenu(event: MouseEvent) {
  menuRef.value?.toggle(event)
}
</script>

<style scoped>
.member-group-card {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.25rem 0.5rem 0.625rem;
  border-radius: 8px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
  cursor: grab;
  user-select: none;
  transition:
    box-shadow 0.15s,
    opacity 0.15s,
    transform 0.15s;
}

.member-group-card.is-readonly {
  cursor: default;
}

.member-group-card:hover {
  box-shadow: 0 2px 8px color-mix(in srgb, var(--p-surface-950) 12%, transparent);
  border-color: var(--p-primary-300);
}

.member-group-card.is-dragging {
  opacity: 0.45;
  box-shadow: none;
  cursor: grabbing;
}

.member-avatar {
  flex-shrink: 0;
}

.member-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.member-name {
  font-size: 0.875rem;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--p-text-color);
}

.member-meta {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  min-width: 0;
}

.status-tag {
  flex: none;
}

/* Long group names are cut, never wrapped; the title names them all. */
.other-groups {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  min-width: 0;
  max-width: 100%;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--jf-color-info-surface);
  color: var(--jf-color-info);
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  white-space: nowrap;
}

.other-groups__text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-btn {
  flex-shrink: 0;
  width: var(--jf-touch-target);
  min-width: var(--jf-touch-target);
  height: var(--jf-touch-target);
  min-height: var(--jf-touch-target);
}
</style>

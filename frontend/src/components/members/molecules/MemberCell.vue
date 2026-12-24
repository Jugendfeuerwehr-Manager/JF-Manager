<template>
  <MemberStatusBadge v-if="column.key === 'status'" :status="member.status" />
  <ContactLink v-else-if="column.key === 'email'" kind="email" :value="member.email" />
  <ContactLink v-else-if="column.key === 'mobile' || column.key === 'phone'" kind="phone" :value="member[column.key]" />
  <span v-else-if="column.key === 'departments'" class="cell-list">
    <DepartmentBadge v-for="id in member.department_ids" :key="id" :department="departments.find((entry) => entry.id === id) ?? null" />
  </span>
  <span v-else-if="column.key === 'parents' && member.parents?.length" class="cell-stack">
    <span v-for="parent in member.parents" :key="parent.id">
      {{ parent.full_name }}
      <ContactLink v-if="parent.mobile || parent.phone" kind="phone" :value="parent.mobile || parent.phone" />
    </span>
  </span>
  <span v-else-if="column.include === 'qualifications' && member.qualifications === null" class="cell-muted" title="Für dieses Mitglied fehlt dir das Recht, Qualifikationen zu sehen">keine Einsicht</span>
  <span v-else-if="column.key === 'qualifications' && held.length" class="cell-list">
    <QualificationState v-for="entry in held" :key="entry.type" :state="entry.state" :expires="entry.date_expires" :name="entry.name" />
  </span>
  <template v-else-if="qualificationId !== null">
    <QualificationState v-if="single" :state="single.state" :expires="single.date_expires" :via="single.via" />
    <span v-else class="cell-muted">fehlt</span>
  </template>
  <span v-else-if="text">{{ text }}</span>
  <span v-else class="cell-muted">–</span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import ContactLink from '@/components/common/ContactLink.vue'
import DepartmentBadge from '@/components/departments/atoms/DepartmentBadge.vue'
import MemberStatusBadge from '@/components/members/atoms/MemberStatusBadge.vue'
import QualificationState from '@/components/members/atoms/QualificationState.vue'
import type { Department } from '@/types/departments'
import type { Member } from '@/types/members'
import type { MemberColumn } from '@/types/memberTable'
import { extraFieldText } from '@/utils/extraFields'
import { groupNames } from '@/utils/groupNames'
import { GENDER_OPTIONS, formatIsoDate } from '@/utils/memberColumns'

/** Value of one column for one member, in the table and on the phone card. */
const props = defineProps<{ member: Member; column: MemberColumn; departments: Department[] }>()

const qualificationId = computed(() =>
  props.column.key.startsWith('qualification.') ? Number(props.column.key.slice('qualification.'.length)) : null,
)
const single = computed(() => props.member.qualifications?.find((entry) => entry.type === qualificationId.value))
const held = computed(() => props.member.qualifications?.filter((entry) => entry.held) ?? [])

const text = computed(() => {
  const { member, column } = props
  if (column.definition) return extraFieldText(column.definition, member.extra_fields?.[column.definition.key])
  switch (column.key) {
    case 'age': return member.age ? String(member.age) : ''
    case 'birthday': return formatIsoDate(member.birthday)
    case 'gender': return GENDER_OPTIONS.find((option) => option.value === member.gender)?.label ?? ''
    case 'canSwimm': return member.canSwimm === undefined ? '' : member.canSwimm ? 'Ja' : 'Nein'
    case 'group': return groupNames(member.groups)
    case 'joined': return formatIsoDate(member.joined)
    case 'left_at': return formatIsoDate(member.left_at)
    case 'city': return member.city
    default: return ''
  }
})
</script>

<style scoped>
.cell-list {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-0-5);
}

.cell-stack {
  display: flex;
  flex-direction: column;
}

.cell-muted {
  color: var(--jf-color-text-muted);
}
</style>

<template>
  <ResponsiveList
    :items="members"
    :loading="loading"
    :rows="rows"
    :paginator="totalRecords > rows"
    :total-records="totalRecords"
    :lazy="true"
    :first="first"
    item-key="id"
    @page="emit('page', $event)"
  >
    <template #item="{ item: member }">
      <div class="member-row">
        <button type="button" class="member-row__main" :aria-label="`${member.full_name} öffnen`" @click="emit('view', member)">
          <MemberIdentity :member="member">
            <span>{{ metaFor(member) }}</span>
            <MemberStatusBadge v-if="member.status" :status="member.status" />
          </MemberIdentity>
        </button>
        <a
          v-if="contactFor(member)"
          class="member-row__call"
          :href="telHref(contactFor(member)!.number)"
          :aria-label="`${contactFor(member)!.name} anrufen (Kontakt von ${member.full_name})`"
        >
          <i class="pi pi-phone" aria-hidden="true"></i>
        </a>
        <dl v-if="detailColumns.length" class="member-row__details">
          <div v-for="column in detailColumns" :key="column.key">
            <dt>{{ column.label }}</dt>
            <dd><MemberCell :member="member" :column="column" :departments="departments" /></dd>
          </div>
        </dl>
      </div>
    </template>
    <template #empty>
      <slot name="empty">
        <StateView kind="empty" title="Keine Mitglieder gefunden" message="Passe Suche oder Filter an oder lege einen neuen Eintrag an." />
      </slot>
    </template>
  </ResponsiveList>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { groupNames } from '@/utils/groupNames'
import { telHref } from '@/utils/contactHref'
import StateView from '@/components/common/StateView.vue'
import ResponsiveList from '@/components/common/ResponsiveList.vue'
import MemberIdentity from '@/components/members/atoms/MemberIdentity.vue'
import MemberStatusBadge from '@/components/members/atoms/MemberStatusBadge.vue'
import MemberCell from '@/components/members/molecules/MemberCell.vue'
import { CARD_INLINE_KEYS, GENDER_OPTIONS } from '@/utils/memberColumns'
import type { Department } from '@/types/departments'
import type { Member } from '@/types/members'
import type { MemberColumn } from '@/types/memberTable'

interface Props {
  members: Member[]
  loading: boolean
  rows: number
  totalRecords: number
  first?: number
  /** Fields below the name; name, picture, status and call button are fixed. */
  columns: MemberColumn[]
  departments?: Department[]
}

const props = withDefaults(defineProps<Props>(), { first: 0, departments: () => [] })

const inlineColumns = computed(() => props.columns.filter((column) => CARD_INLINE_KEYS.includes(column.key)))
const detailColumns = computed(() => props.columns.filter((column) => !CARD_INLINE_KEYS.includes(column.key)))

const emit = defineEmits<{
  page: [event: { first: number; rows: number }]
  view: [member: Member]
  edit: [member: Member]
  delete: [member: Member]
}>()

function inlineText(member: Member, key: string) {
  if (key === 'age') return member.age ? `${member.age} J.` : ''
  if (key === 'group') return groupNames(member.groups)
  if (key === 'gender') return GENDER_OPTIONS.find((option) => option.value === member.gender)?.label
  return member.city
}

function metaFor(member: Member) {
  return inlineColumns.value.map((column) => inlineText(member, column.key)).filter(Boolean).join(' · ')
}

/** First parent with a phone number; members without one get no call button. */
function contactFor(member: Member) {
  for (const parent of member.parents ?? []) {
    const number = parent.mobile || parent.phone
    if (number) return { name: parent.full_name, number }
  }
  return null
}
</script>

<style scoped>
.member-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-0-5);
  padding-right: var(--jf-space-0-5);
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
}

.member-row__main {
  flex: 1;
  min-width: 0;
  min-height: 64px;
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border: 0;
  border-radius: var(--jf-radius-lg);
  background: transparent;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.member-row__details {
  flex-basis: 100%;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  margin: 0 var(--jf-space-1);
  padding: var(--jf-space-1) 0;
  border-top: 1px solid var(--jf-color-border);
  font-size: var(--jf-text-sm);
}

.member-row__details div {
  display: grid;
  grid-template-columns: 8rem minmax(0, 1fr);
  gap: var(--jf-space-1);
}

.member-row__details dt {
  color: var(--jf-color-text-muted);
  overflow-wrap: anywhere;
}

.member-row__details dd {
  margin: 0;
  min-width: 0;
}

.member-row__main:active {
  background: var(--surface-hover);
}

.member-row__call {
  display: inline-grid;
  place-items: center;
  flex: none;
  width: var(--jf-touch-target);
  height: var(--jf-touch-target);
  border-radius: 999px;
  color: var(--jf-color-primary);
  text-decoration: none;
}

.member-row__call:hover {
  background: var(--jf-color-selected);
}

@media (max-width: 480px) {
  /* gap between cards: 1.5rem/0.75rem -> 0.25rem */
  :deep(.mobile-list-grid) {
    gap: var(--jf-space-0-5);
  }

  .member-row {
    gap: 0;
    padding-right: var(--jf-space-0-5);
  }

  /* row height 64px -> 56px, padding 8/12px -> 4/8px */
  .member-row__main {
    min-height: 3.5rem;
    padding: var(--jf-space-0-5) var(--jf-space-1);
  }

  .member-row :deep(.member-identity) {
    gap: var(--jf-space-1);
  }

  .member-row :deep(.member-identity__text) {
    line-height: 1.2;
  }

  .member-row :deep(.member-identity__meta) {
    gap: var(--jf-space-0-5);
  }
}
</style>

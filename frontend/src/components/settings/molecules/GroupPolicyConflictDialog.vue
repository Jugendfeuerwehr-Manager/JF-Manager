<template>
  <AppDialog
    kind="short"
    :visible="conflict !== null"
    :header="conflict ? `${conflict.label} kann nicht umgestellt werden` : ''"
    style="max-width: 560px; width: 95vw"
    @update:visible="(open: boolean) => { if (!open) emit('close') }"
  >
    <div v-if="conflict" class="policy-conflict">
      <Message severity="warn" :closable="false">
        {{ countText }} Ordne {{ conflict.count === 1 ? 'es' : 'sie' }} zuerst einer Gruppe zu, dann lässt sich
        „Nur eine Gruppe“ speichern. Es wird nichts automatisch entfernt.
      </Message>

      <ul v-if="conflict.members.length" class="policy-conflict__list">
        <li v-for="member in conflict.members" :key="member.id" class="policy-conflict__member">
          <RouterLink :to="`/members/${member.id}`" class="policy-conflict__name">{{ member.full_name }}</RouterLink>
          <span class="policy-conflict__groups">{{ member.groups.join(', ') }}</span>
        </li>
      </ul>

      <p v-if="conflict.hidden_count" class="policy-conflict__hint">
        {{ hiddenText }} Wer Mitglieder dieser Abteilung nicht sehen darf, sieht hier nur die Anzahl.
      </p>
    </div>

    <template #footer>
      <Button label="Abbrechen" severity="secondary" @click="emit('close')" />
      <Button label="Zur Gruppenübersicht" icon="pi pi-sitemap" @click="openGroups" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import Message from 'primevue/message'
import type { GroupPolicyConflictState } from '@/stores/groupPolicies'

interface Props {
  conflict: GroupPolicyConflictState | null
}

const props = defineProps<Props>()
const emit = defineEmits<{ close: [] }>()
const router = useRouter()

const countText = computed(() => {
  const count = props.conflict?.count ?? 0
  if (count === 1) return '1 Mitglied ist noch in mehreren Gruppen.'
  return `${count} Mitglieder sind noch in mehreren Gruppen.`
})

const hiddenText = computed(() => {
  const hidden = props.conflict?.hidden_count ?? 0
  if (hidden === 1) return '1 weiteres Mitglied ist nicht aufgeführt.'
  return `${hidden} weitere Mitglieder sind nicht aufgeführt.`
})

function openGroups() {
  emit('close')
  void router.push('/groups')
}
</script>

<style scoped>
.policy-conflict {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

.policy-conflict__list {
  margin: 0;
  padding: 0;
  list-style: none;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
}

.policy-conflict__member {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--jf-space-1) var(--jf-space-3);
  padding: var(--jf-space-2) var(--jf-space-3);
}

.policy-conflict__member + .policy-conflict__member {
  border-top: 1px solid var(--jf-color-border);
}

.policy-conflict__name {
  font-weight: var(--jf-weight-semibold);
}

.policy-conflict__groups,
.policy-conflict__hint {
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.policy-conflict__hint {
  margin: 0;
}
</style>

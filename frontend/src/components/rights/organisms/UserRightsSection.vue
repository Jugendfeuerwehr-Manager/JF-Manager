<template>
  <div class="user-rights">
    <p v-if="store.loading || catalog.loading" role="status" class="muted">Rollen und Rechte werden geladen …</p>
    <Message v-else-if="store.error && !store.roles.length" severity="error" :closable="false">
      {{ store.error }}
      <Button label="Erneut laden" text size="small" @click="reload" />
    </Message>
    <template v-else>
      <Message v-if="catalog.error" severity="warn" :closable="false">{{ catalog.error }} Rechte werden mit ihrem technischen Namen gezeigt.</Message>
      <p v-if="readonly && ownAccount" class="muted">Eigene Rollen und Rechte kann nur eine andere berechtigte Person ändern.</p>
      <UserRoleMatrix :person-name="personName" :readonly="readonly" />
      <UserIndividualRights :person-name="personName" :readonly="readonly" />
      <UserEffectiveRights :person-name="personName" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onUnmounted, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import UserEffectiveRights from '@/components/rights/organisms/UserEffectiveRights.vue'
import UserIndividualRights from '@/components/rights/organisms/UserIndividualRights.vue'
import UserRoleMatrix from '@/components/rights/organisms/UserRoleMatrix.vue'
import { useAuthStore } from '@/stores/auth'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'

interface Props {
  userId: number
  personName: string
  /** Inactive accounts and the own account are shown, not changed. */
  readonly?: boolean
}

const props = withDefaults(defineProps<Props>(), { readonly: false })
const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const auth = useAuthStore()

const ownAccount = computed(() => auth.user?.id === props.userId)
const readonly = computed(() => props.readonly || ownAccount.value)

function reload() {
  void store.load(props.userId)
}

watch(() => props.userId, (id) => {
  void catalog.load()
  void store.load(id)
}, { immediate: true })

onUnmounted(() => store.clear())
</script>

<style scoped>
.user-rights { display: flex; flex-direction: column; gap: var(--jf-space-3); }
.muted { margin: 0; color: var(--jf-color-text-muted); }
</style>

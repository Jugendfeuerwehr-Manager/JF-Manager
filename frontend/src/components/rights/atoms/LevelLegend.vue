<template>
  <ul class="legend" aria-label="Bedeutung der Symbole">
    <li><i class="pi pi-eye" aria-hidden="true" />ansehen</li>
    <li><i class="pi pi-pencil" aria-hidden="true" />anlegen und ändern</li>
    <li><i class="pi pi-trash" aria-hidden="true" />löschen</li>
    <li class="sensitive"><i class="pi pi-lock" aria-hidden="true" />besonders geschützte Daten</li>
  </ul>
</template>

<style scoped>
.legend { display: flex; flex-wrap: wrap; gap: 4px var(--jf-space-2); margin: 0; padding: 0; list-style: none; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
li { display: inline-flex; align-items: center; gap: 6px; }
.sensitive i { color: var(--jf-color-warning); }
</style>

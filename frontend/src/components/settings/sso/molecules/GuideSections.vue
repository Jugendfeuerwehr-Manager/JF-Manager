<script setup lang="ts">
import type { GuideSection } from '../providerGuides'
import CopyField from '../atoms/CopyField.vue'
import GuideText from '../atoms/GuideText.vue'

defineProps<{ sections: GuideSection[]; idPrefix: string }>()
</script>

<template>
  <section v-for="(section, sectionIndex) in sections" :key="section.title" class="guide">
    <h4>{{ section.title }}</h4>
    <ol>
      <li v-for="(step, index) in section.steps" :key="index">
        <GuideText :text="step.text" />
        <CopyField
          v-for="(item, valueIndex) in step.values"
          :id="`${idPrefix}_${sectionIndex}_${index}_${valueIndex}`"
          :key="item.label"
          :label="item.label"
          :value="item.value"
        />
      </li>
    </ol>
  </section>
</template>

<style scoped>
.guide h4 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.guide ol { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding-left: 1.4rem; }
.guide li { line-height: var(--jf-leading-normal); }
.guide .copy-field { margin-top: var(--jf-space-1); }
</style>

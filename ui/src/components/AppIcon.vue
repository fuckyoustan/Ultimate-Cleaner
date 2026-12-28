<script setup>
import { ref } from 'vue';
import { resolveIcon } from '../bridge.js';

const props = defineProps({ pkg: { type: String, required: true }, label: { type: String, required: true } });
const src = ref(`ksu://icon/${props.pkg}`);
const phase = ref('native');

async function onError() {
    if (phase.value === 'fallback' || phase.value === 'loading') return;
    if (phase.value === 'bridge') { phase.value = 'fallback'; return; }
    phase.value = 'loading';
    const icon = await resolveIcon(props.pkg);
    phase.value = icon ? 'bridge' : 'fallback';
    if (icon) src.value = icon;
}
</script>

<template>
    <span v-if="phase === 'fallback'" class="app-icon-placeholder" aria-hidden="true">{{ Array.from(label)[0]?.toUpperCase() || '?' }}</span>
    <img v-else class="app-icon" :src="src" alt="" width="46" height="46" loading="lazy" @error="onError">
</template>

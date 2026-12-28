<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { loadApps, saveProtected } from '../bridge.js';
import AppIcon from './AppIcon.vue';
import UiIcon from './UiIcon.vue';

const emit = defineEmits(['saved', 'saving', 'log']);
const apps = ref([]);
const selected = ref(new Set());
const query = ref('');
const showSystem = ref(false);
const loading = ref(true);
const loaded = ref(false);
const saving = ref(false);
const loadError = ref('');
const saveError = ref('');
const search = ref(null);
let active = true;
onBeforeUnmount(() => { active = false; });

const filtered = computed(() => {
    const term = query.value.trim().toLowerCase();
    return apps.value.filter(app => (showSystem.value || !app.isSystem) && (!term || app.label.toLowerCase().includes(term) || app.pkg.toLowerCase().includes(term)));
});

async function reload() {
    loading.value = true;
    loaded.value = false;
    loadError.value = '';
    saveError.value = '';
    try {
        const result = await loadApps();
        if (!active) return;
        apps.value = result.apps;
        selected.value = result.protectedPackages;
        loaded.value = true;
    } catch (error) {
        if (active) loadError.value = `Could not load Protected apps: ${error.message}`;
    } finally { if (active) loading.value = false; }
}

function revealSwitch({ currentTarget }) {
    if (currentTarget.matches(':focus-visible')) {
        currentTarget.querySelector('.app-switch').scrollIntoView({ block: 'nearest' });
    }
}

function toggle(app) {
    if (app.isLocked || saving.value) return;
    selected.value.has(app.pkg) ? selected.value.delete(app.pkg) : selected.value.add(app.pkg);
}

async function save() {
    if (!loaded.value || loading.value || saving.value) return;
    saving.value = true;
    saveError.value = '';
    emit('saving', true);
    try {
        await saveProtected(selected.value);
        if (active) {
            emit('log', `Saved ${selected.value.size} Protected apps`);
            emit('saved');
        }
    } catch (error) {
        if (active) saveError.value = `Save failed: ${error.message}. Your changes are still here. Try saving again.`;
    } finally { saving.value = false; emit('saving', false); }
}

function clearSearch() { query.value = ''; search.value?.focus(); }
onMounted(reload);
</script>

<template>
    <section id="view-picker" aria-labelledby="picker-title-text">
        <div class="page-heading">
            <a id="btn-back-home" class="page-tile" href="#cleaner" aria-label="Back to Cleaner" :aria-disabled="saving" @click="saving && $event.preventDefault()"><UiIcon name="back" /></a>
            <div>
                <h2 id="picker-title-text" tabindex="-1">Protected apps</h2>
                <p class="page-description">Choose apps to keep running. Core services and your launcher are always protected.</p>
            </div>
        </div>
        <label class="search-label" for="app-search">Search applications</label>
        <div class="search-field">
            <UiIcon name="search" />
            <input id="app-search" ref="search" v-model="query" type="search" placeholder="App name or package" autocomplete="off" :disabled="saving">
            <button v-if="query" id="clear-search-btn" type="button" aria-label="Clear search" @click="clearSearch">×</button>
        </div>
        <div class="list-toolbar">
            <button id="toggle-sys-btn" type="button" class="filter-button" :aria-pressed="showSystem" :disabled="saving" @click="showSystem = !showSystem"><UiIcon v-if="showSystem" name="check" />System apps</button>
            <span id="selected-count" role="status">{{ loaded ? `${selected.size} apps protected` : 'Not loaded yet' }}</span>
        </div>
        <div id="app-list-container" :aria-busy="loading">
            <p v-if="loading" class="loading-state" role="status">Loading Protected apps…</p>
            <div v-else-if="loadError" class="picker-load-error error-panel" role="alert">
                <p>{{ loadError }}</p>
                <button id="retry-apps" type="button" class="tonal-button" @click="reload">Retry loading apps</button>
            </div>
            <template v-else>
                <p v-if="!filtered.length" class="empty-msg loading-state">{{ query ? 'No matching applications found. Try another name or package.' : 'No apps to show. Turn on System apps to see protected services.' }}</p>
                <div v-else class="settings-group app-list">
                    <button v-for="app in filtered" :key="app.pkg" type="button" class="app-item group-row" :class="{ locked: app.isLocked }" :data-pkg="app.pkg" :aria-pressed="selected.has(app.pkg)" :disabled="app.isLocked || saving" @focus="revealSwitch" @click="toggle(app)">
                        <AppIcon :pkg="app.pkg" :label="app.label" />
                        <span class="app-info">
                            <span class="app-name">{{ app.label }}</span>
                            <span class="app-pkg">{{ app.pkg }}</span>
                            <span v-if="app.isLocked" class="locked-label">Always protected</span>
                        </span>
                        <span class="app-switch" aria-hidden="true"><span class="switch-knob"></span></span>
                    </button>
                </div>
            </template>
        </div>
        <p v-if="saveError" id="picker-error" class="error-panel" role="alert">{{ saveError }}</p>
        <footer id="picker-actions" class="picker-actions">
            <a id="cancel-script" class="tonal-button" href="#cleaner" :aria-disabled="saving" @click="saving && $event.preventDefault()">Cancel</a>
            <button id="save-script" type="button" class="primary-button" :disabled="!loaded || loading || saving" @click="save">{{ saving ? 'Saving…' : 'Save Protected apps' }}</button>
        </footer>
    </section>
</template>

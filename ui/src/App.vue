<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { CLEANER_PATH, exec, runCommand } from './bridge.js';
import ProtectedApps from './components/ProtectedApps.vue';
import UiIcon from './components/UiIcon.vue';

const currentRoute = () => ['picker', 'activity'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'cleaner';
const view = ref(currentRoute());
const ramLevel = ref(0);
const fileLevel = ref(0);
const initializing = ref(true);
const busy = ref('');
const saving = ref(false);
const levelSaving = ref(false);
const error = ref('');
const output = ref([]);
const outputElement = ref(null);
const fontSize = ref(14);
const media = window.matchMedia('(prefers-color-scheme: dark)');
const systemDark = ref(media.matches);
const storedTheme = (() => { try { return localStorage.getItem('inazuma-theme'); } catch { return null; } })();
const theme = ref(['light', 'dark', 'system'].includes(storedTheme) ? storedTheme : 'system');
const dark = computed(() => theme.value === 'dark' || (theme.value === 'system' && systemDark.value));
const blocked = computed(() => initializing.value || Boolean(busy.value) || levelSaving.value);
const ramNames = ['Low', 'Normal', 'High', 'Extreme'];
const fileNames = ['Low', 'Mid', 'High', 'Extreme'];
const fileDescriptions = [
    'Low removes recognized cache files only.',
    'Mid adds recognized temporary directories.',
    'High includes additional cache locations.',
    'Extreme uses a fixed allowlist and may remove .nomedia files.'
];

function append(text) {
    output.value.push(String(text));
    if (output.value.length > 2000) output.value.splice(0, output.value.length - 2000);
    nextTick(() => { if (outputElement.value) outputElement.value.scrollTop = outputElement.value.scrollHeight; });
}

async function initialize() {
    initializing.value = true;
    error.value = '';
    try {
        const levels = await Promise.all(['ram', 'files'].map(target => exec(`${CLEANER_PATH} get-level ${target}`)));
        const validLevel = value => /^\s*[0-3]\s*$/.test(value) ? Number(value) : 0;
        ramLevel.value = validLevel(levels[0]);
        fileLevel.value = validLevel(levels[1]);
    } catch (failure) { error.value = `Could not read cleaner settings: ${failure.message}`; append(error.value); }
    finally { initializing.value = false; }
}

async function setLevel(target, level) {
    if (blocked.value) return;
    levelSaving.value = true;
    error.value = '';
    try {
        await exec(`${CLEANER_PATH} set-level ${target} --level ${level}`);
        target === 'ram' ? ramLevel.value = level : fileLevel.value = level;
        append(`${target === 'ram' ? 'RAM' : 'Temporary file'} cleanup level set to ${level}`);
    } catch (failure) { error.value = `Could not save level: ${failure.message}`; append(error.value); }
    finally { levelSaving.value = false; }
}

async function clean(kind) {
    if (blocked.value) return;
    if (kind === 'files' && fileLevel.value === 3 && !confirm('Extreme cleanup removes .nomedia files, which can make media in those folders visible in gallery apps. Continue?')) return;
    const labels = { ram: 'Cleaning RAM', files: 'Cleaning temporary files', stop: 'Stopping third-party apps' };
    const success = { ram: 'RAM cleanup finished', files: 'Temporary file cleanup finished', stop: 'Third-party app stopping completed' };
    const args = kind === 'ram' ? ['ram', '--level', String(ramLevel.value)] : kind === 'files' ? ['clean-files', '--level', String(fileLevel.value)] : ['stop-apps'];
    busy.value = labels[kind];
    error.value = '';
    try { await runCommand(args, append); append(success[kind]); }
    catch (failure) { error.value = `${labels[kind]} failed: ${failure.message}`; append(error.value); }
    finally { busy.value = ''; }
}

function routeChanged() {
    if (saving.value) { history.replaceState(null, '', '#picker'); return; }
    view.value = currentRoute();
    window.scrollTo(0, 0);
    const heading = { cleaner: 'cleaner-title', picker: 'picker-title-text', activity: 'activity-title' }[view.value];
    nextTick(() => document.getElementById(heading)?.focus({ preventScroll: true }));
}
function navClick(event) { if (saving.value) event.preventDefault(); }
function goCleaner() { window.location.hash = 'cleaner'; }
function themeChanged() { systemDark.value = media.matches; }
watch([theme, dark], () => {
    document.documentElement.dataset.theme = dark.value ? 'dark' : 'light';
    document.querySelector('meta[name="theme-color"]').content = dark.value ? '#141218' : '#f7f2fa';
    try { localStorage.setItem('inazuma-theme', theme.value); } catch { /* Themes still work when storage is unavailable. */ }
    try { window.$InazumaRamCleaner?.setLightStatusBars?.(!dark.value); } catch { /* Optional manager integration. */ }
}, { immediate: true });
onMounted(() => {
    initialize();
    window.addEventListener('hashchange', routeChanged);
    media.addEventListener('change', themeChanged);
});
onBeforeUnmount(() => {
    window.removeEventListener('hashchange', routeChanged);
    media.removeEventListener('change', themeChanged);
});
</script>

<template>
    <div class="app-shell">
        <header class="app-header">
            <h1><UiIcon name="memory" />Ultimate Cleaner</h1>
            <label class="theme-control" for="theme-toggle">Theme
                <select id="theme-toggle" v-model="theme"><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select>
            </label>
        </header>
        <main>
            <section v-show="view === 'cleaner'" id="view-home" aria-labelledby="cleaner-title">
                <div class="page-heading">
                    <span class="page-tile"><UiIcon name="cleaner" /></span>
                    <div>
                        <h2 id="cleaner-title" tabindex="-1">Cleaner</h2>
                        <p class="page-description">Manage memory and temporary files.</p>
                    </div>
                </div>
                <p v-if="initializing" class="loading-state" role="status">Loading cleaner settings…</p>
                <div v-if="error" class="error-panel" role="alert"><p>{{ error }}</p><button type="button" class="tonal-button" :disabled="blocked" @click="initialize">Reload settings</button></div>
                <section aria-labelledby="ram-title" class="control-section">
                    <h3 id="ram-title" class="section-label">Memory</h3>
                    <div class="settings-group">
                        <div class="group-row tool-row">
                            <UiIcon name="memory" />
                            <div><strong>RAM cleanup</strong><p>Stops unprotected third-party apps and reclaims memory.</p></div>
                        </div>
                        <div class="group-row level-row">
                            <div class="level-caption">Compression level</div>
                            <div class="level-selector ram-levels" role="group" aria-label="RAM compression level">
                                <button v-for="(label, level) in ramNames" :id="`btn-${level}`" :key="level" type="button" class="level-button" :aria-pressed="ramLevel === level" :disabled="blocked" @click="setLevel('ram', level)">
                                    <UiIcon v-if="ramLevel === level" name="check" />{{ label }}
                                </button>
                            </div>
                        </div>
                        <div class="group-row action-row"><button id="fetch" type="button" class="primary-button" :disabled="blocked" @click="clean('ram')">Clean RAM</button></div>
                    </div>
                </section>
                <section aria-labelledby="files-title" class="control-section">
                    <h3 id="files-title" class="section-label">Storage</h3>
                    <div class="settings-group">
                        <div class="group-row tool-row">
                            <UiIcon name="files" />
                            <div><strong>Temporary files</strong><p>{{ fileDescriptions[fileLevel] }}</p></div>
                        </div>
                        <div class="group-row level-row">
                            <div class="level-caption">Cleanup level</div>
                            <div class="level-selector file-levels" role="group" aria-label="Temporary file cleanup level">
                                <button v-for="(label, level) in fileNames" :id="`file-level-${level}`" :key="level" type="button" class="level-button" :aria-pressed="fileLevel === level" :disabled="blocked" @click="setLevel('files', level)">
                                    <UiIcon v-if="fileLevel === level" name="check" />{{ label }}
                                </button>
                            </div>
                        </div>
                        <div class="group-row action-row"><button id="clean-files" type="button" class="primary-button" :disabled="blocked" @click="clean('files')">Clean temporary files</button></div>
                    </div>
                    <p class="safety-note">Does not remove app data, databases, preferences, downloads, or media. Removing .nomedia may make media visible in gallery apps.</p>
                </section>
                <section aria-labelledby="apps-title" class="control-section">
                    <h3 id="apps-title" class="section-label">Applications</h3>
                    <div class="settings-group">
                        <a id="edit-script-btn" href="#picker" class="group-row tool-row">
                            <UiIcon name="protected" />
                            <span><strong>Protected apps</strong><small>Choose apps to keep running</small></span>
                            <UiIcon name="forward" />
                        </a>
                        <div class="group-row stop-row">
                            <div class="tool-row">
                                <UiIcon name="apps" />
                                <div><strong>Stop third-party apps</strong><p>Stops third-party apps except Protected and reclaims memory. Notifications may pause until you reopen stopped apps.</p></div>
                            </div>
                            <button id="clr-lite-btn" type="button" class="tonal-button" :disabled="blocked" @click="clean('stop')">Stop apps</button>
                        </div>
                    </div>
                </section>
                <a href="#activity" class="activity-link">{{ busy || 'View activity output' }}<UiIcon name="forward" /></a>
            </section>
            <ProtectedApps v-if="view === 'picker'" @saving="saving = $event" @saved="goCleaner" @log="append" />
            <section v-show="view === 'activity'" id="view-activity" aria-labelledby="activity-title">
                <div class="page-heading">
                    <span class="page-tile"><UiIcon name="activity" /></span>
                    <div>
                        <h2 id="activity-title" tabindex="-1">Activity</h2>
                        <p class="page-description">Output from this WebUI session.</p>
                    </div>
                </div>
                <div class="activity-toolbar"><label for="output-size">Text size <select id="output-size" v-model.number="fontSize"><option :value="12">Small</option><option :value="14">Default</option><option :value="18">Large</option></select></label><button type="button" class="clear-terminal tonal-button" @click="output = []">Clear output</button></div>
                <p v-if="!output.length && !busy" class="activity-empty">No activity yet. Run a cleanup from Cleaner to see its output here.</p>
                <div ref="outputElement" class="output-terminal-content" role="log" aria-label="Cleaner output" :style="{ fontSize: `${fontSize}px` }"><p v-for="(line, index) in output" :key="index">{{ line }}</p></div>
            </section>
            <p v-if="busy" class="terminal-loader" role="status">{{ busy }}. You can follow progress in Activity.</p>
        </main>
        <nav class="bottom-nav" aria-label="Main navigation">
            <a v-for="tab in [{ id: 'cleaner', label: 'Cleaner' }, { id: 'picker', label: 'Protected' }, { id: 'activity', label: 'Activity' }]" :id="`nav-${tab.id}`" :key="tab.id" :href="`#${tab.id}`" :aria-current="view === tab.id ? 'page' : undefined" :aria-disabled="saving" @click="navClick"><span class="nav-symbol"><UiIcon :name="tab.id === 'picker' ? 'protected' : tab.id" /></span><span>{{ tab.label }}</span></a>
        </nav>
    </div>
</template>

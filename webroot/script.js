// --- DOM & Path Helpers ---
const $ = id => document.getElementById(id);
const MOD_PATH = '/data/adb/modules/UltimateCleaner';
const CLEANER_PATH = `${MOD_PATH}/ultimate-cleaner`;
const CORE_PROTECTED = new Set(['android', 'com.android.systemui', 'com.android.phone']);
const CONFIG_FILES = new Set(['exclude_list.txt', 'include_list.txt']);
const isPackageName = pkg => /^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$/.test(pkg);

let shellRunning = false;
let fileCleaning = false;
let initialPinchDistance = null;
let currentFontSize = 14;

// --- Terminal Activity Status ---
let loadingEl = null;

function startLoader(prefix = "Processing") {
    stopLoader();
    const out = document.querySelector('.output-terminal-content');
    if (!out) return;

    loadingEl = document.createElement('p');
    loadingEl.className = 'output-content terminal-loader';

    const labelSpan = document.createElement('span');
    labelSpan.textContent = `${prefix} `;

    loadingEl.appendChild(labelSpan);
    out.appendChild(loadingEl);
    out.scrollTop = out.scrollHeight;
}

function stopLoader() {
    if (loadingEl) {
        loadingEl.remove();
        loadingEl = null;
    }
}

// --- Shell Execution Wrappers ---
const exec = cmd => new Promise((resolve, reject) => {
    const cb = `exec_cb_${Date.now()}_${Math.random().toString(36).slice(2)}`;
    window[cb] = (code, stdout, stderr) => {
        delete window[cb];
        code !== 0 ? reject(new Error(stderr)) : resolve(stdout || '');
    };
    try { ksu.exec(cmd, "{}", cb); } catch (e) { delete window[cb]; reject(e); }
});

// --- Event Emitter Helper (No .bind() to prevent undefined crashes) ---
function createEmitter() {
    const listeners = {};
    return {
        on(event, callback) {
            (listeners[event] = listeners[event] || []).push(callback);
        },
        emit(event, ...args) {
            (listeners[event] || []).forEach(callback => callback(...args));
        }
    };
}

function spawn(cmd, args = []) {
    const child = createEmitter();
    child.stdout = createEmitter();
    child.stderr = createEmitter();
    child.stdin = createEmitter();

    const cb = `spawn_cb_${Date.now()}_${Math.random().toString(36).slice(2)}`;
    window[cb] = child;
    child.on("exit", () => delete window[cb]);

    try {
        ksu.spawn(cmd, JSON.stringify(args), "{}", cb);
    } catch (e) {
        queueMicrotask(() => child.emit("error", e));
        delete window[cb];
    }
    return child;
}

// --- Terminal Output Helpers ---
function appendToOutput(text) {
    const out = document.querySelector('.output-terminal-content');
    if (!out) return;
    
    // Keep command output above the active status line.
    if (!text.trim()) {
        const br = document.createElement('br');
        loadingEl && loadingEl.parentNode === out ? out.insertBefore(br, loadingEl) : out.appendChild(br);
    } else {
        const p = document.createElement('p');
        p.className = 'output-content';
        p.textContent = text;
        loadingEl && loadingEl.parentNode === out ? out.insertBefore(p, loadingEl) : out.appendChild(p);
    }
    out.scrollTop = out.scrollHeight;
}

function runAction() {
    if (shellRunning) return;
    shellRunning = true;
    startLoader("[⏳] Clearing RAM");

    const level = document.querySelector('.ram-levels .level-button[aria-pressed="true"]')?.id.split('-')[1] || '0';
    const proc = spawn(CLEANER_PATH, ['ram', '--level', level]);
    proc.stdout.on('data', appendToOutput);
    proc.stderr.on('data', appendToOutput);
    proc.on('exit', code => {
        stopLoader();
        appendToOutput(code === 0 ? "[✅] RAM Cleared" : `[!] RAM cleanup failed (exit ${code})`);
        shellRunning = false;
    });
    proc.on('error', () => {
        stopLoader();
        appendToOutput("[!] Error: Failed to run RAM cleanup");
        shellRunning = false;
    });
}

// --- Config File Read/Write Helpers ---
const readConfig = async (file) => {
    if (!CONFIG_FILES.has(file)) throw new Error('Unrecognized app-list file');
    const raw = await exec(`cat ${MOD_PATH}/${file} 2>/dev/null || true`);
    return new Set(raw.trim().split(/\s+/).filter(isPackageName));
};

const saveConfig = async (file, set) => {
    if (!CONFIG_FILES.has(file)) throw new Error('Unrecognized app-list file');
    const content = Array.from(set).filter(isPackageName).join('\n');
    const encoded = btoa(content);
    await exec(`printf '%s' '${encoded}' | base64 -d > ${MOD_PATH}/${file}.tmp && mv ${MOD_PATH}/${file}.tmp ${MOD_PATH}/${file}`);
};

// --- Main UI Initialization ---
document.addEventListener('DOMContentLoaded', async () => {
    const themeToggle = $('theme-toggle');
    const themePreference = localStorage.getItem('inazuma-theme') || 'system';
    let selectedTheme = themePreference;
    const applyTheme = () => {
        const isDark = selectedTheme === 'dark' || (selectedTheme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
        document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
        themeToggle.setAttribute('aria-label', `Switch to ${isDark ? 'light' : 'dark'} theme`);
        themeToggle.querySelector('.theme-label').textContent = isDark ? 'Light' : 'Dark';
        if (typeof ksu !== 'undefined' && ksu.mmrl) {
            try { $InazumaRamCleaner.setLightStatusBars(!isDark); } catch {}
        }
    };
    applyTheme();
    themeToggle.addEventListener('click', () => {
        const currentIsDark = document.documentElement.dataset.theme === 'dark';
        selectedTheme = currentIsDark ? 'light' : 'dark';
        localStorage.setItem('inazuma-theme', selectedTheme);
        applyTheme();
    });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => {
        if (selectedTheme === 'system') applyTheme();
    });

    const setLevelState = (selector, selectedId) => {
        document.querySelectorAll(selector).forEach(button => {
            const selected = button.id === selectedId;
            button.classList.toggle('selected', selected);
            button.setAttribute('aria-pressed', String(selected));
        });
    };
    const readLevel = async (target, max) => {
        const value = await exec(`${CLEANER_PATH} get-level ${target}`).catch(() => '0');
        const parsed = Number(value.trim());
        return Number.isInteger(parsed) && parsed >= 0 && parsed <= max ? parsed : 0;
    };
    setLevelState('.ram-levels .level-button', `btn-${await readLevel('ram', 3)}`);
    setLevelState('.file-levels .level-button', `file-level-${await readLevel('files', 3)}`);

    // Compression level buttons (0-3)
    [0, 1, 2, 3].forEach(i => {
            $(`btn-${i}`)?.addEventListener('click', async () => {
            try {
                await exec(`${CLEANER_PATH} set-level ram --level ${i}`);
                setLevelState('.ram-levels .level-button', `btn-${i}`);
                appendToOutput(`[✅] Compression level set to ${i}`);
            } catch (err) { appendToOutput(`[!] Failed to set level: ${err.message}`); }
        });
    });

    [0, 1, 2, 3].forEach(level => {
        $(`file-level-${level}`)?.addEventListener('click', async () => {
            try {
                await exec(`${CLEANER_PATH} set-level files --level ${level}`);
                setLevelState('.file-levels .level-button', `file-level-${level}`);
                appendToOutput(`Temporary file cleanup level set to ${level}`);
            } catch (err) { appendToOutput(`[!] Failed to set file level: ${err.message}`); }
        });
    });

    $('clean-files')?.addEventListener('click', () => {
        if (fileCleaning) return;
        const level = Number(document.querySelector('.file-levels .level-button[aria-pressed="true"]')?.id.split('-')[2] || 0);
        if (level === 3 && !confirm('Extreme cleanup removes .nomedia files, which can make media in those folders visible in gallery apps. Continue?')) return;
        fileCleaning = true;
        startLoader('Cleaning recognized cache directories');
        const proc = spawn(CLEANER_PATH, ['clean-files', '--level', String(level)]);
        proc.stdout.on('data', appendToOutput);
        proc.stderr.on('data', appendToOutput);
        proc.on('exit', code => {
            stopLoader();
            appendToOutput(code === 0 ? 'Temporary file cleanup finished' : `Temporary file cleanup failed (exit ${code})`);
            fileCleaning = false;
        });
        proc.on('error', error => {
            stopLoader();
            appendToOutput(`[!] File cleanup failed: ${error.message || error}`);
            fileCleaning = false;
        });
    });

    // Run the app-stop and memory-reclaim action.
    $('clr-lite-btn')?.addEventListener('click', async () => {
        try {
            startLoader("Killing apps");
            const proc = spawn(CLEANER_PATH, ['stop-apps']);
            proc.stdout.on('data', appendToOutput);
            proc.stderr.on('data', appendToOutput);
            proc.on('exit', code => {
                stopLoader();
                appendToOutput(code === 0 ? "Killing apps completed" : `Stopping apps failed (exit ${code})`);
            });
            proc.on('error', e => {
                stopLoader();
                appendToOutput(`[!] Error: ${e}`);
            });
        } catch (err) {
            stopLoader();
            appendToOutput(`[!] Failed: ${err.message}`);
        }
    });

    // Terminal listeners & pinch-zoom
    $('fetch')?.addEventListener('click', runAction);
    document.querySelector('.clear-terminal')?.addEventListener('click', () => {
        stopLoader();
        const terminal = document.querySelector('.output-terminal-content');
        if (terminal) { terminal.innerHTML = ''; currentFontSize = 14; terminal.style.fontSize = '14px'; }
    });

    const termEl = document.querySelector('.output-terminal-content');
    termEl?.addEventListener('touchstart', e => {
        if (e.touches.length === 2) initialPinchDistance = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    });
    termEl?.addEventListener('touchmove', e => {
        if (e.touches.length === 2 && initialPinchDistance) {
            const dist = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
            currentFontSize = Math.min(Math.max(currentFontSize * (dist / initialPinchDistance), 8), 24);
            termEl.style.fontSize = `${currentFontSize}px`;
            initialPinchDistance = dist;
        }
    });

    // ================= VIEW SWITCHER & APP PICKER =================
    const viewHome = $('view-home');
    const viewPicker = $('view-picker');
    const searchInput = $('app-search');
    const clearSearchBtn = $('clear-search-btn');
    const listContainer = $('app-list-container');
    const toggleSysBtn = $('toggle-sys-btn');
    const pullIndicator = $('pull-indicator');
    const tabExcluded = $('tab-excluded');
    const tabIncluded = $('tab-included');

    let allApps = [], excludedSet = new Set(), includedSet = new Set(), lockedSet = new Set(CORE_PROTECTED);
    let savedExcludedSet = new Set();
    let activeTab = 'excluded', showSystem = false;

    // View Switching with URL Hash
    const showView = (target, updateHash = true) => {
        const isPicker = target === 'picker';
        const wasPicker = !viewPicker.classList.contains('hidden');
        viewHome.classList.toggle('hidden', isPicker);
        viewPicker.classList.toggle('hidden', !isPicker);
        if (updateHash && (window.location.hash === '#picker') !== isPicker) {
            isPicker ? (window.location.hash = 'picker') : history.back();
        }
        window.scrollTo(0, 0);
        if (isPicker && !wasPicker) { searchInput.value = ''; clearSearchBtn.classList.add('hidden'); reloadPickerData(); }
    };

    window.addEventListener('hashchange', () => showView(window.location.hash === '#picker' ? 'picker' : 'home', false));
    if (window.location.hash === '#picker') showView('picker', false);

    $('edit-script-btn')?.addEventListener('click', () => showView('picker'));
    $('btn-back-home')?.addEventListener('click', () => showView('home'));
    $('cancel-script')?.addEventListener('click', () => showView('home'));

    // Load installed applications
    async function loadInstalledApps() {
        listContainer.innerHTML = '<div class="loading-state">Fetching installed applications...</div>';
        try {
            try {
                const out = await exec("cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -n 1");
                const lPkg = out.trim().split('/')[0];
                if (isPackageName(lPkg)) lockedSet.add(lPkg);
            } catch {}

            lockedSet.forEach(p => { excludedSet.add(p); includedSet.delete(p); });

            const raw3rd = await exec("pm list packages -3 | cut -d: -f2");
            const userPkgs = new Set(raw3rd.split('\n').map(p => p.trim()).filter(isPackageName));
            const rawAll = await exec("pm list packages | cut -d: -f2");
            const allPkgs = [...new Set([...lockedSet, ...excludedSet, ...includedSet, ...rawAll.split('\n').map(p => p.trim()).filter(isPackageName)])];

            let labels = {};
            if (window.ksu?.getPackagesInfo) {
                try {
                    const info = JSON.parse(await ksu.getPackagesInfo(JSON.stringify(allPkgs)));
                    if (Array.isArray(info)) info.forEach(i => { if (i?.packageName) labels[i.packageName] = i.appLabel || i.label || i.appName; });
                } catch {}
            }

            allApps = allPkgs.map(pkg => ({
                pkg,
                label: labels[pkg] || (pkg === 'com.android.systemui' ? 'System UI' : pkg === 'android' ? 'Android System' : pkg.split('.').pop()),
                isSystem: !userPkgs.has(pkg),
                isLocked: lockedSet.has(pkg)
            }));

            sortAppsWithSelectedOnTop();
            renderAppList();
        } catch (err) {
            const error = document.createElement('div');
            error.className = 'loading-state picker-load-error';
            error.setAttribute('role', 'alert');
            error.textContent = `Failed to load apps: ${err.message}`;
            listContainer.replaceChildren(error);
        }
    }

    function sortAppsWithSelectedOnTop() {
        const isExc = activeTab === 'excluded';
        allApps.sort((a, b) => {
            if (isExc && a.isLocked !== b.isLocked) return a.isLocked ? -1 : 1;
            const aSel = isExc ? (excludedSet.has(a.pkg) ? 1 : 0) : (includedSet.has(a.pkg) ? 1 : 0);
            const bSel = isExc ? (excludedSet.has(b.pkg) ? 1 : 0) : (includedSet.has(b.pkg) ? 1 : 0);
            return aSel !== bSel ? bSel - aSel : a.label.localeCompare(b.label);
        });
    }

    // Unified DRY Render Function
    function renderAppList() {
        const query = (searchInput.value || '').toLowerCase().trim();
        const filtered = allApps.filter(app => showSystem || !app.isSystem);
        const isExc = activeTab === 'excluded';

        $('picker-title-text').textContent = isExc ? "Excluded Apps" : "Included Apps (Force Kill)";
        $('selected-count').textContent = `${isExc ? excludedSet.size : includedSet.size} apps ${isExc ? 'excluded' : 'marked to kill'}`;

        if (!filtered.length) {
            listContainer.innerHTML = '<div class="loading-state">No matching applications found</div>';
            return;
        }

        listContainer.innerHTML = filtered.map(app => {
            const isSel = isExc ? excludedSet.has(app.pkg) : includedSet.has(app.pkg);
            const match = !query || app.label.toLowerCase().includes(query) || app.pkg.toLowerCase().includes(query);
            const stateClass = isSel ? (isExc ? 'selected-excluded' : 'selected-included') : '';
            const lockClass = app.isLocked ? (isExc ? 'locked' : 'blocked') : '';
            const badge = app.isLocked ? `<span class="badge-locked">${isExc ? 'Protected' : 'Cannot Kill'}</span>` : '';

            return `
                <button type="button" class="app-item ${stateClass} ${lockClass}" data-locked="${app.isLocked}" aria-pressed="${isSel}" ${app.isLocked ? 'disabled' : ''} style="display:${match ? 'flex' : 'none'};">
                    <span class="app-info">
                        <span class="app-title-row"><span class="app-name"></span>${badge}</span>
                        <span class="app-pkg"></span>
                    </span>
                    <span class="app-checkbox" aria-hidden="true"></span>
                </button>`;
        }).join('');
        listContainer.querySelectorAll('.app-item').forEach((item, index) => {
            const app = filtered[index];
            if (!app) return;
            item.dataset.pkg = app.pkg;
            item.dataset.name = app.label.toLowerCase();
            item.querySelector('.app-name').textContent = app.label;
            item.querySelector('.app-pkg').textContent = app.pkg;
        });
    }

    // In-place DOM Filter (Prevents keyboard dismiss)
    function filterAppListDOM() {
        const query = (searchInput.value || '').toLowerCase().trim();
        let visible = 0;
        listContainer.querySelectorAll('.app-item').forEach(item => {
            const match = !query || item.dataset.name.includes(query) || item.dataset.pkg.includes(query);
            item.style.display = match ? 'flex' : 'none';
            if (match) visible++;
        });
        let empty = listContainer.querySelector('.empty-msg');
        if (!visible) {
            if (!empty) { empty = document.createElement('div'); empty.className = 'empty-msg loading-state'; empty.textContent = 'No matching applications found'; listContainer.appendChild(empty); }
            empty.style.display = 'block';
        } else if (empty) empty.style.display = 'none';
    }

    // Switch Tabs
    [tabExcluded, tabIncluded].forEach(tab => {
        tab.addEventListener('click', () => {
            const isExc = tab === tabExcluded;
            if ((activeTab === 'excluded') === isExc) return;
            activeTab = isExc ? 'excluded' : 'included';
            tabExcluded.classList.toggle('active', isExc);
            tabIncluded.classList.toggle('active', !isExc);
            tabExcluded.setAttribute('aria-pressed', String(isExc));
            tabIncluded.setAttribute('aria-pressed', String(!isExc));
            sortAppsWithSelectedOnTop();
            renderAppList();
        });
    });

    // Unified Click Handler
    listContainer.addEventListener('click', e => {
        const item = e.target.closest('.app-item');
        if (!item || item.dataset.locked === 'true') return;

        const pkg = item.dataset.pkg;
        const isExc = activeTab === 'excluded';
        const curSet = isExc ? excludedSet : includedSet;
        const oppSet = isExc ? includedSet : excludedSet;
        const activeCls = isExc ? 'selected-excluded' : 'selected-included';

        if (curSet.has(pkg)) {
            curSet.delete(pkg);
            item.classList.remove(activeCls);
            item.setAttribute('aria-pressed', 'false');
        } else {
            curSet.add(pkg);
            oppSet.delete(pkg);
            item.classList.add(activeCls);
            item.setAttribute('aria-pressed', 'true');
        }
        $('selected-count').textContent = `${curSet.size} apps ${isExc ? 'excluded' : 'marked to kill'}`;
    });

    // Pull-to-sort gesture
    let touchY = 0, pullDist = 0;
    listContainer.addEventListener('touchstart', e => { touchY = listContainer.scrollTop === 0 ? e.touches[0].clientY : 0; }, { passive: true });
    listContainer.addEventListener('touchmove', e => {
        if (!touchY) return;
        pullDist = e.touches[0].clientY - touchY;
        if (pullDist > 25 && listContainer.scrollTop === 0) pullIndicator.classList.add('visible');
    }, { passive: true });
    listContainer.addEventListener('touchend', () => {
        if (pullDist > 60 && listContainer.scrollTop === 0) { sortAppsWithSelectedOnTop(); renderAppList(); }
        pullIndicator.classList.remove('visible');
        touchY = pullDist = 0;
    });

    // Search input
    searchInput.addEventListener('input', () => {
        clearSearchBtn.classList.toggle('hidden', !searchInput.value);
        filterAppListDOM();
    });
    clearSearchBtn.addEventListener('click', () => {
        searchInput.value = '';
        clearSearchBtn.classList.add('hidden');
        searchInput.focus();
        filterAppListDOM();
    });

    // Toggle System Apps
    toggleSysBtn.addEventListener('click', () => {
        showSystem = !showSystem;
        toggleSysBtn.classList.toggle('active', showSystem);
        toggleSysBtn.setAttribute('aria-pressed', String(showSystem));
        renderAppList();
    });

    // Reload Picker Data
    async function reloadPickerData() {
        lockedSet.forEach(p => excludedSet.add(p));
        try {
            excludedSet = await readConfig('exclude_list.txt');
            includedSet = await readConfig('include_list.txt');
            savedExcludedSet = new Set(excludedSet);
            lockedSet.forEach(p => { excludedSet.add(p); includedSet.delete(p); });
            appendToOutput("Loaded configuration files");
        } catch (e) { appendToOutput(`Error loading config: ${e.message}`); }
        await loadInstalledApps();
    }

    // Save configurations
    $('save-script')?.addEventListener('click', async () => {
        $('picker-error')?.remove();
        lockedSet.forEach(p => { excludedSet.add(p); includedSet.delete(p); });
        const previousExcluded = new Set(savedExcludedSet);
        let excludedSaved = false;
        try {
            await saveConfig('exclude_list.txt', excludedSet);
            excludedSaved = true;
            await saveConfig('include_list.txt', includedSet);
            savedExcludedSet = new Set(excludedSet);
            appendToOutput(`Saved Excluded (${excludedSet.size}) & Included (${includedSet.size}) apps`);
        } catch (e) {
            let rollbackError = '';
            if (excludedSaved) {
                try { await saveConfig('exclude_list.txt', previousExcluded); }
                catch (rollback) { rollbackError = `; restoring protected apps also failed: ${rollback.message}`; }
            }
            const errorText = `${e.message}${rollbackError}`;
            appendToOutput(`Save failed: ${errorText}`);
            $('picker-error')?.remove();
            const message = document.createElement('p');
            message.id = 'picker-error';
            message.className = 'picker-error';
            message.setAttribute('role', 'alert');
            message.textContent = `Save failed: ${errorText}`;
            $('picker-actions').before(message);
            return;
        }
        showView('home');
    });

});

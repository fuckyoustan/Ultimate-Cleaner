export const MOD_PATH = '/data/adb/modules/UltimateCleaner';
export const CLEANER_PATH = `${MOD_PATH}/ultimate-cleaner`;
const CORE_PROTECTED = ['android', 'com.android.systemui', 'com.android.phone'];
export const isPackageName = value => typeof value === 'string' && value.length < 256 && /^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$/.test(value);
const validProtected = value => value === 'android' || isPackageName(value);
let callbackId = 0;
const callbackName = () => `cleaner_cb_${Date.now()}_${++callbackId}`;
const successfulExit = status => status === 0 || status === '0';

function rootBridge() {
    if (!window.ksu) throw new Error('Open this WebUI in a supported root manager.');
    return window.ksu;
}

export function exec(command) {
    return new Promise((resolve, reject) => {
        const name = callbackName();
        const timer = setTimeout(() => {
            delete window[name];
            reject(new Error('The root manager did not respond. Try again.'));
        }, 30000);
        window[name] = (code, stdout, stderr) => {
            clearTimeout(timer);
            delete window[name];
            successfulExit(code) ? resolve(stdout || '') : reject(new Error(stderr || `Command failed (exit ${code})`));
        };
        try { rootBridge().exec(command, '{}', name); }
        catch (error) { clearTimeout(timer); delete window[name]; reject(error); }
    });
}

export function runCommand(args, onOutput) {
    return new Promise((resolve, reject) => {
        const name = callbackName();
        let finished = false;
        const finish = error => {
            if (finished) return;
            finished = true;
            delete window[name];
            error ? reject(error) : resolve();
        };
        const channel = { emit(event, data) { if (event === 'data' && !finished) onOutput(String(data)); } };
        window[name] = {
            stdout: channel,
            stderr: channel,
            emit(event, value) {
                if (event === 'exit') finish(successfulExit(value) ? null : new Error(`Command failed (exit ${value})`));
                if (event === 'error') finish(new Error(value?.message || String(value)));
            }
        };
        try { rootBridge().spawn(CLEANER_PATH, JSON.stringify(args), '{}', name); }
        catch (error) { finish(error); }
    });
}

const parsePackages = raw => String(raw).split(/\s+/).map(value => value.replace(/^package:/, '')).filter(isPackageName);

export async function loadApps() {
    const raw = await exec(`cat ${MOD_PATH}/exclude_list.txt`);
    const protectedPackages = new Set(String(raw).split(/\s+/).filter(validProtected));
    const locked = new Set(CORE_PROTECTED);
    try {
        const home = await exec('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME');
        const launcher = home.trim().split(/\s+/).pop().split('/')[0];
        if (isPackageName(launcher)) locked.add(launcher);
    } catch { /* Native foreground safeguards remain active if HOME cannot be resolved. */ }
    locked.forEach(pkg => protectedPackages.add(pkg));
    const userPackages = new Set(parsePackages(await exec('pm list packages -3')));
    const packages = [...new Set([...locked, ...protectedPackages, ...parsePackages(await exec('pm list packages'))])];
    const labels = new Map();
    if (window.ksu?.getPackagesInfo) {
        try {
            const info = JSON.parse(await window.ksu.getPackagesInfo(JSON.stringify(packages)));
            if (Array.isArray(info)) info.forEach(item => {
                const label = item?.appLabel || item?.label || item?.appName;
                if (typeof label === 'string') labels.set(item.packageName, label);
            });
        } catch { /* Package names remain usable when labels are unavailable. */ }
    }
    const apps = packages.map(pkg => ({
        pkg,
        label: labels.get(pkg) || ({ android: 'Android System', 'com.android.systemui': 'System UI' })[pkg] || pkg,
        isSystem: !userPackages.has(pkg),
        isLocked: locked.has(pkg)
    }));
    apps.sort((a, b) => Number(b.isLocked) - Number(a.isLocked) || Number(protectedPackages.has(b.pkg)) - Number(protectedPackages.has(a.pkg)) || a.label.localeCompare(b.label));
    return { apps, protectedPackages };
}

export async function saveProtected(packages) {
    const content = [...new Set(packages)].filter(validProtected).join('\n');
    const file = `${MOD_PATH}/exclude_list.txt`;
    await exec(`printf '%s' '${btoa(content)}' | base64 -d > ${file}.tmp && mv ${file}.tmp ${file}`);
}

export async function resolveIcon(pkg) {
    if (!validProtected(pkg) || !window.ksu?.getPackagesIcons) return null;
    try {
        const result = JSON.parse(await window.ksu.getPackagesIcons(JSON.stringify([pkg]), 100));
        if (!Array.isArray(result)) return null;
        const item = result.find(entry => entry && (!entry.packageName || entry.packageName === pkg));
        const icon = item?.icon;
        return typeof icon === 'string' && /^data:image\/(?:png|webp|jpeg);base64,[A-Za-z0-9+/=\s]+$/.test(icon) ? icon : null;
    } catch { return null; }
}

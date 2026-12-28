import test from 'node:test';
import assert from 'node:assert/strict';
import { exec, runCommand, loadApps, saveProtected, resolveIcon, isPackageName } from '../src/bridge.js';

function bridge(handler = () => '') {
    globalThis.window = globalThis;
    globalThis.ksu = {
        exec(command, _options, callback) {
            queueMicrotask(() => {
                try { globalThis[callback](0, handler(command), ''); }
                catch (error) { globalThis[callback](1, '', error.message); }
            });
        }
    };
}

test('absent bridge rejects with a useful error and releases callback', async () => {
    globalThis.window = globalThis;
    delete globalThis.ksu;
    await assert.rejects(exec('unused'), /root manager/i);
    assert.equal(Object.keys(globalThis).filter(key => key.startsWith('cleaner_cb_')).length, 0);
});

test('exec propagates nonzero errors instead of reporting success', async () => {
    bridge(() => { throw new Error('Read denied'); });
    await assert.rejects(exec('cat config'), /Read denied/);
});

test('Protected saves reject missing or invalid exit status', async () => {
    for (const status of [null, undefined, '', false, true, ' ', [], {}, 'invalid']) {
        bridge();
        ksu.exec = (_command, _options, callback) => queueMicrotask(() => globalThis[callback](status, '', ''));
        await assert.rejects(saveProtected(['com.safe.app']), /exit/);
        assert.equal(Object.keys(globalThis).filter(key => key.startsWith('cleaner_cb_')).length, 0);
    }
});

test('streamed commands require an explicit successful exit status', async () => {
    for (const status of [null, undefined, '', false, true, ' ', [], {}, 'invalid']) {
        bridge();
        ksu.spawn = (_command, _args, _options, callback) => queueMicrotask(() => globalThis[callback].emit('exit', status));
        await assert.rejects(runCommand(['ram'], () => {}), /exit/);
        assert.equal(Object.keys(globalThis).filter(key => key.startsWith('cleaner_cb_')).length, 0);
    }
    for (const status of [0, '0']) {
        bridge();
        ksu.spawn = (_command, _args, _options, callback) => queueMicrotask(() => globalThis[callback].emit('exit', status));
        await runCommand(['ram'], () => {});
        ksu.exec = (_command, _options, callback) => queueMicrotask(() => globalThis[callback](status, '', ''));
        await saveProtected(['com.safe.app']);
    }
});

test('streamed native failures reject and remove callbacks', async () => {
    bridge();
    ksu.spawn = (_command, args, _options, callback) => {
        assert.deepEqual(JSON.parse(args), ['stop-apps']);
        queueMicrotask(() => {
            globalThis[callback].stdout.emit('data', '<plain output>');
            globalThis[callback].emit('exit', 7);
        });
    };
    const output = [];
    await assert.rejects(runCommand(['stop-apps'], text => output.push(text)), /exit 7/);
    assert.deepEqual(output, ['<plain output>']);
    assert.equal(Object.keys(globalThis).filter(key => key.startsWith('cleaner_cb_')).length, 0);
});

test('Protected writes are validated, encoded and atomic, never Stop list', async () => {
    const commands = [];
    bridge(command => { commands.push(command); return ''; });
    await saveProtected(new Set(['com.safe.app', 'com.safe.app', '$(bad)', 'com.bad;command']));
    assert.equal(commands.length, 1);
    assert.match(commands[0], /^printf '%s' '[A-Za-z0-9+/=]*' \| base64 -d > .*exclude_list.txt.tmp && mv /);
    assert.equal(atob(commands[0].match(/'%s' '([^']*)'/)[1]), 'com.safe.app');
    assert.doesNotMatch(commands[0], /include_list|\$\(/);
    assert.equal(isPackageName('com.app:worker'), false);
    assert.equal(isPackageName('com.' + 'x'.repeat(256)), false);
});

test('loading apps keeps saved absent packages, locks launcher/core and escapes invalid identifiers', async () => {
    const commands = [];
    bridge(command => {
        commands.push(command);
        if (command.startsWith('cat ')) return 'com.saved.app $(bad)';
        if (command.startsWith('cmd ')) return 'com.launcher/.Home';
        if (command.startsWith('pm ')) return 'com.test.app\ncom.bad"><img';
        return '';
    });
    ksu.getPackagesInfo = () => JSON.stringify([{ packageName: 'com.test.app', appLabel: '<literal>' }]);
    const { apps, protectedPackages } = await loadApps();
    assert.equal(apps.find(app => app.pkg === 'com.test.app').label, '<literal>');
    assert.equal(apps.find(app => app.pkg === 'com.launcher').isLocked, true);
    assert.ok(protectedPackages.has('com.saved.app'));
    assert.ok(protectedPackages.has('com.android.systemui'));
    assert.ok(apps.every(app => app.pkg === 'android' || isPackageName(app.pkg)));
    assert.ok(commands.every(command => !command.includes('include_list')));
});

test('Protected read errors reject before loading an editable empty list', async () => {
    bridge(command => {
        if (command.startsWith('cat ')) throw new Error('Permission denied');
        return '';
    });
    await assert.rejects(loadApps(), /Permission denied/);
});

test('icon fallback accepts only valid raster data from the requested package', async () => {
    bridge();
    const icon = 'data:image/png;base64,aGVsbG8=';
    ksu.getPackagesIcons = (query, size) => {
        assert.deepEqual(JSON.parse(query), ['com.test.app']);
        assert.equal(size, 100);
        return JSON.stringify([{ packageName: 'com.test.app', icon }]);
    };
    assert.equal(await resolveIcon('com.test.app'), icon);
    for (const response of ['broken', 'null', '[{}]', '[{"icon":"https://remote.test/icon.png"}]', '[{"icon":"data:image/svg+xml;base64,YQ=="}]']) {
        ksu.getPackagesIcons = () => response;
        assert.equal(await resolveIcon('com.test.app'), null);
    }
    ksu.getPackagesIcons = () => { throw new Error('Unsupported'); };
    assert.equal(await resolveIcon('com.test.app'), null);
    assert.equal(await resolveIcon('bad/package'), null);
});

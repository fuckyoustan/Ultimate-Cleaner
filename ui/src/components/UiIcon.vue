<script setup>
defineProps({ name: String });
const paths = {
    cleaner: 'm20 3-7 7m-3-2 6 6-2 3-7-7zM7 10l-5 5 6 6h5l1-4M6 19l3-3',
    memory: 'M8 3v3m8-3v3M8 18v3m8-3v3M3 8h3m-3 8h3m12-8h3m-3 8h3M7 6h10a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1Zm3 4h4v4h-4Z',
    files: 'M3 7V5h7l2 2h9v12H3ZM3 10h18',
    apps: 'M4 4h6v6H4zm10 0h6v6h-6zM4 14h6v6H4zm10 0h6v6h-6z',
    search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
    check: 'm4 12 5 5L20 6',
    protected: 'M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6Zm-4 9 3 3 5-6',
    activity: 'M6 3h12v18H6Zm3 5h6m-6 4h6m-6 4h4',
    back: 'm14 6-6 6 6 6',
    forward: 'm9 6 6 6-6 6'
};
</script>

<template>
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name]" /></svg>
</template>

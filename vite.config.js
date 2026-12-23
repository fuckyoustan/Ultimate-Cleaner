import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
    root: 'ui',
    base: './',
    plugins: [vue()],
    build: {
        outDir: '../dist/webroot',
        emptyOutDir: true,
        target: 'es2020'
    }
});

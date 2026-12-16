import { defineConfig } from 'vite';
import { resolve } from 'node:path';

// Content script is injected on demand via chrome.scripting.executeScript,
// which requires a classic (non-module) script -> build it as a single IIFE.
export default defineConfig({
  build: {
    outDir: 'dist',
    emptyOutDir: false,
    target: 'es2022',
    lib: {
      entry: resolve(__dirname, 'src/content/region-selector.ts'),
      name: 'QuizHelperContent',
      formats: ['iife'],
      fileName: () => 'content.js',
    },
  },
});

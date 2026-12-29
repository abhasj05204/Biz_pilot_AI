import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
const target=process.env.BIZPILOT_API_TARGET || 'http://127.0.0.1:8000';
const proxy = { '/api': target, '/health': target };
export default defineConfig({ plugins: [react()], server: { host: '127.0.0.1', proxy }, preview: { host: '127.0.0.1', proxy } });

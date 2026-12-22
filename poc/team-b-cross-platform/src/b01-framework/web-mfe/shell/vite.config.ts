import { defineConfig, type PluginOption } from 'vite';
import react from '@vitejs/plugin-react';
import federationModule from '@originjs/vite-plugin-federation';

type FederationFn = (options: Record<string, unknown>) => PluginOption;
const rawFederation = federationModule as unknown;
const federation = (
  typeof rawFederation === 'function'
    ? rawFederation
    : (rawFederation as { default: unknown }).default
) as FederationFn;

export default defineConfig({
  plugins: [
    react(),
    federation({
      name: 'shell',
      remotes: {
        remoteLibrary: 'http://localhost:5001/assets/remoteEntry.js',
        remoteReader: 'http://localhost:5002/assets/remoteEntry.js',
      },
      shared: ['react', 'react-dom'],
    }),
  ],
  build: { target: 'esnext' },
});
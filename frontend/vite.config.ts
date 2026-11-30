import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Em desenvolvimento, /api vai para o Django (localhost:8000): o front chama a API sem depender de CORS.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': process.env.VITE_PROXY_API ?? 'http://localhost:8000',
    },
  },
  build: {
    rolldownOptions: {
      output: {
        // ECharts (com o mapa) é a maior dependência e muda pouco: num arquivo à parte, fica no cache do
        // navegador entre versões do app.
        codeSplitting: {
          groups: [
            // [\\/]: separador de pasta no Windows (\) e no Linux (/)
            { name: 'echarts', test: /node_modules[\\/](echarts|zrender)/ },
            { name: 'vendor', test: /node_modules/ },
          ],
        },
      },
    },
    chunkSizeWarningLimit: 800,
  },
  test: {
    environment: 'node',
  },
})

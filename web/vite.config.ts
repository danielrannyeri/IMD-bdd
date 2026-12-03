import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// O proxy de /api faz o navegador ver a API na mesma origem durante o
// desenvolvimento. Com isso o cookie de sessao assinado que a API usa para
// identificar o autor funciona sem depender de CORS com credencial, e o front
// nunca precisa saber o endereco do servico.
//
// Em producao o front e estatico e a API fica noutra origem: ai vale o CORS
// com a lista de origens da API, e o endereco entra por VITE_API_URL.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: false,
      },
    },
  },
});

# Testes da nuvem (emulador do Firebase — não toca na produção)

Precisa de: **Node.js 20+** e **Java 21** (por exemplo, Eclipse Temurin) instalados no computador.

```
cd tests/regras
npm install
npx playwright install chromium

npm test            # regras de segurança (fase 1 e fase 2): ~70 verificações
npm run test:sync   # 2+ aparelhos: tempo real, offline/reconexão, aprovação de acesso, versão antiga
```

Cada comando liga o emulador, roda os testes e desliga. Ao final aparece `N OK, 0 falharam`.
Se algo falhar, copie o texto que apareceu e me mande.

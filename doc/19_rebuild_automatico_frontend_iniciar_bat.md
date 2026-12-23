# Marco 19 — Rebuild Automático do Frontend no `iniciar.bat`

## 1. Contexto e Problema Identificado

Após atualizar o repositório via `git pull` (trazendo os Marcos 10 a 18, incluindo a autenticação obrigatória e o componente `LoginScreen.jsx`), o GitWatch continuou abrindo na tela principal antiga, sem a tela de login, enquanto exibia o alerta:

> `Sessão não autenticada. Faça login com sua conta GitHub primeiro.`

### Causa Raiz (Análise Forense)
- A pasta `frontend/dist/` é ignorada pelo `.gitignore` (não é versionada no GitHub).
- Os arquivos de código-fonte em `frontend/src/` foram atualizados em `21/12/2026 23:56`, porém o bundle compilado em `frontend/dist/` ainda era de **`18/12/2026 21:03`** (anterior ao Marco 10).
- O script `iniciar.bat` verificava apenas `if not exist "frontend\dist\index.html"`. Como o arquivo antigo já existia localmente, o build era ignorado.
- O backend novo subia corretamente deslogado (`[STARTUP] GitWatch iniciado em estado deslogado (aguardando autenticação).`) e retornava HTTP `401` para ações protegidas, enquanto a interface servida era a versão antiga (sem `LoginScreen`).

## 2. Solução Implementada

1. **Recompilação imediata da interface:** Executado `npm run build` em `frontend/`, gerando o novo bundle atualizado com `LoginScreen.jsx` e todos os recursos até o Marco 18.
2. **Detecção automática de build desatualizado em `iniciar.bat`:**
   - Refatorado o fluxo usando rótulos (`goto`) para evitar falhas de parsing do `cmd.exe` com parênteses em blocos `if (...)` (prevenindo regressão do Marco 02).
   - Compara o `LastWriteTimeUtc` de `frontend\dist\index.html` com `frontend\index.html`, `frontend\vite.config.js` e todos os arquivos dentro de `frontend\src\`.
   - Compara `frontend\package.json` e `frontend\package-lock.json` com `frontend\node_modules\.package-lock.json` para rodar `npm install` apenas quando dependências mudarem.
   - Se o build já estiver atualizado, não executa `npm`, mantendo o arranque rápido (*Lean Software*).
   - Adicionado tratamento de erro explícito caso `npm install` ou `npm run build` falhem.

## 3. Segurança e Impacto
- **Isolamento mantido:** Nenhuma alteração nas travas de autenticação (`401` enquanto deslogado) ou no `.env` local.
- **Portabilidade:** Qualquer máquina que clonar ou executar `git pull` e rodar `iniciar.bat` receberá automaticamente a interface sincronizada com o backend.

## 4. Arquivos Alterados
- `iniciar.bat`
- `README.md`
- `HISTORICO.md`
- `doc/19_rebuild_automatico_frontend_iniciar_bat.md`

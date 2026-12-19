# Memorial Técnico 09 — Adição de `.gitignore` do Repositório

**Data:** 2026-12-18  
**Marco:** 09  
**Escopo:** Criação do arquivo `.gitignore` na raiz do **GitWatch** para impedir o versionamento de ambientes locais, dependências, logs e cache travado do WebView2.

---

## 1. Diagnóstico

Ao inicializar o repositório no GitHub Desktop, o Git tentou indexar **9.328 arquivos**, incluindo:
- `.venv/` e `__pycache__/` (ambiente virtual e bytecode Python);
- `frontend/node_modules/` e `frontend/dist/`;
- `data/webview/` (cache do Edge WebView2 — o arquivo `EBWebView/Default/Network/Cookies` fica travado em uso e dispara `Permission denied`);
- `data/config.json` (preferências/pastas locais do usuário) e `logs/`.

## 2. Solução Aplicada

Criado `.gitignore` na raiz excluindo `.venv/`, `__pycache__/`, `frontend/node_modules/`, `frontend/dist/`, `data/`, `logs/`, arquivos `.env`/chaves e temporários do sistema.

> **Nota para quem clonar:** ao dar duplo clique em `iniciar.bat`, o próprio script cria o `.venv`, instala `requirements.txt` e compila `frontend/dist` automaticamente.

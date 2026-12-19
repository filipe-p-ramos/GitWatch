# Memorial Técnico 02 — Correção do `iniciar.bat` e Log de Crash sob `pythonw.exe`

**Data:** 2026-12-18  
**Marco:** 02  
**Escopo:** Correção da falha silenciosa ao clicar em `iniciar.bat` após mover o projeto para `C:\Users\Filipe\Documents\Google Antigravity\GitWatch`.

---

## 1. Diagnóstico (Causa Raiz)

Ao executar `iniciar.bat` pelo `cmd`, o script falhava imediatamente com código de saída `255` e mensagem `... foi inesperado neste momento.`.

- **Motivo:** A linha `echo [GitWatch] Compilando interface grafica (React/Vite)...` dentro do bloco `if not exist "frontend\dist\index.html" (...)` continha o caractere `)` sem escape, fazendo o interpretador de lotes do Windows (`cmd.exe`) fechar prematuramente o bloco `if` antes da hora.
- **Efeito colateral:** Como o erro acontecia antes do `start`, a janela preta piscava e fechava sem iniciar o aplicativo nem gravar log.
- **Melhoria complementar:** Caso o aplicativo encontre algum erro inesperado ao rodar sob `pythonw.exe` (sem console), agora há captura global gravando o traceback em `logs/crash.log` e exibindo uma caixa de erro nativa do Windows.
- **Aviso de depreciação:** Alterado `ws="websockets"` para `ws="auto"` na configuração do Uvicorn.

## 2. Ações Realizadas

1. Removidos parênteses não escapados dentro do bloco `if` em `iniciar.bat`.
2. Adicionado tratamento global de exceções com gravação em `logs/crash.log` e `MessageBoxW` em `backend/launcher.py`.
3. Atualizado `ws="auto"` no `uvicorn.Config`.
4. Validada a execução real de `iniciar.bat` no caminho com espaço (`Google Antigravity\GitWatch`).

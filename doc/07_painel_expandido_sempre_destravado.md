# Memorial Técnico 07 — Painel Expandido Sempre Livre para Mover

**Data:** 2026-12-18  
**Marco:** 07  
**Escopo:** Garantir que o painel expandido (`panel`) possa ser sempre arrastado livremente mesmo quando o modo barra estiver com o cadeado ativado (`taskbar_locked = true`), preservando a posição travada da barra ao recolher novamente.

---

## 1. Diagnóstico

- Anteriormente, `_start_interactive_drag()` verificava `taskbar_locked` globalmente, bloqueando também o arraste quando a janela estava expandida no modo `panel` (onde não existe botão de cadeado).
- Além disso, a `TitleBar.jsx` ainda dependia de `.pywebview-drag-region` em vez do arraste nativo Win32.

## 2. Solução Aplicada

1. **`_start_interactive_drag()` em `backend/launcher.py`:**
   - No modo `panel`: **ignora `taskbar_locked`**, mantém `topmost=False` e salva a posição em `panel_bounds` (sem sobrescrever `taskbar_bounds`).
   - No modo `taskbar`: continua respeitando `taskbar_locked` e mantendo `topmost=True`.
2. **`TitleBar.jsx`:** conectada diretamente ao `begin_drag()` nativo Win32 (`onMouseDown`) para arraste suave e confiável em qualquer tela/DPI.

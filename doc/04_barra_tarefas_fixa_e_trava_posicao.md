# Memorial Técnico 04 — Barra Fixa sobre a Taskbar (Estilo *Task Bar Hero*) e Trava de Posição

**Data:** 2026-12-18  
**Marco:** 04  
**Escopo:** Encaixe automático pixel-perfect no espaço vazio da barra de tarefas do Windows 11 (à esquerda do ícone `^` / bandeja), keeper thread *always-on-top* que impede a barra de tarefas de cobrir o widget, botão **Barra** explícito no topo e trava de posição (`🔒/🔓`).

---

## 1. Diagnóstico do Comportamento Anterior

1. O modo barra abria por padrão **acima** da taskbar (`above`) em vez de **por cima** dela (`overlay`).
2. No Windows 11, clicar no botão Iniciar, no relógio ou na própria barra de tarefas eleva a janela `Shell_TrayWnd` para `HWND_TOPMOST`, cobrindo janelas comuns mesmo com `on_top=True`.
3. O botão para alternar ao modo barra usava apenas um ícone discreto sem rótulo no topo da janela.

## 2. Decisões Técnicas

### A. Ancoragem Exata via Win32 (`TrayNotifyWnd`)
- Em `backend/desktop/win32_utils.py`, `get_work_area_and_taskbar()` localiza `Shell_TrayWnd` e a janela filha `TrayNotifyWnd` (`x=1279` na tela `1536x960` do usuário), posicionando o **GitWatch** exatamente no vão livre à esquerda da seta `^` e à direita dos ícones centralizados.
- Altura compacta `38px` (centralizada verticalmente na barra de `48px`), com `min_size=(260, 34)` para não ultrapassar a taskbar.

### B. Manutenção *Always-Above-Taskbar* (Sem Roubar Foco)
- Em `backend/launcher.py`, `_topmost_keeper_loop()` reafirma `SetWindowPos(..., HWND_TOPMOST, ..., SWP_NOACTIVATE | SWP_SHOWWINDOW)` a cada `0.35s` enquanto o app está no modo `taskbar`.
- Resultado: mesmo clicando no Iniciar, Chrome ou Antigravity, o widget permanece sempre visível sobre a barra, sem roubar foco de teclado.

### C. Trava de Posição Persistente e Botão de Encaixe
- Botão **`🔒 / 🔓`** na própria barra: ao travar, lê `GetWindowRect` real da janela, persiste `(x, y, width, height)` em `data/config.json` (`taskbar_bounds` e `taskbar_locked=true`) e impede deslocamentos acidentais.
- Botão **`Pin` (Encaixar)** retorna imediatamente ao vão livre ao lado de `TrayNotifyWnd`.
- Botão **`Barra`** claramente identificado na `TitleBar.jsx` do painel completo.
- Por que não um Widget oficial do Windows 11 (lado esquerdo/clima)? Widgets nativos exigem pacote **MSIX + servidor COM em WinUI 3 / Visual Studio**, inviabilizando o formato portable. O overlay ancorado em Win32 é 100% portable, mais leve e mantém todos os 4 projetos sempre visíveis sem abrir nenhum menu.

# Memorial Técnico 06 — Arraste Livre, Redimensionamento Horizontal e Rótulos Curtos na Barra

**Data:** 2026-12-18  
**Marco:** 06  
**Escopo:** Correção do arraste lateral da barra sobre a taskbar do Windows 11, adição de redimensionamento horizontal pelas bordas esquerda/direita e encurtamento inteligente de prefixo comum nas pílulas.

---

## 1. Diagnóstico

1. A região `.pywebview-drag-region` sobre uma alça pequena no WebView2 dentro da janela frameless não respondia de forma confiável para arrastar a barra lateralmente.
2. Com 4 repositórios de prefixo longo (`Actum_*`), a barra de `542px` invadia levemente o ícone do **Antigravity** e cortava o 4º projeto.
3. Não havia alças para ajustar manualmente a largura da barra.

## 2. Solução Aplicada

- **Arraste nativo via Win32 (`begin_drag`):** `GetCursorPos()` + `GetAsyncKeyState(VK_LBUTTON)` em thread dedicada (`12ms` / ~80fps), movendo a janela com `SetWindowPos(..., HWND_TOPMOST, ..., SWP_NOACTIVATE)` enquanto o botão esquerdo está pressionado. Independe do WebView2/EdgeChromium e salva automaticamente `(x, y, width, height)` ao soltar.
- **Redimensionamento horizontal (`begin_resize("left" | "right")`):** alças invisíveis de `6px` nas bordas esquerda e direita (`cursor: ew-resize` com realce azul ao passar o mouse). Pela borda esquerda, ancora o lado direito contra a seta `^` enquanto ajusta largura e `x` simultaneamente; largura permitida entre `260px` e `1400px`.
- **Rótulos curtos inteligentes (`buildShortLabels`):** quando todos os projetos compartilham prefixo seguido de separador (ex.: `Actum_`), a barra exibe `HOME`, `TI`, `FNC`, `PRO` (mantendo o nome completo no tooltip). Ocultada a barra horizontal de rolagem para visual limpo.
- **Memória persistente:** a última posição e largura arrastadas passam a ser lembradas mesmo com o cadeado destravado.

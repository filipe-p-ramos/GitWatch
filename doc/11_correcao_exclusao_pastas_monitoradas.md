# Memorial Técnico 11 — Correção na Exclusão de Pastas Monitoradas

**Data:** 2026-12-21  
**Marco:** 11  
**Escopo:** Corrigir o layout CSS da lista de pastas em Configurações (que podia esconder/comprimir o botão de lixeira em caminhos longos) e reforçar o endpoint e a normalização de caminhos ao remover uma pasta monitorada.

---

## 1. Diagnóstico

1. **Estouro horizontal em Flexbox (`styles.css`):** Em contêineres `flex-direction: column` (`.drawer-body`, `.setting-card`, `.folder-item`), a ausência de `min-width: 0` e `overflow-x: hidden` permitia que caminhos longos com `white-space: nowrap` empurrassem ou comprimissem o `.icon-btn` de lixeira na janela estreita (`440px`).
2. **Remoção via `DELETE` com body e comparação literal (`App.jsx`, `api.py`, `monitor_service.py`):** Alguns ambientes HTTP/WebView tratam corpo em requisições `DELETE` de forma restritiva, e a comparação literal de strings podia falhar diante de barras finais (`\`, `/`) ou aliases de caminho.

---

## 2. Alterações Realizadas

- **`frontend/src/styles.css`:** Adicionados `flex-shrink: 0` em `.icon-btn`, `overflow-x: hidden` em `.drawer-body` e `min-width: 0; width: 100%` em `.setting-card`, `.setting-row` e `.folder-item` (com `overflow: hidden`), mantendo o botão de lixeira sempre visível e clicável à direita.
- **`frontend/src/components/SettingsDrawer.jsx` e `frontend/src/App.jsx`:** Botão de remoção com `type="button"` e estado de carregamento por pasta (`removingFolder`), chamando `POST /api/folders/remove`.
- **`backend/routes/api.py`:** Adicionado endpoint `POST /api/folders/remove` e atualizado `DELETE /api/folders` para aceitar tanto JSON body quanto query parameter `path`.
- **`backend/services/monitor_service.py`:** `remove_folder()` agora compara caminhos normalizados (`Path.resolve()`, sem barra final e case-insensitive), atualiza `config.json`, reinicia os watchers e recalcula o snapshot imediatamente.

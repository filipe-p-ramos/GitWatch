# Memorial Técnico 14 — Botões de Pasta e GitHub no Cabeçalho do Repositório

**Data:** 2026-12-21  
**Marco:** 14  
**Escopo:** Mover os botões de atalho **Abrir pasta no Explorer** e **Abrir no GitHub** do rodapé expandido do card para a barra de título de cada repositório (`.repo-row`), junto aos botões de atualização (`Fetch`, `Pull`, `Push`).

---

## 1. Motivação

Permitir abrir a pasta local ou o repositório remoto no GitHub com um único clique mesmo com o card recolhido, mantendo todas as ações rápidas alinhadas no cabeçalho do repositório.

---

## 2. Alterações Realizadas

- **`frontend/src/components/RepoCard.jsx`:** Movidos os botões `FolderOpen` e `ExternalLink` para `.repo-actions` (com `stopPropagation` via `stopAnd()` para não expandir/recolher o card ao clicar) e removida a duplicação do rodapé `.repo-meta-line`.
- **`frontend/src/styles.css`:** Adicionado divisor sutil `.repo-actions-divider` separando os atalhos (`Pasta` / `GitHub`) dos controles Git (`Fetch` / `Pull` / `Push`).

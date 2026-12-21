# Memorial Técnico 17 — Auto-Altura do Campo de Mensagem de Commit

**Data:** 2026-12-21  
**Marco:** 17  
**Escopo:** Expandir automaticamente o campo de mensagem de commit para no mínimo 2 linhas quando houver texto (digitado ou gerado por IA), evitando cortar mensagens longas.

---

## 1. Alterações Realizadas

- **`frontend/src/components/RepoCard.jsx`:** Adicionado `useRef` + `useEffect` para ajustar dinamicamente a altura da `<textarea>` (`28px` vazia; mínimo `48px` com texto, crescendo automaticamente até `112px`).
- **`frontend/src/styles.css`:** Adicionados `min-height: 48px` em `.commit-input.has-text`, `max-height: 112px`, `line-height: 1.42`, `overflow-y: auto` e alinhamento superior do botão **Generate** dentro de `.commit-input-wrap`.

# Memorial Técnico 18 — Botão `Push All` na Barra de Resumo

**Data:** 2026-12-21  
**Marco:** 18  
**Escopo:** Transformar o indicador `↑ X p/ push` da barra de resumo em um botão clicável que executa `git push` em todos os repositórios com commits locais pendentes (`ahead > 0`).

---

## 1. Alterações Realizadas

- **`backend/services/monitor_service.py` e `backend/routes/api.py`:** Adicionado `ahead_commits` ao resumo do snapshot, implementado `MonitorService.push_all()` (com verificação de autenticação, auditoria individual por repositório, atualização da timeline e broadcast via WebSocket) e exposto o endpoint protegido `POST /api/actions/push-all`.
- **`frontend/src/App.jsx` e `frontend/src/styles.css`:** Convertido o badge `.stat-pill.ahead` em `<button>` interativo com estado de carregamento (`pushingAll`), proteção contra clique duplo e tooltip detalhando o total de commits e projetos pendentes.

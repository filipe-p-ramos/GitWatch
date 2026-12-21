# Memorial Técnico 16 — Lista Dinâmica de Modelos de IA e Atalhos Diretos para Geração de Chaves

**Data:** 2026-12-21  
**Marco:** 16  
**Escopo:** Substituir o campo digitado de modelo na aba **IA** por um `<select>` dinâmico alimentado diretamente pela API do provedor escolhido (Gemini, Groq, OpenAI ou Ollama) e adicionar botão direto para abrir a página oficial de geração de chave/download de cada provedor.

---

## 1. Motivação

Digitar manualmente o identificador do modelo (ex.: `gemini-3.5-flash-lite`) gera risco de erro de digitação e desatualização quando o provedor lança ou descontinua versões. Além disso, cada provedor possui uma página própria para gerar API Keys.

---

## 2. Alterações Realizadas

- **`backend/services/ai_service.py`:** Adicionadas `_list_gemini_models_sync()`, `_list_openai_compat_models_sync()`, `_list_ollama_models_sync()` e `list_available_models()`, além de `SUGGESTED_MODELS` como fallback quando ainda não há chave configurada.
- **`backend/schemas/models.py`, `backend/services/monitor_service.py` e `backend/routes/api.py`:** Criado endpoint autenticado `POST /api/ai/models` aceitando `provider`, `api_key` opcional e `ollama_url` opcional.
- **`backend/launcher.py`:** Adicionada `open_external_url()` com allowlist estrita de domínios HTTPS oficiais (`aistudio.google.com`, `console.groq.com`, `platform.openai.com`, `ollama.com`, `github.com`).
- **`frontend/src/components/SettingsDrawer.jsx` e `frontend/src/styles.css`:** Campo **Modelo** convertido em `<select>` dinâmico com botão de atualização (`↻`) e feedback de origem (`live` vs `suggested`), além do botão contextual para abrir diretamente a página oficial de chaves/download do provedor selecionado.

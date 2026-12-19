# Memorial Técnico 08 — Atualização do Modelo Padrão do Gemini (`gemini-3.5-flash-lite`)

**Data:** 2026-12-18  
**Marco:** 08  
**Escopo:** Correção do erro `Gemini HTTP 404` ao gerar mensagem de commit para novas chaves do Google AI Studio.

---

## 1. Diagnóstico

Ao clicar em **Generate** para o arquivo `teste.txt`, a API do Google respondeu:

```text
HTTP 404: This model models/gemini-2.5-flash is no longer available to new users.
Please update your code to use models/gemini-3.5-flash-lite
```

A autenticação e o monitoramento de arquivos funcionaram corretamente; apenas o modelo padrão anterior (`gemini-2.5-flash`) foi descontinuado para novas contas.

## 2. Solução Aplicada

1. Atualizado o modelo padrão do Gemini para **`gemini-3.5-flash-lite`** em `config.py`, `ai_service.py`, `SettingsDrawer.jsx`, `App.jsx` e `data/config.json`.
2. Adicionado **fallback automático** em `_call_gemini_sync()`: caso um modelo antigo salvo pelo usuário retorne `404`, tenta automaticamente `gemini-3.5-flash-lite` (e normaliza eventual prefixo `models/`).
3. Tratamento explícito de arquivos vazios no prompt (`(arquivo vazio ou sem diferenças textuais)`).
4. Testada chamada real de geração de commit usando a chave salva no Cofre do Windows.

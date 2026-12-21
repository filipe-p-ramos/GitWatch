from __future__ import annotations

import asyncio
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from backend.core.vault import delete_env_secret, get_env_secret, mask_secret, set_env_secret

AI_ENV_KEYS: dict[str, tuple[str, tuple[str, ...]]] = {
    "gemini": ("GITWATCH_AI_KEY_GEMINI", ("GEMINI_API_KEY", "GOOGLE_API_KEY")),
    "groq": ("GITWATCH_AI_KEY_GROQ", ("GROQ_API_KEY",)),
    "openai": ("GITWATCH_AI_KEY_OPENAI", ("OPENAI_API_KEY",)),
}

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
    "ollama": "llama3.2",
}

SUGGESTED_MODELS: dict[str, list[dict[str, str]]] = {
    "gemini": [
        {"id": "gemini-3.5-flash-lite", "label": "gemini-3.5-flash-lite (recomendado)"},
        {"id": "gemini-2.5-flash", "label": "gemini-2.5-flash"},
        {"id": "gemini-2.5-flash-lite", "label": "gemini-2.5-flash-lite"},
        {"id": "gemini-2.0-flash", "label": "gemini-2.0-flash"},
    ],
    "groq": [
        {"id": "llama-3.3-70b-versatile", "label": "llama-3.3-70b-versatile (recomendado)"},
        {"id": "llama-3.1-8b-instant", "label": "llama-3.1-8b-instant"},
        {"id": "gemma2-9b-it", "label": "gemma2-9b-it"},
    ],
    "openai": [
        {"id": "gpt-4o-mini", "label": "gpt-4o-mini (recomendado)"},
        {"id": "gpt-4.1-mini", "label": "gpt-4.1-mini"},
        {"id": "gpt-4o", "label": "gpt-4o"},
    ],
    "ollama": [
        {"id": "llama3.2", "label": "llama3.2"},
        {"id": "qwen2.5-coder", "label": "qwen2.5-coder"},
        {"id": "mistral", "label": "mistral"},
    ],
}

_SENSITIVE_FILE_PATTERNS = re.compile(
    r"(^|/)(\.env(\..+)?|.*\.(pem|key|pfx|p12|crt)|id_rsa.*|id_ed25519.*|.*credentials.*|.*secret.*)$",
    re.IGNORECASE,
)


class AIError(RuntimeError):
    """Erro controlado na geração de mensagem de commit por IA."""


def _env_key_spec(provider: str) -> tuple[str, tuple[str, ...]]:
    spec = AI_ENV_KEYS.get(provider)
    if not spec:
        return f"GITWATCH_AI_KEY_{provider.upper()}", ()
    return spec


def save_ai_api_key(provider: str, api_key: str) -> None:
    cleaned = api_key.strip()
    env_key, _ = _env_key_spec(provider)
    if not cleaned:
        delete_env_secret(env_key)
        return
    if any(ch.isspace() for ch in cleaned):
        raise AIError("A chave de API não pode conter espaços ou quebras de linha.")
    if not set_env_secret(env_key, cleaned):
        raise AIError("Falha ao gravar a chave de API no arquivo local .env.")


def remove_ai_api_key(provider: str) -> None:
    env_key, fallback = _env_key_spec(provider)
    delete_env_secret(env_key)
    for fb in fallback:
        delete_env_secret(fb)


def get_ai_public_status(ai_cfg: dict[str, Any]) -> dict[str, Any]:
    provider = ai_cfg.get("provider", "gemini")
    env_key, fallback = _env_key_spec(provider)
    key = None if provider == "ollama" else get_env_secret(env_key, fallback)
    return {
        "provider": provider,
        "model": ai_cfg.get("model") or DEFAULT_MODELS.get(provider, "gemini-3.5-flash-lite"),
        "language": ai_cfg.get("language", "pt-BR"),
        "ollama_url": ai_cfg.get("ollama_url", "http://127.0.0.1:11434"),
        "key_configured": bool(key) or provider == "ollama",
        "key_masked": mask_secret(key),
    }


def is_sensitive_file(rel_path: str) -> bool:
    return bool(_SENSITIVE_FILE_PATTERNS.search(rel_path.replace("\\", "/")))


def _build_prompt(repo_name: str, file_summary: list[str], diff_text: str, language: str) -> str:
    lang_hint = "português do Brasil (PT-BR)" if language == "pt-BR" else "inglês (EN)"
    files_str = "\n".join(f"- {f}" for f in file_summary[:40]) or "- (sem lista detalhada)"
    # Trunca diff para economizar tokens e manter velocidade
    safe_diff = diff_text[:10000].strip() or "(arquivo vazio ou sem diferenças textuais)"
    return (
        f"Você é um engenheiro de software experiente. Gere UMA única mensagem de commit curta, clara e objetiva "
        f"no padrão Conventional Commits (ex.: feat:, fix:, chore:, refactor:, docs:, style:) em {lang_hint}.\n"
        f"Regras obrigatórias:\n"
        f"- Responda APENAS com a primeira linha da mensagem (máximo 72 caracteres).\n"
        f"- Sem aspas, sem markdown, sem crases, sem explicações.\n"
        f"Repositório: {repo_name}\n"
        f"Arquivos alterados:\n{files_str}\n\n"
        f"Trecho do diff (arquivos sensíveis foram omitidos automaticamente):\n{safe_diff}\n"
    )


def _clean_commit_output(raw: str) -> str:
    line = (raw or "").strip().splitlines()[0].strip() if (raw or "").strip() else ""
    line = line.strip("`\"' ")
    if len(line) > 120:
        line = line[:117].rstrip() + "..."
    if not line:
        raise AIError("A IA retornou uma mensagem vazia.")
    return line


def _call_gemini_sync(api_key: str, model: str, prompt: str) -> str:
    clean_model = model.removeprefix("models/").strip() or DEFAULT_MODELS["gemini"]
    fallback_models = [clean_model]
    if DEFAULT_MODELS["gemini"] not in fallback_models:
        fallback_models.append(DEFAULT_MODELS["gemini"])

    last_error = ""
    for candidate_model in fallback_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{candidate_model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 120},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:260]
            if exc.code in (401, 403):
                raise AIError("Chave Gemini inválida ou sem permissão.") from exc
            if exc.code == 429:
                raise AIError("Limite gratuito do Gemini atingido temporariamente. Tente em alguns segundos.") from exc
            if exc.code == 404 and candidate_model != fallback_models[-1]:
                last_error = f"Gemini HTTP 404: {detail}"
                continue
            raise AIError(f"Gemini HTTP {exc.code}: {detail}") from exc
        except Exception as exc:
            raise AIError(f"Falha ao conectar ao Gemini: {exc}") from exc

        candidates = data.get("candidates") or []
        if not candidates:
            raise AIError("Gemini não retornou resposta.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        return _clean_commit_output(text)

    raise AIError(last_error or "Nenhum modelo Gemini disponível.")


def _call_openai_compat_sync(url: str, api_key: str, model: str, prompt: str, label: str) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Responda apenas com uma linha de mensagem Conventional Commit."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 100,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "GitWatch-Desktop/0.2",
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise AIError(f"Chave {label} inválida ou sem permissão.") from exc
        if exc.code == 429:
            raise AIError(f"Limite de requisições da {label} atingido temporariamente.") from exc
        detail = exc.read().decode("utf-8", errors="replace")[:260]
        raise AIError(f"{label} HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise AIError(f"Falha ao conectar à {label}: {exc}") from exc

    choices = data.get("choices") or []
    if not choices:
        raise AIError(f"{label} não retornou resposta.")
    text = ((choices[0].get("message") or {}).get("content")) or ""
    return _clean_commit_output(text)


def _validate_ollama_url(raw_url: str) -> str:
    parsed = urlparse((raw_url or "http://127.0.0.1:11434").strip())
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise AIError("Por segurança, a URL do Ollama deve apontar para localhost / 127.0.0.1.")
    return f"{parsed.scheme}://{parsed.netloc}"


def _call_ollama_sync(base_url: str, model: str, prompt: str) -> str:
    safe_base = _validate_ollama_url(base_url)
    payload = {
        "model": model,
        "stream": False,
        "messages": [{"role": "user", "content": prompt}],
        "options": {"temperature": 0.2},
    }
    req = urllib.request.Request(
        f"{safe_base}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise AIError(f"Ollama local indisponível em {safe_base}: {exc}") from exc

    text = ((data.get("message") or {}).get("content")) or ""
    return _clean_commit_output(text)


async def generate_commit_message(
    repo_name: str,
    files: list[dict[str, Any]],
    diff_text: str,
    ai_cfg: dict[str, Any],
) -> str:
    provider = ai_cfg.get("provider", "gemini")
    model = (ai_cfg.get("model") or DEFAULT_MODELS.get(provider, "gemini-2.5-flash")).strip()
    language = ai_cfg.get("language", "pt-BR")

    # Omite nomes/diffs de arquivos potencialmente sensíveis antes de enviar para nuvem
    safe_files: list[str] = []
    omitted_count = 0
    for f in files:
        fpath = f.get("path", "")
        if provider != "ollama" and is_sensitive_file(fpath):
            omitted_count += 1
        else:
            st = "U" if f.get("untracked") else (f.get("status") or "M")
            safe_files.append(f"{st} {fpath}")
    if omitted_count:
        safe_files.append(f"(+{omitted_count} arquivo(s) sensível(is) omitido(s) por segurança)")

    prompt = _build_prompt(repo_name, safe_files, diff_text, language)

    if provider == "ollama":
        return await asyncio.to_thread(
            _call_ollama_sync,
            ai_cfg.get("ollama_url", "http://127.0.0.1:11434"),
            model,
            prompt,
        )

    env_key, fallback = _env_key_spec(provider)
    api_key = get_env_secret(env_key, fallback)
    if not api_key:
        raise AIError(
            f"Nenhuma chave de API configurada para {provider.upper()}. "
            "Abra Configurações → IA / Commit para configurar (o Gemini tem plano grátis)."
        )

    if provider == "gemini":
        return await asyncio.to_thread(_call_gemini_sync, api_key, model, prompt)
    if provider == "groq":
        return await asyncio.to_thread(
            _call_openai_compat_sync,
            "https://api.groq.com/openai/v1/chat/completions",
            api_key,
            model,
            prompt,
            "Groq",
        )
    if provider == "openai":
        return await asyncio.to_thread(
            _call_openai_compat_sync,
            "https://api.openai.com/v1/chat/completions",
            api_key,
            model,
            prompt,
            "OpenAI",
        )
    raise AIError(f"Provedor de IA desconhecido: {provider}")


def _list_gemini_models_sync(api_key: str) -> list[dict[str, str]]:
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
        headers={"x-goog-api-key": api_key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise AIError("Chave Gemini inválida ou sem permissão para listar modelos.") from exc
        raise AIError(f"Gemini HTTP {exc.code} ao listar modelos.") from exc
    except Exception as exc:
        raise AIError(f"Falha ao listar modelos do Gemini: {exc}") from exc

    items: list[dict[str, str]] = []
    skip_terms = ("embedding", "imagen", "veo", "tts", "audio", "aqa", "learnlm")
    for raw in data.get("models") or []:
        methods = raw.get("supportedGenerationMethods") or []
        if "generateContent" not in methods:
            continue
        model_id = str(raw.get("name") or "").removeprefix("models/").strip()
        if not model_id or not model_id.startswith("gemini"):
            continue
        if any(term in model_id.lower() for term in skip_terms):
            continue
        display = str(raw.get("displayName") or model_id).strip()
        label = model_id if display.lower() == model_id.lower() else f"{model_id} — {display}"
        items.append({"id": model_id, "label": label})

    # Prioriza modelos mais recentes/flash no topo
    items.sort(key=lambda m: (0 if "flash" in m["id"] else 1, m["id"]), reverse=False)
    return items


def _list_openai_compat_models_sync(url: str, api_key: str, label: str, is_openai: bool = False) -> list[dict[str, str]]:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "GitWatch-Desktop/0.2",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise AIError(f"Chave {label} inválida ou sem permissão para listar modelos.") from exc
        raise AIError(f"{label} HTTP {exc.code} ao listar modelos.") from exc
    except Exception as exc:
        raise AIError(f"Falha ao listar modelos da {label}: {exc}") from exc

    skip_terms = ("whisper", "tts", "audio", "realtime", "transcribe", "embedding", "image", "moderation", "guard", "orpheus", "dall-e", "sora")
    items: list[dict[str, str]] = []
    for raw in data.get("data") or []:
        model_id = str(raw.get("id") or "").strip()
        low = model_id.lower()
        if not model_id or any(term in low for term in skip_terms):
            continue
        if is_openai and not low.startswith(("gpt-", "o1", "o3", "o4", "chatgpt-")):
            continue
        items.append({"id": model_id, "label": model_id})

    items.sort(key=lambda m: m["id"])
    return items


def _list_ollama_models_sync(base_url: str) -> list[dict[str, str]]:
    safe_base = _validate_ollama_url(base_url)
    req = urllib.request.Request(f"{safe_base}/api/tags", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise AIError(f"Ollama local indisponível em {safe_base}: {exc}") from exc

    items: list[dict[str, str]] = []
    for raw in data.get("models") or []:
        model_id = str(raw.get("name") or "").strip()
        if model_id:
            items.append({"id": model_id, "label": model_id})
    items.sort(key=lambda m: m["id"])
    return items


async def list_available_models(
    provider: str,
    ai_cfg: dict[str, Any],
    override_api_key: str | None = None,
    override_ollama_url: str | None = None,
) -> dict[str, Any]:
    """
    Consulta dinamicamente os modelos disponíveis no provedor selecionado.
    Se ainda não houver chave salva/digitada (ou se a rede falhar), devolve sugestões seguras.
    """
    suggested = list(SUGGESTED_MODELS.get(provider, []))
    if provider == "ollama":
        url = (override_ollama_url or ai_cfg.get("ollama_url") or "http://127.0.0.1:11434").strip()
        try:
            models = await asyncio.to_thread(_list_ollama_models_sync, url)
            if models:
                return {"provider": provider, "source": "live", "models": models, "notice": None}
            return {
                "provider": provider,
                "source": "suggested",
                "models": suggested,
                "notice": "Nenhum modelo baixado no Ollama ainda. Exibindo sugestões.",
            }
        except AIError as exc:
            return {"provider": provider, "source": "suggested", "models": suggested, "notice": str(exc)}

    env_key, fallback = _env_key_spec(provider)
    api_key = (override_api_key or "").strip() or get_env_secret(env_key, fallback)
    if not api_key:
        return {
            "provider": provider,
            "source": "suggested",
            "models": suggested,
            "notice": "Cole sua chave de API e clique em atualizar para carregar os modelos reais da sua conta.",
        }

    try:
        if provider == "gemini":
            models = await asyncio.to_thread(_list_gemini_models_sync, api_key)
        elif provider == "groq":
            models = await asyncio.to_thread(
                _list_openai_compat_models_sync,
                "https://api.groq.com/openai/v1/models",
                api_key,
                "Groq",
                False,
            )
        elif provider == "openai":
            models = await asyncio.to_thread(
                _list_openai_compat_models_sync,
                "https://api.openai.com/v1/models",
                api_key,
                "OpenAI",
                True,
            )
        else:
            raise AIError(f"Provedor de IA desconhecido: {provider}")

        if not models:
            return {
                "provider": provider,
                "source": "suggested",
                "models": suggested,
                "notice": "Nenhum modelo compatível retornado pela API. Exibindo sugestões.",
            }
        return {"provider": provider, "source": "live", "models": models, "notice": None}
    except AIError as exc:
        return {"provider": provider, "source": "suggested", "models": suggested, "notice": str(exc)}

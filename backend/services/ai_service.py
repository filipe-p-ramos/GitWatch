from __future__ import annotations

import asyncio
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from backend.core.vault import delete_secret, get_secret, mask_secret, set_secret

AI_KEY_PREFIX = "ai_key_"

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
    "ollama": "llama3.2",
}

_SENSITIVE_FILE_PATTERNS = re.compile(
    r"(^|/)(\.env(\..+)?|.*\.(pem|key|pfx|p12|crt)|id_rsa.*|id_ed25519.*|.*credentials.*|.*secret.*)$",
    re.IGNORECASE,
)


class AIError(RuntimeError):
    """Erro controlado na geração de mensagem de commit por IA."""


def save_ai_api_key(provider: str, api_key: str) -> None:
    cleaned = api_key.strip()
    if not cleaned:
        delete_secret(f"{AI_KEY_PREFIX}{provider}")
        return
    if any(ch.isspace() for ch in cleaned):
        raise AIError("A chave de API não pode conter espaços ou quebras de linha.")
    if not set_secret(f"{AI_KEY_PREFIX}{provider}", cleaned, username=provider):
        raise AIError("Falha ao salvar a chave no Gerenciador de Credenciais do Windows.")


def remove_ai_api_key(provider: str) -> None:
    delete_secret(f"{AI_KEY_PREFIX}{provider}")


def get_ai_public_status(ai_cfg: dict[str, Any]) -> dict[str, Any]:
    provider = ai_cfg.get("provider", "gemini")
    key = get_secret(f"{AI_KEY_PREFIX}{provider}")
    return {
        "provider": provider,
        "model": ai_cfg.get("model") or DEFAULT_MODELS.get(provider, "gemini-2.5-flash"),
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

    api_key = get_secret(f"{AI_KEY_PREFIX}{provider}")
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

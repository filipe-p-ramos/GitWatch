from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from backend.core.vault import get_secret

# Evita que janelas pretas do CMD pisquem ao executar git no Windows.
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Garante que o git não trave aguardando input interativo de senha no terminal invisível
# e NUNCA reaproveite silenciosamente credenciais do Git Credential Manager do sistema.
_GIT_BASE_ENV = {
    **os.environ,
    "GIT_TERMINAL_PROMPT": "0",
    "GCM_INTERACTIVE": "never",
    "LC_ALL": "C.UTF-8",
}


def _build_git_env(use_auth: bool = False) -> dict[str, str]:
    """
    Injeta o token GitHub da sessão ativa exclusivamente via variáveis GIT_CONFIG_* em memória
    e desabilita credential.helper para impedir uso de credenciais presas no sistema.
    """
    env = dict(_GIT_BASE_ENV)
    if use_auth:
        token = get_secret("github_token")
        if not token:
            raise GitError("Sessão GitHub não autenticada. Faça login para acessar repositórios remotos.")
        basic = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        env["GIT_CONFIG_COUNT"] = "2"
        env["GIT_CONFIG_KEY_0"] = "credential.helper"
        env["GIT_CONFIG_VALUE_0"] = ""
        env["GIT_CONFIG_KEY_1"] = "http.https://github.com/.extraheader"
        env["GIT_CONFIG_VALUE_1"] = f"AUTHORIZATION: basic {basic}"
    return env

_repo_locks: dict[str, asyncio.Lock] = {}

REPO_PALETTE = [
    "#3794ff",  # Azul Antigravity/VS Code
    "#2ec4b6",  # Teal
    "#f59e0b",  # Âmbar
    "#a855f7",  # Roxo
    "#ec4899",  # Rosa
    "#22c55e",  # Verde
    "#f97316",  # Laranja
    "#38bdf8",  # Ciano
]


def make_repo_id(path: Path) -> str:
    digest = hashlib.sha256(str(path.resolve()).lower().encode("utf-8")).hexdigest()
    return digest[:16]


def pick_repo_color(repo_id: str) -> str:
    idx = int(repo_id[:4], 16) % len(REPO_PALETTE)
    return REPO_PALETTE[idx]


def _get_repo_lock(repo_key: str) -> asyncio.Lock:
    if repo_key not in _repo_locks:
        _repo_locks[repo_key] = asyncio.Lock()
    return _repo_locks[repo_key]


class GitError(RuntimeError):
    """Erro operacional controlado ao executar comando git."""


async def run_git(
    repo_path: Path,
    args: list[str],
    timeout: float = 45.0,
    use_auth: bool = False,
) -> tuple[int, str, str]:
    """
    Executa git de forma assíncrona e parametrizada (sem shell=True).
    Previne completamente Command Injection.
    """
    cmd = ["git", "-c", "core.quotepath=false", *args]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(repo_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_build_git_env(use_auth=use_auth),
        creationflags=CREATE_NO_WINDOW,
    )
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(),
            timeout=timeout,
        )
    except asyncio.TimeoutError as exc:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        raise GitError(f"Tempo esgotado ({int(timeout)}s) ao executar git {args[0]}.") from exc

    stdout = stdout_bytes.decode("utf-8", errors="replace")
    stderr = stderr_bytes.decode("utf-8", errors="replace")
    return proc.returncode or 0, stdout, stderr


def _validate_repo_relative_path(repo_path: Path, rel_path: str) -> str:
    """Previne Path Traversal e Argument Injection em comandos git add/reset/diff."""
    cleaned = rel_path.replace("\\", "/").strip()
    if not cleaned or cleaned.startswith("/") or "\x00" in cleaned:
        raise GitError(f"Caminho relativo inválido: {rel_path}")
    resolved_root = repo_path.resolve()
    target = (resolved_root / cleaned).resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError as exc:
        raise GitError("Acesso bloqueado fora do diretório do repositório.") from exc
    return cleaned


def _parse_porcelain_v2(output: str) -> dict[str, Any]:
    branch = "HEAD"
    upstream: str | None = None
    ahead = 0
    behind = 0
    head_oid = ""
    staged = 0
    unstaged = 0
    untracked = 0
    conflicted = 0
    files: list[dict[str, Any]] = []

    for line in output.splitlines():
        if line.startswith("# branch.oid "):
            val = line[len("# branch.oid ") :].strip()
            head_oid = "" if val == "(initial)" else val
        elif line.startswith("# branch.head "):
            val = line[len("# branch.head ") :].strip()
            branch = "detached" if val == "(detached)" else val
        elif line.startswith("# branch.upstream "):
            upstream = line[len("# branch.upstream ") :].strip()
        elif line.startswith("# branch.ab "):
            parts = line[len("# branch.ab ") :].strip().split()
            if len(parts) == 2:
                try:
                    ahead = abs(int(parts[0]))
                    behind = abs(int(parts[1]))
                except ValueError:
                    pass
        elif line.startswith("1 ") or line.startswith("2 "):
            parts = line.split(" ", 8 if line.startswith("1 ") else 9)
            xy = parts[1]
            path = parts[-1]
            if line.startswith("2 ") and "\t" in path:
                path = path.split("\t", 1)[0]
            x, y = xy[0], xy[1]
            is_staged = x != "."
            is_unstaged = y != "."
            if is_staged:
                staged += 1
            if is_unstaged:
                unstaged += 1
            files.append(
                {
                    "path": path,
                    "status": xy,
                    "staged": is_staged,
                    "unstaged": is_unstaged,
                    "untracked": False,
                    "conflicted": False,
                }
            )
        elif line.startswith("u "):
            parts = line.split(" ", 10)
            path = parts[-1]
            conflicted += 1
            files.append(
                {
                    "path": path,
                    "status": "UU",
                    "staged": False,
                    "unstaged": True,
                    "untracked": False,
                    "conflicted": True,
                }
            )
        elif line.startswith("? "):
            path = line[2:]
            untracked += 1
            files.append(
                {
                    "path": path,
                    "status": "??",
                    "staged": False,
                    "unstaged": True,
                    "untracked": True,
                    "conflicted": False,
                }
            )

    return {
        "branch": branch,
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "head_oid": head_oid,
        "staged_count": staged,
        "unstaged_count": unstaged,
        "untracked_count": untracked,
        "conflicted_count": conflicted,
        "dirty_count": len(files),
        "files": files,
    }


async def get_remote_url(repo_path: Path) -> str | None:
    code, out, _ = await run_git(repo_path, ["config", "--get", "remote.origin.url"], timeout=10)
    if code == 0 and out.strip():
        return out.strip()
    return None


async def get_repo_status(repo_id: str, repo_path: Path, root_folder: str) -> dict[str, Any]:
    """Coleta status completo do repositório (branch, ahead/behind, arquivos pendentes)."""
    code, out, err = await run_git(
        repo_path,
        ["status", "--porcelain=v2", "--branch", "-uall"],
        timeout=20,
    )
    if code != 0:
        raise GitError(err.strip() or "Falha ao ler status do repositório.")

    parsed = _parse_porcelain_v2(out)
    remote_url = await get_remote_url(repo_path)

    # Último commit local para resumo rápido no card
    last_commit = None
    c_code, c_out, _ = await run_git(
        repo_path,
        ["log", "-1", "--format=%H%x1f%h%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%D"],
        timeout=10,
    )
    if c_code == 0 and c_out.strip():
        parts = c_out.strip().split("\x1f")
        if len(parts) >= 6:
            last_commit = {
                "hash": parts[0],
                "short_hash": parts[1],
                "author": parts[2],
                "email": parts[3],
                "date": parts[4],
                "subject": parts[5],
                "refs": parts[6] if len(parts) > 6 else "",
            }

    return {
        "id": repo_id,
        "name": repo_path.name,
        "path": str(repo_path),
        "root_folder": root_folder,
        "color": pick_repo_color(repo_id),
        "remote_url": remote_url,
        "is_github": bool(remote_url and "github.com" in remote_url.lower()),
        "last_commit": last_commit,
        "error": None,
        **parsed,
    }


async def get_repo_commits(
    repo_id: str,
    repo_name: str,
    repo_path: Path,
    limit: int = 30,
    include_remote: bool = True,
) -> list[dict[str, Any]]:
    """Lista commits recentes (incluindo commits novos no remoto ainda não baixados)."""
    safe_limit = max(1, min(limit, 100))
    args = [
        "log",
        f"-n{safe_limit}",
        "--date-order",
        "--format=%H%x1f%h%x1f%P%x1f%an%x1f%aI%x1f%s%x1f%D",
    ]
    if include_remote:
        # Mostra HEAD atual e upstream (se existir) para enxergar pushes remotos na timeline
        args.insert(1, "--branches")
        args.insert(2, "--remotes")

    code, out, _ = await run_git(repo_path, args, timeout=20)
    if code != 0:
        return []

    # Descobre quais commits ainda estão apenas no remoto (não baixados no HEAD local)
    incoming_hashes: set[str] = set()
    outgoing_hashes: set[str] = set()
    in_code, in_out, _ = await run_git(repo_path, ["rev-list", "HEAD..@{u}"], timeout=10)
    if in_code == 0:
        incoming_hashes = {h.strip() for h in in_out.splitlines() if h.strip()}
    out_code, out_out, _ = await run_git(repo_path, ["rev-list", "@{u}..HEAD"], timeout=10)
    if out_code == 0:
        outgoing_hashes = {h.strip() for h in out_out.splitlines() if h.strip()}

    commits: list[dict[str, Any]] = []
    color = pick_repo_color(repo_id)
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\x1f")
        if len(parts) < 6:
            continue
        full_hash = parts[0]
        state = "synced"
        if full_hash in incoming_hashes:
            state = "incoming"
        elif full_hash in outgoing_hashes:
            state = "outgoing"
        refs_raw = parts[6].strip() if len(parts) > 6 else ""
        refs = [r.strip() for r in refs_raw.split(",") if r.strip()] if refs_raw else []
        commits.append(
            {
                "repo_id": repo_id,
                "repo_name": repo_name,
                "repo_color": color,
                "hash": full_hash,
                "short_hash": parts[1],
                "parents": parts[2].split() if parts[2].strip() else [],
                "author": parts[3],
                "date": parts[4],
                "subject": parts[5],
                "refs": refs,
                "state": state,
            }
        )
    return commits


async def get_incoming_commits(repo_path: Path, limit: int = 10) -> list[dict[str, str]]:
    """Retorna commits no remoto (upstream) ainda não presentes no HEAD local."""
    code, out, _ = await run_git(
        repo_path,
        [
            "log",
            "HEAD..@{u}",
            f"-n{max(1, min(limit, 30))}",
            "--format=%H%x1f%h%x1f%an%x1f%aI%x1f%s",
        ],
        timeout=15,
    )
    if code != 0 or not out.strip():
        return []
    items: list[dict[str, str]] = []
    for line in out.splitlines():
        parts = line.split("\x1f")
        if len(parts) >= 5:
            items.append(
                {
                    "hash": parts[0],
                    "short_hash": parts[1],
                    "author": parts[2],
                    "date": parts[3],
                    "subject": parts[4],
                }
            )
    return items


async def get_file_diff(repo_path: Path, file_path: str | None = None, staged: bool = False) -> str:
    """Retorna diff textual seguro de um arquivo ou de todo o repositório."""
    args = ["diff"]
    if staged:
        args.append("--cached")
    args.extend(["--no-color", "--unified=3"])
    if file_path:
        safe_path = _validate_repo_relative_path(repo_path, file_path)
        args.extend(["--", safe_path])
        code, out, _ = await run_git(repo_path, args, timeout=20)
        if code == 0 and not out.strip() and not staged:
            # Se for arquivo untracked, mostra o conteúdo como adição simulada (com limite de tamanho)
            full_target = (repo_path.resolve() / safe_path).resolve()
            if full_target.is_file() and full_target.stat().st_size <= 200_000:
                try:
                    content = full_target.read_text(encoding="utf-8", errors="replace")
                    lines = content.splitlines()[:400]
                    header = f"diff --git a/{safe_path} b/{safe_path}\nnew file (untracked)\n--- /dev/null\n+++ b/{safe_path}\n@@ -0,0 +1,{len(lines)} @@\n"
                    return header + "\n".join(f"+{ln}" for ln in lines)
                except OSError:
                    pass
        return out
    code, out, err = await run_git(repo_path, args, timeout=20)
    if code != 0:
        raise GitError(err.strip() or "Falha ao obter diff.")
    return out


async def fetch_repo(repo_id: str, repo_path: Path) -> str:
    lock = _get_repo_lock(repo_id)
    async with lock:
        code, out, err = await run_git(repo_path, ["fetch", "--prune", "--quiet"], timeout=60, use_auth=True)
        if code != 0:
            raise GitError(err.strip() or "Falha no git fetch.")
        return (out or err).strip() or "Fetch concluído."


async def pull_repo(repo_id: str, repo_path: Path) -> str:
    lock = _get_repo_lock(repo_id)
    async with lock:
        code, out, err = await run_git(repo_path, ["pull", "--ff-only"], timeout=90, use_auth=True)
        if code != 0:
            raise GitError(err.strip() or "Falha no git pull (verifique conflitos ou alterações locais).")
        return (out or err).strip() or "Pull concluído."


async def push_repo(repo_id: str, repo_path: Path) -> str:
    lock = _get_repo_lock(repo_id)
    async with lock:
        code, out, err = await run_git(repo_path, ["push"], timeout=90, use_auth=True)
        if code != 0:
            # Tenta configurar upstream automaticamente se for branch nova
            b_code, b_out, _ = await run_git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"], timeout=10)
            branch = b_out.strip() if b_code == 0 else ""
            if branch and branch != "HEAD" and "no upstream branch" in err.lower():
                code2, out2, err2 = await run_git(repo_path, ["push", "-u", "origin", branch], timeout=90, use_auth=True)
                if code2 == 0:
                    return (out2 or err2).strip() or f"Push concluído (upstream origin/{branch})."
                raise GitError(err2.strip() or "Falha no git push.")
            raise GitError(err.strip() or "Falha no git push.")
        return (out or err).strip() or "Push concluído."


async def stage_files(repo_id: str, repo_path: Path, paths: list[str], stage_all: bool = False) -> None:
    lock = _get_repo_lock(repo_id)
    async with lock:
        if stage_all:
            code, _, err = await run_git(repo_path, ["add", "-A"], timeout=30)
        else:
            if not paths:
                return
            safe_paths = [_validate_repo_relative_path(repo_path, p) for p in paths]
            code, _, err = await run_git(repo_path, ["add", "--", *safe_paths], timeout=30)
        if code != 0:
            raise GitError(err.strip() or "Falha ao adicionar arquivos ao stage.")


async def unstage_files(repo_id: str, repo_path: Path, paths: list[str], unstage_all: bool = False) -> None:
    lock = _get_repo_lock(repo_id)
    async with lock:
        if unstage_all:
            code, _, err = await run_git(repo_path, ["reset", "HEAD", "--"], timeout=30)
        else:
            if not paths:
                return
            safe_paths = [_validate_repo_relative_path(repo_path, p) for p in paths]
            code, _, err = await run_git(repo_path, ["reset", "HEAD", "--", *safe_paths], timeout=30)
        if code != 0:
            raise GitError(err.strip() or "Falha ao remover arquivos do stage.")


async def commit_repo(
    repo_id: str,
    repo_path: Path,
    message: str,
    stage_all: bool = True,
    push_after: bool = False,
) -> dict[str, str]:
    lock = _get_repo_lock(repo_id)
    async with lock:
        if stage_all:
            s_code, _, s_err = await run_git(repo_path, ["add", "-A"], timeout=30)
            if s_code != 0:
                raise GitError(s_err.strip() or "Falha ao preparar arquivos para commit.")

        c_code, c_out, c_err = await run_git(repo_path, ["commit", "-m", message], timeout=45)
        if c_code != 0:
            combined = (c_err + "\n" + c_out).strip()
            raise GitError(combined or "Nada para commitar ou falha ao criar commit.")

        result = {"commit": c_out.strip() or "Commit realizado com sucesso."}
        if push_after:
            p_code, p_out, p_err = await run_git(repo_path, ["push"], timeout=90, use_auth=True)
            if p_code != 0:
                raise GitError(f"Commit criado, mas push falhou: {p_err.strip() or p_out.strip()}")
            result["push"] = (p_out or p_err).strip() or "Push concluído."
        return result


def discover_git_repos(root_folder: Path, max_depth: int = 2) -> list[Path]:
    """
    Descobre pastas que contêm .git dentro de root_folder até max_depth níveis.
    Ignora pastas pesadas (node_modules, .venv, dist, build, __pycache__).
    """
    skip_dirs = {
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        "dist",
        "build",
        ".git",
        ".next",
        "target",
        ".gradle",
        "AppData",
    }
    found: list[Path] = []
    seen: set[Path] = set()

    def _walk(current: Path, depth: int) -> None:
        try:
            git_marker = current / ".git"
            if git_marker.exists():
                resolved = current.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
                return  # Não entra dentro de submódulos/aninhados por padrão
            if depth >= max_depth:
                return
            for child in sorted(current.iterdir(), key=lambda p: p.name.lower()):
                if not child.is_dir():
                    continue
                if child.name in skip_dirs or child.name.startswith("."):
                    continue
                _walk(child, depth + 1)
        except OSError:
            return

    _walk(root_folder.resolve(), 0)
    return found


_GH_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_github_clone_url(raw_url: str) -> tuple[str, str, str]:
    """
    Valida estritamente URLs HTTPS de repositório do GitHub (owner/repo).
    Previne Argument Injection, SSRF e esquemas inseguros (file://, ext::).
    Retorna (clone_url_normalizada, owner, repo_name).
    """
    cleaned = (raw_url or "").strip()
    if not cleaned or any(ch.isspace() for ch in cleaned) or cleaned.startswith("-"):
        raise GitError("URL de repositório inválida.")
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != "github.com":
        raise GitError("Informe uma URL HTTPS válida do GitHub (ex: https://github.com/usuario/projeto.git).")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise GitError("A URL do repositório não deve conter credenciais, query ou fragmentos.")
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) != 2:
        raise GitError("A URL deve apontar exatamente para um repositório (github.com/usuario/projeto).")
    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo or owner in {".", ".."} or repo in {".", ".."}:
        raise GitError("Nome de usuário ou repositório inválido na URL.")
    if not _GH_SEGMENT_RE.match(owner) or not _GH_SEGMENT_RE.match(repo):
        raise GitError("Caracteres não permitidos no endereço do repositório.")
    normalized_url = f"https://github.com/{owner}/{repo}.git"
    return normalized_url, owner, repo


def parse_github_slug(raw_url: str | None) -> tuple[str, str] | None:
    """
    Extrai (owner, repo) de uma URL remota GitHub (HTTPS ou SSH).
    Retorna None caso não seja um repositório GitHub válido.
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("git@github.com:"):
        tail = cleaned[len("git@github.com:") :].strip("/")
        parts = [p for p in tail.split("/") if p]
        if len(parts) != 2:
            return None
        owner, repo = parts[0], parts[1]
        if repo.endswith(".git"):
            repo = repo[:-4]
        if not owner or not repo or owner in {".", ".."} or repo in {".", ".."}:
            return None
        if not _GH_SEGMENT_RE.match(owner) or not _GH_SEGMENT_RE.match(repo):
            return None
        return owner, repo
    try:
        _, owner, repo = validate_github_clone_url(cleaned)
        return owner, repo
    except GitError:
        return None


async def clone_github_repo(
    raw_url: str,
    destination_dir: Path,
    folder_name: str | None = None,
    timeout: float = 180.0,
) -> dict[str, str]:
    """
    Clona um repositório GitHub com autenticação em memória via GIT_CONFIG_*
    (sem gravar token em .git/config ou URL) e proteção contra Path/Argument Injection.
    """
    clone_url, owner, repo_name = validate_github_clone_url(raw_url)
    dest_resolved = destination_dir.expanduser().resolve()
    if not dest_resolved.exists() or not dest_resolved.is_dir():
        raise GitError("A pasta de destino não existe ou não é um diretório válido.")

    safe_name = (folder_name or repo_name).strip()
    if not safe_name or safe_name in {".", ".."} or not _GH_SEGMENT_RE.match(safe_name):
        raise GitError("Nome de pasta de destino inválido. Use apenas letras, números, '-', '_' ou '.'.")

    target_dir = (dest_resolved / safe_name).resolve()
    try:
        target_dir.relative_to(dest_resolved)
    except ValueError as exc:
        raise GitError("Destino inválido fora da pasta selecionada.") from exc

    if target_dir.exists():
        raise GitError(f"Já existe uma pasta ou arquivo chamado '{safe_name}' neste destino.")

    lock = _get_repo_lock(f"clone:{str(target_dir).lower()}")
    async with lock:
        # Usa '--' antes dos argumentos posicionais para impedir Argument Injection
        code, out, err = await run_git(
            dest_resolved,
            ["clone", "--", clone_url, str(target_dir)],
            timeout=timeout,
            use_auth=True,
        )
        if code != 0:
            raise GitError((err or out).strip() or "Falha ao clonar repositório do GitHub.")

    return {
        "full_name": f"{owner}/{repo_name}",
        "name": repo_name,
        "clone_url": clone_url,
        "path": str(target_dir),
        "parent_dir": str(dest_resolved),
    }

import React, { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Check,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  FolderOpen,
  GitPullRequest,
  RefreshCw,
  Sparkles,
  Upload,
} from "lucide-react";
import { formatRelativeTime } from "../lib/api.js";

function shortStatusLetter(file) {
  if (file.untracked) return "U";
  if (file.conflicted) return "!";
  const s = file.status || "M";
  if (s.includes("D")) return "D";
  if (s.includes("A")) return "A";
  if (s.includes("R")) return "R";
  return "M";
}

export default function RepoCard({
  repo,
  expanded,
  focused,
  busyAction,
  onToggleExpand,
  onFetch,
  onPull,
  onPush,
  onCommit,
  onGenerateCommit,
  onOpenDiff,
  onToggleStage,
  onOpenFolder,
  onOpenRemote,
  onOpenPrDrawer,
  onOpenPrMenu,
}) {
  const [message, setMessage] = useState("");
  const textareaRef = useRef(null);
  const isBusy = Boolean(busyAction);
  const openPrs = repo.open_prs || [];

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    if (!message) {
      el.style.height = "28px";
      return;
    }
    el.style.height = "auto";
    el.style.height = `${Math.max(48, Math.min(112, el.scrollHeight))}px`;
  }, [message, expanded]);

  const handleCommit = async (pushAfter) => {
    const trimmed = message.trim();
    if (!trimmed || isBusy) return;
    const ok = await onCommit(repo.id, trimmed, pushAfter);
    if (ok) {
      setMessage("");
    }
  };

  const handleGenerate = async () => {
    if (isBusy || repo.dirty_count === 0) return;
    const generated = await onGenerateCommit(repo.id);
    if (generated) {
      setMessage(generated);
    }
  };

  const handleKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      handleCommit(e.shiftKey);
    }
  };

  const stopAnd = (fn) => (e) => {
    e.stopPropagation();
    fn();
  };

  return (
    <div className={`repo-card ${focused ? "focused" : ""}`}>
      <div className="repo-row" onClick={onToggleExpand}>
        {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        <span className="repo-dot" style={{ background: repo.color }} />
        <span className="repo-name" title={repo.path}>
          {repo.name}
        </span>
        <span className="repo-branch" title={repo.branch}>
          {repo.branch}
        </span>

        <div className="repo-badges">
          {openPrs.length > 0 && (
            <button
              type="button"
              className="mini-badge pr"
              title={`${openPrs.length} Pull Request(s) aberto(s) — clique para ver · botão direito para ações`}
              onClick={stopAnd(() => {
                if (openPrs.length === 1 && onOpenPrDrawer) {
                  onOpenPrDrawer(repo.id, repo.name, openPrs[0]);
                } else {
                  onToggleExpand();
                }
              })}
              onContextMenu={(e) => {
                e.preventDefault();
                e.stopPropagation();
                onOpenPrMenu?.(e, repo.id, repo.name, openPrs[0]);
              }}
            >
              <GitPullRequest size={10} />
              {openPrs.length}
            </button>
          )}
          {repo.behind > 0 && (
            <button
              className="mini-badge behind"
              title={`${repo.behind} commit(s) novo(s) no GitHub — clique para Pull`}
              onClick={stopAnd(() => onPull(repo.id))}
              disabled={isBusy}
            >
              <ArrowDown size={10} />
              {repo.behind}
            </button>
          )}
          {repo.ahead > 0 && (
            <button
              className="mini-badge ahead"
              title={`${repo.ahead} commit(s) para enviar — clique para Push`}
              onClick={stopAnd(() => onPush(repo.id))}
              disabled={isBusy}
            >
              <ArrowUp size={10} />
              {repo.ahead}
            </button>
          )}
          {repo.dirty_count > 0 && (
            <span
              className="mini-badge dirty"
              title={`${repo.dirty_count} arquivo(s) alterado(s) localmente`}
            >
              ●{repo.dirty_count}
            </span>
          )}
          {repo.behind === 0 && repo.ahead === 0 && repo.dirty_count === 0 && !repo.error && (
            <span className="mini-badge ok" title="Sincronizado com o remoto">
              <Check size={12} />
            </span>
          )}
        </div>

        <div className="repo-actions">
          <button
            type="button"
            className="icon-btn"
            title="Abrir pasta no Explorer"
            onClick={stopAnd(() => onOpenFolder(repo.id))}
          >
            <FolderOpen size={12} />
          </button>
          {repo.remote_url && (
            <button
              type="button"
              className="icon-btn"
              title="Abrir no GitHub"
              onClick={stopAnd(() => onOpenRemote(repo.id))}
            >
              <ExternalLink size={12} />
            </button>
          )}
          <span className="repo-actions-divider" />
          <button
            type="button"
            className="icon-btn"
            title="Fetch deste projeto"
            onClick={stopAnd(() => onFetch(repo.id))}
            disabled={isBusy}
          >
            <RefreshCw size={12} className={busyAction === "fetch" ? "spin" : ""} />
          </button>
          <button
            type="button"
            className="icon-btn"
            title="Pull (baixar atualizações)"
            onClick={stopAnd(() => onPull(repo.id))}
            disabled={isBusy}
          >
            <ArrowDown size={12} />
          </button>
          <button
            type="button"
            className="icon-btn"
            title="Push (enviar commits locais)"
            onClick={stopAnd(() => onPush(repo.id))}
            disabled={isBusy}
          >
            <ArrowUp size={12} />
          </button>
        </div>
      </div>

      {expanded && (
        <div className="repo-body">
          {repo.error && <div className="repo-error">{repo.error}</div>}

          {openPrs.length > 0 && (
            <div className="pr-list-box">
              <div className="pr-list-header">
                <GitPullRequest size={11} />
                <span>Pull Requests abertos ({openPrs.length})</span>
                <span className="pr-list-hint">Botão direito para Merge</span>
              </div>
              {openPrs.map((pr) => (
                <div
                  key={pr.number}
                  className="pr-item"
                  onClick={() => onOpenPrDrawer?.(repo.id, repo.name, pr)}
                  onContextMenu={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    onOpenPrMenu?.(e, repo.id, repo.name, pr);
                  }}
                  title={`PR #${pr.number} · @${pr.user_login}\n${pr.head_ref} → ${pr.base_ref}\nClique para detalhes · Botão direito para Merge / ações`}
                >
                  <span className="pr-item-num">#{pr.number}</span>
                  <span className="pr-item-title">{pr.title}</span>
                  <span className="pr-item-author">@{pr.user_login}</span>
                  {pr.draft && <span className="pr-draft-chip">Draft</span>}
                </div>
              ))}
            </div>
          )}

          <div className="commit-input-wrap">
            <textarea
              ref={textareaRef}
              className={`commit-input ${message ? "has-text" : ""}`}
              rows={message ? 2 : 1}
              placeholder="Mensagem (Ctrl+Enter)"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={handleKeyDown}
            />
            <button
              className="ai-gen-btn"
              onClick={handleGenerate}
              disabled={repo.dirty_count === 0 || isBusy}
              title="Gerar mensagem de commit automaticamente com IA"
            >
              <Sparkles size={11} className={busyAction === "ai" ? "spin" : ""} />
              {busyAction === "ai" ? "..." : "Generate"}
            </button>
          </div>

          <div className="commit-row">
            <button
              className="commit-btn"
              disabled={!message.trim() || repo.dirty_count === 0 || isBusy}
              onClick={() => handleCommit(false)}
              title="Stage automático + Commit"
            >
              <Check size={13} />
              Commit{repo.dirty_count > 0 ? ` (${repo.dirty_count})` : ""}
            </button>
            <button
              className="commit-btn push-too"
              disabled={!message.trim() || repo.dirty_count === 0 || isBusy}
              onClick={() => handleCommit(true)}
              title="Commit e já faz Push para o GitHub"
            >
              <Upload size={12} />
              & Push
            </button>
          </div>

          {repo.files && repo.files.length > 0 && (
            <div className="file-list">
              {repo.files.map((file) => {
                const letter = shortStatusLetter(file);
                return (
                  <div
                    key={`${file.path}-${file.status}`}
                    className="file-item"
                    onClick={() => onOpenDiff(repo.id, repo.name, file.path, false)}
                    title={`Clique para ver diff: ${file.path}`}
                  >
                    <input
                      type="checkbox"
                      checked={file.staged}
                      onClick={(e) => e.stopPropagation()}
                      onChange={() => onToggleStage(repo.id, file)}
                      title={file.staged ? "No stage (clique para tirar)" : "Fora do stage (clique para adicionar)"}
                    />
                    <span className={`file-status ${letter}`}>{letter}</span>
                    <span className="file-path">{file.path}</span>
                  </div>
                );
              })}
            </div>
          )}

          <div className="repo-meta-line">
            <span
              style={{
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
                flex: 1,
              }}
              title={repo.last_commit?.subject || ""}
            >
              {repo.last_commit
                ? `${repo.last_commit.short_hash} · ${repo.last_commit.author} · ${formatRelativeTime(repo.last_commit.date)}`
                : "Sem commits"}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}

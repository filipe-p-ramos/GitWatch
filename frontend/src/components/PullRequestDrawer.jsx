import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  GitBranch,
  GitMerge,
  GitPullRequest,
  RefreshCw,
  X,
  XCircle,
} from "lucide-react";
import { apiRequest, formatRelativeTime } from "../lib/api.js";

function mergeabilityInfo(detail) {
  if (!detail) return null;
  if (detail.draft) {
    return { kind: "warn", label: "Rascunho (Draft) — ainda não pronto para merge" };
  }
  const state = detail.mergeable_state || "unknown";
  if (detail.mergeable === false || state === "dirty") {
    return { kind: "danger", label: "Conflitos detectados — resolva antes do merge" };
  }
  if (state === "blocked") {
    return { kind: "warn", label: "Bloqueado por regras de proteção da branch" };
  }
  if (state === "behind") {
    return { kind: "warn", label: "Branch atrás da base — você pode atualizar antes do merge" };
  }
  if (detail.mergeable === true || state === "clean" || state === "unstable" || state === "has_hooks") {
    return { kind: "ok", label: "Pronto para merge na branch base" };
  }
  return { kind: "muted", label: "Verificando compatibilidade no GitHub..." };
}

export default function PullRequestDrawer({
  drawerState,
  busy,
  onClose,
  onMerge,
  onUpdateBranch,
  onOpenExternal,
  onClosePr,
}) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [method, setMethod] = useState("merge");
  const [syncLocal, setSyncLocal] = useState(true);
  const [commitTitle, setCommitTitle] = useState("");
  const [confirmClose, setConfirmClose] = useState(false);

  const repoId = drawerState?.repoId;
  const repoName = drawerState?.repoName;
  const basePr = drawerState?.pr;

  const loadDetail = async () => {
    if (!repoId || !basePr?.number) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest(`/api/repos/${repoId}/prs/${basePr.number}`);
      setDetail(res.pr || null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!drawerState) {
      setDetail(null);
      setError(null);
      setCommitTitle("");
      setConfirmClose(false);
      return;
    }
    setDetail(basePr || null);
    setMethod("merge");
    setSyncLocal(true);
    setCommitTitle("");
    setConfirmClose(false);
    loadDetail();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [repoId, basePr?.number]);

  if (!drawerState || !basePr) return null;
  const pr = detail || basePr;
  const mInfo = mergeabilityInfo(detail);
  const checks = pr.checks;
  const baseRef = pr.base_ref || "main";
  const canMerge = !busy && !pr.draft && pr.mergeable !== false && pr.mergeable_state !== "dirty";

  const handleConfirmMerge = async () => {
    const ok = await onMerge(repoId, pr.number, method, commitTitle.trim() || null, syncLocal);
    if (ok) onClose();
  };

  const handleUpdate = async () => {
    const ok = await onUpdateBranch(repoId, pr.number);
    if (ok) loadDetail();
  };

  const handleCloseClick = async () => {
    if (!confirmClose) {
      setConfirmClose(true);
      return;
    }
    const ok = await onClosePr(repoId, pr.number);
    if (ok) onClose();
  };

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
            <GitPullRequest size={14} color="#4ade80" style={{ flexShrink: 0 }} />
            <span className="drawer-title">
              PR #{pr.number} · {repoName}
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 2 }}>
            <button
              type="button"
              className="icon-btn"
              title="Atualizar dados do PR"
              onClick={loadDetail}
              disabled={loading}
            >
              <RefreshCw size={13} className={loading ? "spin" : ""} />
            </button>
            {pr.html_url && (
              <button
                type="button"
                className="icon-btn"
                title="Abrir no GitHub"
                onClick={() => onOpenExternal(pr.html_url)}
              >
                <ExternalLink size={13} />
              </button>
            )}
            <button type="button" className="icon-btn" title="Fechar" onClick={onClose}>
              <X size={15} />
            </button>
          </div>
        </div>

        <div className="drawer-body">
          <div className="setting-card">
            <div className="pr-drawer-title">{pr.title}</div>
            <div className="pr-drawer-meta">
              {pr.user_avatar && (
                <img src={pr.user_avatar} alt={pr.user_login} className="pr-avatar" />
              )}
              <span>
                <strong>@{pr.user_login}</strong> · {formatRelativeTime(pr.created_at)}
              </span>
              {pr.draft && <span className="pr-draft-chip">Draft</span>}
            </div>
            <div className="pr-branch-flow">
              <GitBranch size={11} />
              <span className="pr-branch-pill">{pr.head_ref}</span>
              <span className="pr-arrow">→</span>
              <span className="pr-branch-pill base">{baseRef}</span>
            </div>

            {checks && (
              <div className={`pr-check-row ${checks.state}`}>
                {checks.state === "success" ? (
                  <CheckCircle2 size={12} />
                ) : checks.state === "failure" ? (
                  <XCircle size={12} />
                ) : (
                  <Clock size={12} />
                )}
                <span>
                  Checks CI: {checks.passed}/{checks.total} concluídos
                  {checks.failed > 0 ? ` (${checks.failed} falha)` : ""}
                  {checks.pending > 0 ? ` (${checks.pending} pendente)` : ""}
                </span>
              </div>
            )}

            {(pr.changed_files !== undefined || pr.additions !== undefined) && (
              <div className="pr-stats-row">
                <span className="pr-stat-add">+{pr.additions || 0}</span>
                <span className="pr-stat-del">-{pr.deletions || 0}</span>
                <span>{pr.changed_files || 0} arquivo(s)</span>
                <span>{pr.commits || 0} commit(s)</span>
              </div>
            )}
          </div>

          {error && <div className="repo-error">{error}</div>}

          {mInfo && (
            <div className={`pr-merge-banner ${mInfo.kind}`}>
              {mInfo.kind === "ok" ? (
                <CheckCircle2 size={13} />
              ) : (
                <AlertTriangle size={13} />
              )}
              <span>{mInfo.label}</span>
            </div>
          )}

          {pr.body && (
            <div className="setting-card">
              <h4>Descrição</h4>
              <div className="pr-body-text">{pr.body}</div>
            </div>
          )}

          <div className="setting-card">
            <h4>Mesclar na branch {baseRef}</h4>

            <div className="pr-method-group">
              {[
                { id: "merge", label: "Merge commit" },
                { id: "squash", label: "Squash" },
                { id: "rebase", label: "Rebase" },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={`pr-method-btn ${method === opt.id ? "active" : ""}`}
                  onClick={() => setMethod(opt.id)}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {method !== "rebase" && (
              <input
                type="text"
                className="text-input"
                placeholder="Título do commit de merge (opcional)"
                value={commitTitle}
                onChange={(e) => setCommitTitle(e.target.value)}
                maxLength={200}
              />
            )}

            <label className="pr-sync-check">
              <input
                type="checkbox"
                checked={syncLocal}
                onChange={(e) => setSyncLocal(e.target.checked)}
              />
              <span>Sincronizar '{baseRef}' local automaticamente (git pull) após o merge</span>
            </label>

            <div className="pr-drawer-actions">
              <button
                type="button"
                className="commit-btn pr-merge-btn"
                disabled={!canMerge}
                onClick={handleConfirmMerge}
              >
                <GitMerge size={13} />
                {busy ? "Processando..." : `Fazer ${method === "merge" ? "Merge" : method === "squash" ? "Squash & Merge" : "Rebase & Merge"}`}
              </button>
              <button
                type="button"
                className="chip-btn"
                disabled={busy}
                onClick={handleUpdate}
                title={`Trazer commits novos de '${baseRef}' para a branch do PR`}
              >
                <RefreshCw size={12} /> Atualizar branch
              </button>
            </div>
          </div>

          <div className="pr-drawer-footer">
            {pr.html_url && (
              <button
                type="button"
                className="chip-btn"
                onClick={() => onOpenExternal(pr.html_url)}
              >
                <ExternalLink size={12} /> Ver no GitHub
              </button>
            )}
            <button
              type="button"
              className={`chip-btn pr-close-btn ${confirmClose ? "confirm" : ""}`}
              disabled={busy}
              onClick={handleCloseClick}
            >
              <XCircle size={12} />
              {confirmClose ? "Confirmar fechamento" : "Fechar PR"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

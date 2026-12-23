import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  ExternalLink,
  Eye,
  GitCommitHorizontal,
  GitMerge,
  GitPullRequest,
  RefreshCw,
  XCircle,
} from "lucide-react";

export default function PullRequestMenu({
  menu,
  busy,
  onClose,
  onViewDetails,
  onMerge,
  onUpdateBranch,
  onOpenExternal,
  onClosePr,
}) {
  const ref = useRef(null);
  const [pos, setPos] = useState({ left: menu?.x || 12, top: menu?.y || 12 });
  const [confirmClose, setConfirmClose] = useState(false);

  useEffect(() => {
    setConfirmClose(false);
  }, [menu]);

  useLayoutEffect(() => {
    if (!menu || !ref.current) return;
    const rect = ref.current.getBoundingClientRect();
    const pad = 8;
    const maxLeft = Math.max(pad, window.innerWidth - rect.width - pad);
    const maxTop = Math.max(pad, window.innerHeight - rect.height - pad);
    setPos({
      left: Math.min(Math.max(pad, menu.x), maxLeft),
      top: Math.min(Math.max(pad, menu.y), maxTop),
    });
  }, [menu]);

  useEffect(() => {
    if (!menu) return;
    const handlePointerDown = (e) => {
      if (ref.current && !ref.current.contains(e.target)) {
        onClose();
      }
    };
    const handleKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    const handleScroll = () => onClose();

    window.addEventListener("mousedown", handlePointerDown);
    window.addEventListener("keydown", handleKey);
    window.addEventListener("scroll", handleScroll, true);
    window.addEventListener("resize", handleScroll);
    return () => {
      window.removeEventListener("mousedown", handlePointerDown);
      window.removeEventListener("keydown", handleKey);
      window.removeEventListener("scroll", handleScroll, true);
      window.removeEventListener("resize", handleScroll);
    };
  }, [menu, onClose]);

  if (!menu) return null;
  const { repoId, repoName, pr } = menu;
  const baseRef = pr.base_ref || "main";

  const run = (fn) => {
    onClose();
    fn();
  };

  return (
    <div
      ref={ref}
      className="pr-context-menu"
      style={{ left: pos.left, top: pos.top }}
      onContextMenu={(e) => e.preventDefault()}
    >
      <div className="pr-ctx-header">
        <GitPullRequest size={12} color="#4ade80" />
        <span className="pr-ctx-title">
          #{pr.number} · {repoName}
        </span>
        {pr.draft && <span className="pr-draft-chip">Draft</span>}
      </div>
      <div className="pr-ctx-sub" title={`${pr.head_ref} → ${baseRef}`}>
        {pr.head_ref} → {baseRef}
      </div>

      <div className="pr-ctx-sep" />

      <button
        type="button"
        className="pr-ctx-item"
        onClick={() => run(() => onViewDetails(repoId, repoName, pr))}
      >
        <Eye size={13} />
        <span>Ver detalhes do PR</span>
      </button>

      <div className="pr-ctx-sep" />

      <button
        type="button"
        className="pr-ctx-item primary"
        disabled={busy || pr.draft}
        title={pr.draft ? "PR em rascunho (Draft) — abra no GitHub para marcar como pronto" : ""}
        onClick={() => run(() => onMerge(repoId, pr.number, "merge", null, true))}
      >
        <GitMerge size={13} />
        <span>Merge em {baseRef} (+ pull)</span>
      </button>
      <button
        type="button"
        className="pr-ctx-item"
        disabled={busy || pr.draft}
        onClick={() => run(() => onMerge(repoId, pr.number, "squash", null, true))}
      >
        <GitCommitHorizontal size={13} />
        <span>Squash &amp; Merge (+ pull)</span>
      </button>
      <button
        type="button"
        className="pr-ctx-item"
        disabled={busy || pr.draft}
        onClick={() => run(() => onMerge(repoId, pr.number, "rebase", null, true))}
      >
        <GitMerge size={13} />
        <span>Rebase &amp; Merge (+ pull)</span>
      </button>
      <button
        type="button"
        className="pr-ctx-item"
        disabled={busy}
        onClick={() => run(() => onUpdateBranch(repoId, pr.number))}
      >
        <RefreshCw size={13} />
        <span>Atualizar branch com {baseRef}</span>
      </button>

      <div className="pr-ctx-sep" />

      {pr.html_url && (
        <button
          type="button"
          className="pr-ctx-item"
          onClick={() => run(() => onOpenExternal(pr.html_url))}
        >
          <ExternalLink size={13} />
          <span>Abrir no GitHub</span>
        </button>
      )}
      <button
        type="button"
        className={`pr-ctx-item danger ${confirmClose ? "confirm" : ""}`}
        disabled={busy}
        onClick={() => {
          if (!confirmClose) {
            setConfirmClose(true);
            return;
          }
          run(() => onClosePr(repoId, pr.number));
        }}
      >
        <XCircle size={13} />
        <span>{confirmClose ? "Confirmar fechamento" : "Fechar PR sem merge"}</span>
      </button>
    </div>
  );
}

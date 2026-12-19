import React, { useMemo } from "react";
import {
  ArrowDown,
  ArrowUp,
  Check,
  GripVertical,
  Lock,
  Maximize2,
  Pin,
  RefreshCw,
  Unlock,
} from "lucide-react";
import { getDesktopBridge } from "../lib/api.js";

/**
 * Se todos os projetos compartilham um prefixo comum (ex.: "Actum_"),
 * exibe nomes curtos limpos ("HOME", "TI", "FNC", "PRO") na barra compacta.
 * O nome completo continua aparecendo no tooltip ao passar o mouse.
 */
function buildShortLabels(repos) {
  const map = {};
  if (repos.length <= 1) {
    repos.forEach((r) => (map[r.id] = r.name));
    return map;
  }
  const names = repos.map((r) => r.name);
  let prefix = names[0];
  for (let i = 1; i < names.length; i++) {
    while (!names[i].startsWith(prefix) && prefix.length > 0) {
      prefix = prefix.slice(0, -1);
    }
  }
  // Corta no separador (_ ou -) para não quebrar palavras no meio
  const sepIdx = Math.max(prefix.lastIndexOf("_"), prefix.lastIndexOf("-"), prefix.lastIndexOf(" "));
  const cleanPrefix = sepIdx >= 2 ? prefix.slice(0, sepIdx + 1) : "";

  repos.forEach((r) => {
    const trimmed = cleanPrefix ? r.name.slice(cleanPrefix.length) : r.name;
    map[r.id] = trimmed || r.name;
  });
  return map;
}

export default function TaskbarBar({
  repos,
  isFetching,
  locked,
  onFetchAll,
  onPullRepo,
  onExpandPanel,
  onToggleLock,
  onSnapTaskbar,
}) {
  const shortLabels = useMemo(() => buildShortLabels(repos), [repos]);

  const startDrag = (e) => {
    if (e.button !== 0 || locked) return;
    e.preventDefault();
    getDesktopBridge()?.begin_drag?.();
  };

  const startResize = (edge) => (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    getDesktopBridge()?.begin_resize?.(edge);
  };

  return (
    <div className={`taskbar-strip ${locked ? "locked" : ""}`}>
      {/* Borda esquerda redimensionável */}
      <div
        className="tb-resize-edge left"
        onMouseDown={startResize("left")}
        title="Arraste para redimensionar a largura"
      />

      {!locked && (
        <div
          className="taskbar-grip"
          onMouseDown={startDrag}
          title="Segure e arraste para mover livremente pela barra ou tela"
        >
          <GripVertical size={13} />
        </div>
      )}

      <div
        className="taskbar-pills"
        onMouseDown={(e) => {
          // Arrastar qualquer espaço vazio entre as pílulas também move a barra
          if (e.target === e.currentTarget && !locked) startDrag(e);
        }}
      >
        {repos.length === 0 ? (
          <button className="tb-pill" onClick={() => onExpandPanel(null)}>
            <span className="repo-dot" style={{ background: "#3794ff" }} />
            <span>GitWatch — Clique p/ pasta</span>
          </button>
        ) : (
          repos.map((repo) => {
            const cls =
              repo.behind > 0
                ? "behind"
                : repo.dirty_count > 0
                ? "dirty"
                : repo.ahead > 0
                ? "ahead"
                : "";
            return (
              <button
                key={repo.id}
                className={`tb-pill ${cls}`}
                title={`${repo.name} (${repo.branch}) — ↓${repo.behind} ↑${repo.ahead} ●${repo.dirty_count}\nClique p/ abrir | Botão direito p/ Pull`}
                onClick={() => onExpandPanel(repo.id)}
                onContextMenu={(e) => {
                  e.preventDefault();
                  if (repo.behind > 0) onPullRepo(repo.id);
                }}
              >
                <span className="repo-dot" style={{ background: repo.color }} />
                <span className="tb-pill-name">{shortLabels[repo.id] || repo.name}</span>
                {repo.behind > 0 && (
                  <span className="tb-pill-count" style={{ color: "#38bdf8" }}>
                    <ArrowDown size={9} />
                    {repo.behind}
                  </span>
                )}
                {repo.ahead > 0 && (
                  <span className="tb-pill-count" style={{ color: "#c084fc" }}>
                    <ArrowUp size={9} />
                    {repo.ahead}
                  </span>
                )}
                {repo.dirty_count > 0 && (
                  <span className="tb-pill-count" style={{ color: "#fbbf24" }}>
                    •{repo.dirty_count}
                  </span>
                )}
                {repo.behind === 0 && repo.ahead === 0 && repo.dirty_count === 0 && (
                  <Check size={10} color="#22c55e" />
                )}
              </button>
            );
          })
        )}
      </div>

      <div className="tb-controls">
        <button
          className={`icon-btn ${locked ? "active" : ""}`}
          title={
            locked
              ? "Posição travada (clique para destravar e mover)"
              : "Travar posição atual"
          }
          onClick={onToggleLock}
        >
          {locked ? <Lock size={11} /> : <Unlock size={11} />}
        </button>
        <button
          className="icon-btn"
          title="Encaixar ao lado da seta ^ da bandeja"
          onClick={onSnapTaskbar}
        >
          <Pin size={11} />
        </button>
        <button
          className="icon-btn"
          title="Verificar todos agora (Fetch All)"
          onClick={onFetchAll}
          disabled={isFetching}
        >
          <RefreshCw size={11} className={isFetching ? "spin" : ""} />
        </button>
        <button
          className="icon-btn"
          title="Abrir painel completo"
          onClick={() => onExpandPanel(null)}
        >
          <Maximize2 size={11} />
        </button>
      </div>

      {/* Borda direita redimensionável */}
      <div
        className="tb-resize-edge right"
        onMouseDown={startResize("right")}
        title="Arraste para redimensionar a largura"
      />
    </div>
  );
}

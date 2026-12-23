import React from "react";
import {
  ClockArrowDown,
  Minus,
  PanelBottom,
  Settings,
  X,
} from "lucide-react";
import { getDesktopBridge } from "../lib/api.js";

export default function TitleBar({
  connected,
  authenticated,
  account,
  totalRepos,
  onSwitchTaskbar,
  onOpenSettings,
  onOpenAccount,
  onMinimize,
  onHideTray,
  onQuit,
}) {
  const startPanelDrag = (e) => {
    if (e.button !== 0) return;
    if (e.target.closest("button")) return;
    e.preventDefault();
    getDesktopBridge()?.begin_drag?.();
  };

  return (
    <header className="titlebar" onMouseDown={startPanelDrag}>
      <div
        className="titlebar-brand"
        title={
          !authenticated
            ? "GitWatch — Aguardando login"
            : totalRepos > 0
            ? `GitWatch — ${totalRepos} projeto(s) monitorado(s) · Arraste para mover`
            : "GitWatch — Arraste para mover"
        }
      >
        <span
          className={`brand-dot ${connected ? "" : "offline"}`}
          title={connected ? "Tempo real ativo (WebSocket)" : "Reconectando..."}
        />
        <span className="brand-title">GitWatch</span>
        {!authenticated && <span className="brand-sub">Aguardando login</span>}
      </div>

      {authenticated && account?.login && (
        <button
          type="button"
          className="user-pill"
          title={`Sessão ativa: ${account.name ? `${account.name} (@${account.login})` : `@${account.login}`} — Clique para abrir Conta e deslogar`}
          onClick={onOpenAccount}
        >
          {account.avatar_url && (
            <img
              src={account.avatar_url}
              alt={account.login}
              className="user-pill-avatar"
            />
          )}
          <span>@{account.login}</span>
        </button>
      )}

      {authenticated && (
        <button
          type="button"
          className="chip-btn titlebar-barra-btn"
          title="Encaixar sobre a barra de tarefas do Windows (estilo Task Bar Hero)"
          onClick={onSwitchTaskbar}
        >
          <PanelBottom size={12} /> Barra
        </button>
      )}

      <div
        className="titlebar-drag-spacer"
        title="Arraste para mover a janela entre monitores"
      />

      <div className="titlebar-actions">
        {authenticated && (
          <>
            <button
              type="button"
              className="icon-btn"
              title="Configurações e Logs"
              onClick={onOpenSettings}
            >
              <Settings size={14} />
            </button>
            <span className="titlebar-divider" aria-hidden="true" />
          </>
        )}
        <button
          type="button"
          className="icon-btn"
          title="Minimizar para a barra de tarefas"
          onClick={onMinimize}
        >
          <Minus size={14} />
        </button>
        <button
          type="button"
          className="icon-btn"
          title="Minimizar para o relógio (bandeja do Windows)"
          onClick={onHideTray}
        >
          <ClockArrowDown size={14} />
        </button>
        <button
          type="button"
          className="icon-btn danger"
          title="Fechar GitWatch completamente"
          onClick={onQuit}
        >
          <X size={14} />
        </button>
      </div>
    </header>
  );
}

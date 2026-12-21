import React from "react";
import {
  FolderPlus,
  LogOut,
  Minus,
  PanelBottom,
  RefreshCw,
  Settings,
  X,
} from "lucide-react";
import { getDesktopBridge } from "../lib/api.js";

export default function TitleBar({
  connected,
  authenticated,
  account,
  isFetching,
  totalRepos,
  onFetchAll,
  onAddFolder,
  onSwitchTaskbar,
  onOpenSettings,
  onLogout,
  onMinimize,
  onHideTray,
}) {
  const startPanelDrag = (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    getDesktopBridge()?.begin_drag?.();
  };

  return (
    <header className="titlebar">
      <div
        className="titlebar-drag"
        onMouseDown={startPanelDrag}
        title="Arraste para mover a janela entre monitores"
      >
        <span
          className={`brand-dot ${connected ? "" : "offline"}`}
          title={connected ? "Tempo real ativo (WebSocket)" : "Reconectando..."}
        />
        <span className="brand-title">GitWatch</span>
        <span className="brand-sub">
          {!authenticated
            ? "Aguardando login"
            : totalRepos > 0
            ? `${totalRepos} projeto(s)`
            : "Sem pastas"}
        </span>
      </div>

      <div className="titlebar-actions">
        {authenticated && (
          <>
            {account?.login && (
              <span className="user-pill" title={`Sessão ativa: @${account.login}`}>
                {account.avatar_url && (
                  <img src={account.avatar_url} alt={account.login} className="user-pill-avatar" />
                )}
                <span>@{account.login}</span>
              </span>
            )}
            <button
              className="icon-btn"
              title="Verificar atualizações em todos (Fetch All)"
              onClick={onFetchAll}
              disabled={isFetching}
            >
              <RefreshCw size={14} className={isFetching ? "spin" : ""} />
            </button>
            <button
              className="icon-btn"
              title="Adicionar pasta de projetos"
              onClick={onAddFolder}
            >
              <FolderPlus size={14} />
            </button>
            <button
              className="chip-btn"
              style={{
                padding: "2px 6px",
                fontSize: 10.5,
                borderColor: "rgba(55, 148, 255, 0.45)",
                color: "#7cc4ff",
              }}
              title="Encaixar sobre a barra de tarefas do Windows (estilo Task Bar Hero)"
              onClick={onSwitchTaskbar}
            >
              <PanelBottom size={12} /> Barra
            </button>
            <button
              className="icon-btn"
              title="Configurações e Logs"
              onClick={onOpenSettings}
            >
              <Settings size={14} />
            </button>
            <button
              className="icon-btn danger"
              title="Deslogar e encerrar sessão atual"
              onClick={() => onLogout(false)}
            >
              <LogOut size={13} />
            </button>
          </>
        )}
        <button className="icon-btn" title="Minimizar" onClick={onMinimize}>
          <Minus size={14} />
        </button>
        <button
          className="icon-btn danger"
          title="Ocultar na bandeja do Windows"
          onClick={onHideTray}
        >
          <X size={14} />
        </button>
      </div>
    </header>
  );
}

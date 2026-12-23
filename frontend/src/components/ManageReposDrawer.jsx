import React, { useState } from "react";
import {
  FolderPlus,
  Github,
  Info,
  RotateCcw,
  Trash2,
  X,
} from "lucide-react";

function folderBaseName(fullPath) {
  const parts = String(fullPath || "").replace(/[\\/]+$/, "").split(/[\\/]/);
  return parts[parts.length - 1] || fullPath;
}

export default function ManageReposDrawer({
  open,
  repos = [],
  watchedFolders = [],
  ignoredRepos = [],
  onClose,
  onRemoveRepo,
  onRestoreRepo,
  onAddFolder,
  onRemoveFolder,
  onOpenCloneGithub,
}) {
  const [busyKey, setBusyKey] = useState(null);

  if (!open) return null;

  const runAction = async (key, fn) => {
    if (busyKey) return;
    setBusyKey(key);
    try {
      await fn();
    } finally {
      setBusyKey(null);
    }
  };

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
            <Trash2 size={14} style={{ color: "var(--accent-bright)", flexShrink: 0 }} />
            <span className="drawer-title">Gerenciar repositórios</span>
          </div>
          <button type="button" className="icon-btn" title="Fechar" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <div className="drawer-body">
          <div className="manage-info-banner">
            <Info size={13} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>
              Remover um item aqui <strong>apenas oculta do GitWatch</strong>. Nenhum
              arquivo ou pasta é apagado do seu computador.
            </span>
          </div>

          <div className="setting-card">
            <div className="setting-row">
              <h4>Repositórios na lista ({repos.length})</h4>
              <div style={{ display: "flex", gap: 4 }}>
                <button
                  type="button"
                  className="chip-btn"
                  style={{ padding: "2px 6px", fontSize: 10.5 }}
                  onClick={onAddFolder}
                >
                  <FolderPlus size={11} /> Pasta
                </button>
                <button
                  type="button"
                  className="chip-btn"
                  style={{ padding: "2px 6px", fontSize: 10.5 }}
                  onClick={onOpenCloneGithub}
                >
                  <Github size={11} /> GitHub
                </button>
              </div>
            </div>

            {repos.length === 0 ? (
              <p className="setting-hint">
                Nenhum repositório sendo monitorado no momento.
              </p>
            ) : (
              <div className="manage-list">
                {repos.map((repo) => {
                  const isBusy = busyKey === `repo:${repo.id}`;
                  return (
                    <div key={repo.id} className="manage-row">
                      <span
                        className="repo-dot"
                        style={{ background: repo.color || "#3794ff" }}
                      />
                      <div className="manage-row-info">
                        <div className="manage-row-title">
                          <span>{repo.name}</span>
                          {repo.branch && (
                            <span className="manage-branch-tag">{repo.branch}</span>
                          )}
                        </div>
                        <div className="manage-row-path" title={repo.path}>
                          {repo.path}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="icon-btn danger"
                        title={`Remover ${repo.name} da lista (não apaga do disco)`}
                        disabled={isBusy}
                        onClick={() =>
                          runAction(`repo:${repo.id}`, () => onRemoveRepo(repo.id, repo.name))
                        }
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {ignoredRepos.length > 0 && (
            <div className="setting-card">
              <h4>Ocultados da lista ({ignoredRepos.length})</h4>
              <p className="setting-hint">
                Estes repositórios estão dentro de uma pasta monitorada, mas foram
                ocultados manualmente.
              </p>
              <div className="manage-list">
                {ignoredRepos.map((repoPath) => {
                  const isBusy = busyKey === `restore:${repoPath}`;
                  return (
                    <div key={repoPath} className="manage-row">
                      <div className="manage-row-info">
                        <div className="manage-row-title">
                          <span>{folderBaseName(repoPath)}</span>
                        </div>
                        <div className="manage-row-path" title={repoPath}>
                          {repoPath}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="chip-btn"
                        style={{ padding: "2px 7px", fontSize: 10.5 }}
                        title="Voltar a exibir este repositório na lista"
                        disabled={isBusy}
                        onClick={() =>
                          runAction(`restore:${repoPath}`, () => onRestoreRepo(repoPath))
                        }
                      >
                        <RotateCcw size={11} /> Restaurar
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <div className="setting-card">
            <div className="setting-row">
              <h4>Pastas raiz monitoradas ({watchedFolders.length})</h4>
            </div>
            {watchedFolders.length === 0 ? (
              <p className="setting-hint">Nenhuma pasta adicionada ainda.</p>
            ) : (
              watchedFolders.map((folder) => {
                const isBusy = busyKey === `folder:${folder}`;
                return (
                  <div key={folder} className="folder-item">
                    <span className="folder-path" title={folder}>
                      {folder}
                    </span>
                    <button
                      type="button"
                      className="icon-btn danger"
                      title="Parar de monitorar esta pasta inteira"
                      disabled={isBusy}
                      onClick={() =>
                        runAction(`folder:${folder}`, () => onRemoveFolder(folder))
                      }
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

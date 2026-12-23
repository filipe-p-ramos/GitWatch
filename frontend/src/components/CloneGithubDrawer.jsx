import React, { useEffect, useMemo, useState } from "react";
import {
  Check,
  CloudDownload,
  FolderOpen,
  GitBranch,
  Github,
  Globe,
  Lock,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { apiRequest, formatRelativeTime } from "../lib/api.js";

function extractRepoNameFromUrl(rawUrl) {
  const cleaned = (rawUrl || "").trim().replace(/\/+$/, "");
  const parts = cleaned.split("/").filter(Boolean);
  if (parts.length < 2) return "";
  return parts[parts.length - 1].replace(/\.git$/i, "");
}

export default function CloneGithubDrawer({
  open,
  watchedFolders = [],
  onClose,
  onCloned,
}) {
  const [repos, setRepos] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [selectedUrl, setSelectedUrl] = useState("");
  const [selectedName, setSelectedName] = useState("");
  const [manualUrl, setManualUrl] = useState("");
  const [destinationDir, setDestinationDir] = useState("");
  const [monitorMode, setMonitorMode] = useState("repo");
  const [cloning, setCloning] = useState(false);
  const [cloneError, setCloneError] = useState("");
  const [picking, setPicking] = useState(false);

  const loadRepos = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest("/api/github/repos");
      setRepos(Array.isArray(res?.repos) ? res.repos : []);
    } catch (err) {
      setError(err.message || "Falha ao carregar repositórios do GitHub.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    setCloneError("");
    setSelectedUrl("");
    setSelectedName("");
    setManualUrl("");
    setSearch("");
    if (!destinationDir && watchedFolders.length > 0) {
      setDestinationDir(watchedFolders[0]);
    }
    loadRepos();
  }, [open]);

  const filteredRepos = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return repos;
    return repos.filter((r) => {
      const hay = `${r.full_name || ""} ${r.description || ""} ${r.language || ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [repos, search]);

  const activeCloneUrl = selectedUrl || manualUrl.trim();
  const activeFolderName = selectedName || extractRepoNameFromUrl(activeCloneUrl);

  const previewPath = useMemo(() => {
    const base = destinationDir.trim().replace(/[\\/]+$/, "");
    if (!base || !activeFolderName) return "";
    return `${base}\\${activeFolderName}`;
  }, [destinationDir, activeFolderName]);

  if (!open) return null;

  const handlePickDestination = async () => {
    if (picking) return;
    setPicking(true);
    setCloneError("");
    try {
      const res = await apiRequest("/api/github/pick-destination", { method: "POST" });
      if (!res?.cancelled && res?.path) {
        setDestinationDir(res.path);
      }
    } catch (err) {
      setCloneError(err.message || "Não foi possível abrir o seletor de pastas.");
    } finally {
      setPicking(false);
    }
  };

  const handleSelectRepo = (repo) => {
    if (selectedUrl === repo.clone_url) {
      setSelectedUrl("");
      setSelectedName("");
    } else {
      setSelectedUrl(repo.clone_url);
      setSelectedName(repo.name);
      setManualUrl("");
      setCloneError("");
    }
  };

  const handleClone = async () => {
    if (!activeCloneUrl) {
      setCloneError("Selecione um repositório da lista ou cole uma URL HTTPS do GitHub.");
      return;
    }
    if (!destinationDir.trim()) {
      setCloneError("Escolha a pasta do computador onde deseja salvar o repositório.");
      return;
    }
    setCloning(true);
    setCloneError("");
    try {
      const res = await apiRequest("/api/github/clone", {
        method: "POST",
        body: JSON.stringify({
          clone_url: activeCloneUrl,
          destination_dir: destinationDir.trim(),
          monitor_mode: monitorMode,
        }),
      });
      if (onCloned) onCloned(res);
      onClose();
    } catch (err) {
      setCloneError(err.message || "Erro ao clonar repositório.");
    } finally {
      setCloning(false);
    }
  };

  return (
    <div className="drawer-backdrop" onClick={cloning ? undefined : onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
            <Github size={14} style={{ color: "var(--accent-bright)", flexShrink: 0 }} />
            <span className="drawer-title">Importar repositório do GitHub</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 2 }}>
            <button
              type="button"
              className="icon-btn"
              title="Atualizar lista do GitHub"
              onClick={loadRepos}
              disabled={loading || cloning}
            >
              <RefreshCw size={13} className={loading ? "spin" : ""} />
            </button>
            <button
              type="button"
              className="icon-btn"
              title="Fechar"
              onClick={onClose}
              disabled={cloning}
            >
              <X size={15} />
            </button>
          </div>
        </div>

        <div className="drawer-body">
          {/* Busca + lista de repositórios da conta */}
          <div className="setting-card" style={{ gap: 7 }}>
            <div className="setting-row">
              <h4>Seus repositórios ({filteredRepos.length})</h4>
            </div>

            <div className="gh-search-wrap">
              <Search size={12} className="gh-search-icon" />
              <input
                type="text"
                className="gh-search-input"
                placeholder="Buscar por nome, descrição ou linguagem..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                disabled={cloning}
              />
            </div>

            {error && <div className="login-error">{error}</div>}

            <div className="gh-repo-list">
              {loading ? (
                <div className="gh-repo-empty">
                  <RefreshCw size={13} className="spin" /> Buscando repositórios no GitHub...
                </div>
              ) : filteredRepos.length === 0 ? (
                <div className="gh-repo-empty">
                  {repos.length === 0
                    ? "Nenhum repositório encontrado na sua conta."
                    : "Nenhum resultado para o filtro atual."}
                </div>
              ) : (
                filteredRepos.map((repo) => {
                  const isSelected = selectedUrl === repo.clone_url;
                  return (
                    <button
                      key={repo.id || repo.full_name}
                      type="button"
                      className={`gh-repo-item ${isSelected ? "selected" : ""}`}
                      onClick={() => handleSelectRepo(repo)}
                      disabled={cloning}
                    >
                      <div className="gh-repo-top">
                        <span className="gh-repo-name" title={repo.full_name}>
                          {repo.private ? (
                            <Lock size={11} className="gh-vis-icon private" />
                          ) : (
                            <Globe size={11} className="gh-vis-icon public" />
                          )}
                          <span>{repo.full_name}</span>
                        </span>
                        <span className="gh-repo-badges">
                          {repo.already_monitored && (
                            <span className="gh-badge monitored">
                              <Check size={9} /> Local
                            </span>
                          )}
                          {isSelected && (
                            <span className="gh-badge selected">Selecionado</span>
                          )}
                        </span>
                      </div>
                      {repo.description && (
                        <div className="gh-repo-desc" title={repo.description}>
                          {repo.description}
                        </div>
                      )}
                      <div className="gh-repo-meta">
                        <span className="gh-meta-chip">
                          <GitBranch size={10} /> {repo.default_branch}
                        </span>
                        {repo.language && <span className="gh-meta-chip">{repo.language}</span>}
                        {repo.updated_at && (
                          <span className="gh-meta-chip muted">
                            atualizado {formatRelativeTime(repo.updated_at)}
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* URL manual opcional */}
          <div className="setting-card" style={{ gap: 6 }}>
            <h4>Ou colar URL HTTPS do GitHub</h4>
            <input
              type="text"
              className="gh-text-input"
              placeholder="https://github.com/usuario/repositorio.git"
              value={manualUrl}
              onChange={(e) => {
                setManualUrl(e.target.value);
                if (e.target.value.trim()) {
                  setSelectedUrl("");
                  setSelectedName("");
                }
                setCloneError("");
              }}
              disabled={cloning}
            />
          </div>

          {/* Destino no computador */}
          <div className="setting-card" style={{ gap: 7 }}>
            <h4>Onde salvar no computador</h4>
            <div className="gh-dest-row">
              <span className="gh-dest-path" title={destinationDir || "Nenhuma pasta selecionada"}>
                {destinationDir || "Escolha a pasta de destino..."}
              </span>
              <button
                type="button"
                className="chip-btn"
                onClick={handlePickDestination}
                disabled={picking || cloning}
              >
                <FolderOpen size={12} /> Escolher
              </button>
            </div>
            {previewPath && (
              <div className="gh-preview-path" title={previewPath}>
                Será clonado em: <code>{previewPath}</code>
              </div>
            )}

            <div className="setting-row" style={{ marginTop: 2 }}>
              <span style={{ fontSize: 11.2, color: "var(--text-secondary)" }}>
                Após clonar
              </span>
              <select
                className="filter-select"
                value={monitorMode}
                onChange={(e) => setMonitorMode(e.target.value)}
                disabled={cloning}
              >
                <option value="repo">Monitorar este repositório</option>
                <option value="parent">Monitorar pasta destino inteira</option>
                <option value="none">Não monitorar agora</option>
              </select>
            </div>
          </div>

          {cloneError && <div className="login-error">{cloneError}</div>}

          <div className="gh-footer-actions">
            <button
              type="button"
              className="chip-btn"
              onClick={onClose}
              disabled={cloning}
            >
              Cancelar
            </button>
            <button
              type="button"
              className="chip-btn primary"
              onClick={handleClone}
              disabled={cloning || !activeCloneUrl || !destinationDir.trim()}
            >
              {cloning ? (
                <>
                  <RefreshCw size={12} className="spin" /> Clonando...
                </>
              ) : (
                <>
                  <CloudDownload size={13} /> Clonar e importar
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

import React, { useCallback, useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, Check, FolderPlus, Github, GitPullRequest, RefreshCw, Trash2 } from "lucide-react";
import { apiRequest, buildWsUrl, getDesktopBridge } from "./lib/api.js";
import TitleBar from "./components/TitleBar.jsx";
import RepoCard from "./components/RepoCard.jsx";
import TimelineGraph from "./components/TimelineGraph.jsx";
import TaskbarBar from "./components/TaskbarBar.jsx";
import DiffDrawer from "./components/DiffDrawer.jsx";
import LoginScreen from "./components/LoginScreen.jsx";
import SettingsDrawer from "./components/SettingsDrawer.jsx";
import CloneGithubDrawer from "./components/CloneGithubDrawer.jsx";
import ManageReposDrawer from "./components/ManageReposDrawer.jsx";
import PullRequestDrawer from "./components/PullRequestDrawer.jsx";
import PullRequestMenu from "./components/PullRequestMenu.jsx";

export default function App() {
  const [snapshot, setSnapshot] = useState({
    authenticated: false,
    config: {
      watched_folders: [],
      ignored_repos: [],
      monitoring_paused: false,
      poll_interval_seconds: 45,
      notifications_enabled: true,
      notify_on_remote_commits: true,
      notify_on_local_changes: false,
      notify_on_errors: false,
      notify_on_sync_actions: false,
      notification_sound: "default",
      notification_duration: "short",
      notification_show_icon: true,
      notification_group_summary: false,
      notification_max_per_cycle: 3,
      notification_cooldown_seconds: 60,
      in_app_toasts_enabled: true,
    },
    repos: [],
    timeline: [],
    account: { mode: "logged_out", connected: false },
    ai: { provider: "gemini", model: "gemini-3.5-flash-lite", language: "pt-BR", key_configured: false },
    summary: { total_repos: 0, behind_repos: 0, behind_commits: 0, dirty_repos: 0, ahead_repos: 0, open_prs_count: 0, is_fetching: false, last_fetch_at: null },
    logs: [],
  });
  const [connected, setConnected] = useState(false);
  const [mode, setMode] = useState("panel");
  const [expandedRepos, setExpandedRepos] = useState({});
  const [focusedRepoId, setFocusedRepoId] = useState(null);
  const [timelineFilter, setTimelineFilter] = useState("all");
  const [busyMap, setBusyMap] = useState({});
  const [pushingAll, setPushingAll] = useState(false);
  const [toast, setToast] = useState(null);
  const [diffState, setDiffState] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState("general");
  const [cloneOpen, setCloneOpen] = useState(false);
  const [manageOpen, setManageOpen] = useState(false);
  const [prMenu, setPrMenu] = useState(null);
  const [prDrawer, setPrDrawer] = useState(null);
  const [prBusy, setPrBusy] = useState(false);

  const toastTimer = useRef(null);
  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);
  const inAppToastsRef = useRef(true);
  inAppToastsRef.current = snapshot?.config?.in_app_toasts_enabled !== false;

  const showToast = useCallback((message, kind = "info") => {
    if (kind !== "error" && !inAppToastsRef.current) return;
    setToast({ message, kind });
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 3600);
  }, []);

  const setRepoBusy = useCallback((repoId, action) => {
    setBusyMap((prev) => {
      const next = { ...prev };
      if (action) next[repoId] = action;
      else delete next[repoId];
      return next;
    });
  }, []);

  // Conexão WebSocket com reconexão automática
  useEffect(() => {
    let active = true;
    let attempt = 0;

    const connect = () => {
      if (!active) return;
      try {
        const ws = new WebSocket(buildWsUrl());
        wsRef.current = ws;

        ws.onopen = () => {
          attempt = 0;
          setConnected(true);
        };

        ws.onmessage = (event) => {
          if (event.data === "pong") return;
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === "state" && msg.payload) {
              setSnapshot(msg.payload);
            } else if (msg.type === "log" && msg.payload) {
              setSnapshot((prev) => ({
                ...prev,
                logs: [msg.payload, ...(prev.logs || [])].slice(0, 120),
              }));
            } else if (msg.type === "window_mode" && msg.payload) {
              if (msg.payload.mode === "panel" || msg.payload.mode === "taskbar") {
                setMode(msg.payload.mode);
              }
              if (msg.payload.focus_repo_id) {
                const rid = msg.payload.focus_repo_id;
                setFocusedRepoId(rid);
                setExpandedRepos((prev) => ({ ...prev, [rid]: true }));
                setTimelineFilter(rid);
              }
            }
          } catch {
            // Ignora payload malformado
          }
        };

        ws.onclose = () => {
          setConnected(false);
          if (!active) return;
          const delay = Math.min(8000, 700 * Math.pow(1.6, attempt++));
          reconnectTimer.current = setTimeout(connect, delay);
        };

        ws.onerror = () => {
          try {
            ws.close();
          } catch {
            // noop
          }
        };
      } catch {
        setConnected(false);
      }
    };

    connect();
    const ping = setInterval(() => {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send("ping");
      }
    }, 25000);

    return () => {
      active = false;
      clearInterval(ping);
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // Expande automaticamente os primeiros projetos (até 4) quando chegam
  useEffect(() => {
    if (snapshot.repos.length > 0 && Object.keys(expandedRepos).length === 0) {
      const initial = {};
      snapshot.repos.slice(0, 4).forEach((r) => {
        initial[r.id] = r.dirty_count > 0 || r.behind > 0 || snapshot.repos.length <= 2;
      });
      setExpandedRepos(initial);
    }
  }, [snapshot.repos, expandedRepos]);

  const handleFetchAll = async () => {
    try {
      const res = await apiRequest("/api/actions/fetch-all", { method: "POST" });
      showToast(`Fetch concluído: ${res.ok} ok${res.errors ? `, ${res.errors} erro(s)` : ""}.`, res.errors ? "error" : "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handlePullAll = async () => {
    try {
      const res = await apiRequest("/api/actions/pull-all", { method: "POST" });
      showToast(res.message, res.errors ? "error" : "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handlePushAll = async () => {
    if (pushingAll) return;
    setPushingAll(true);
    try {
      const res = await apiRequest("/api/actions/push-all", { method: "POST" });
      showToast(res.message, res.errors ? "error" : "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setPushingAll(false);
    }
  };

  const handlePickFolder = async () => {
    try {
      const res = await apiRequest("/api/folders/pick", { method: "POST" });
      if (!res.cancelled) {
        if (res.state) setSnapshot(res.state);
        showToast("Pasta adicionada e monitorada!", "success");
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleRemoveFolder = async (folderPath) => {
    try {
      const state = await apiRequest("/api/folders/remove", {
        method: "POST",
        body: JSON.stringify({ path: folderPath }),
      });
      setSnapshot(state);
      showToast("Pasta removida do monitoramento.");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleRemoveRepo = async (repoId, repoName) => {
    try {
      const res = await apiRequest(`/api/repos/${repoId}/remove`, {
        method: "POST",
      });
      if (res?.state) setSnapshot(res.state);
      setExpandedRepos((prev) => {
        const next = { ...prev };
        delete next[repoId];
        return next;
      });
      if (focusedRepoId === repoId) setFocusedRepoId(null);
      if (timelineFilter === repoId) setTimelineFilter("all");
      showToast(`${repoName || "Repositório"} removido da lista (arquivos mantidos no disco).`);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleRestoreRepo = async (repoPath) => {
    try {
      const res = await apiRequest("/api/repos/restore", {
        method: "POST",
        body: JSON.stringify({ path: repoPath }),
      });
      if (res?.state) setSnapshot(res.state);
      showToast("Repositório restaurado na lista!", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleUpdateSettings = async (updates) => {
    try {
      const state = await apiRequest("/api/settings", {
        method: "PUT",
        body: JSON.stringify(updates),
      });
      setSnapshot(state);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleTestNotification = async () => {
    try {
      const res = await apiRequest("/api/notifications/test", { method: "POST" });
      showToast(res.message || "Teste enviado.", res.sent ? "success" : "error");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleRepoAction = async (repoId, action, label) => {
    setRepoBusy(repoId, action);
    try {
      const res = await apiRequest(`/api/repos/${repoId}/${action}`, { method: "POST" });
      showToast(res.message || `${label} concluído.`, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setRepoBusy(repoId, null);
    }
  };

  const handleCommit = async (repoId, message, pushAfter) => {
    setRepoBusy(repoId, "commit");
    try {
      const res = await apiRequest(`/api/repos/${repoId}/commit`, {
        method: "POST",
        body: JSON.stringify({ message, stage_all: true, push_after: pushAfter }),
      });
      showToast(res.message || "Commit criado!", "success");
      return true;
    } catch (err) {
      showToast(err.message, "error");
      return false;
    } finally {
      setRepoBusy(repoId, null);
    }
  };

  const handleGenerateCommit = async (repoId) => {
    setRepoBusy(repoId, "ai");
    try {
      const res = await apiRequest(`/api/repos/${repoId}/generate-commit`, {
        method: "POST",
      });
      showToast("Mensagem gerada por IA!", "success");
      return res.message;
    } catch (err) {
      showToast(err.message, "error");
      return null;
    } finally {
      setRepoBusy(repoId, null);
    }
  };

  const handleLoginGithub = async (payload) => {
    const body = typeof payload === "string" ? { token: payload, save_to_env: true } : payload;
    try {
      const state = await apiRequest("/api/account/login", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setSnapshot(state);
      showToast(`Sessão iniciada como @${state.account?.login}!`, "success");
      return { ok: true };
    } catch (err) {
      showToast(err.message, "error");
      return { ok: false, error: err.message };
    }
  };

  const handleRemoveSavedToken = async () => {
    try {
      const state = await apiRequest("/api/account/remove-saved-token", { method: "POST" });
      setSnapshot(state);
      showToast("Token salvo removido do .env.");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleLogoutGithub = async (clearGcm = false, removeSavedToken = false) => {
    try {
      const state = await apiRequest("/api/account/logout", {
        method: "POST",
        body: JSON.stringify({ clear_gcm: clearGcm, remove_saved_token: removeSavedToken }),
      });
      setSettingsOpen(false);
      setCloneOpen(false);
      setManageOpen(false);
      setDiffState(null);
      setPrMenu(null);
      setPrDrawer(null);
      setExpandedRepos({});
      setFocusedRepoId(null);
      setTimelineFilter("all");
      setMode("panel");
      setSnapshot(state);
      showToast(
        removeSavedToken
          ? "Sessão encerrada e token removido do .env."
          : "Sessão encerrada. Faça login para continuar."
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleUpdateAI = async (payload) => {
    try {
      const state = await apiRequest("/api/ai/settings", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      setSnapshot(state);
      showToast("Configuração de IA salva!", "success");
      return true;
    } catch (err) {
      showToast(err.message, "error");
      return false;
    }
  };

  const handleToggleStage = async (repoId, file) => {
    const endpoint = file.staged ? "unstage" : "stage";
    try {
      await apiRequest(`/api/repos/${repoId}/${endpoint}`, {
        method: "POST",
        body: JSON.stringify({ paths: [file.path], all: false }),
      });
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleOpenDiff = async (repoId, repoName, filePath, staged) => {
    setDiffState({ repoName, filePath, text: "", loading: true });
    try {
      const q = new URLSearchParams();
      if (filePath) q.set("path", filePath);
      if (staged) q.set("staged", "true");
      const res = await apiRequest(`/api/repos/${repoId}/diff?${q.toString()}`);
      setDiffState({ repoName, filePath, text: res.diff, loading: false });
    } catch (err) {
      setDiffState({ repoName, filePath, text: `Erro: ${err.message}`, loading: false });
    }
  };

  const switchWindowMode = (targetMode, focusRepoId = null) => {
    const bridge = getDesktopBridge();
    if (bridge) {
      bridge.set_mode(targetMode, focusRepoId);
    } else {
      apiRequest("/api/window/mode", {
        method: "POST",
        body: JSON.stringify({ mode: targetMode, focus_repo_id: focusRepoId }),
      }).catch(() => {});
    }
    if (targetMode === "panel" || targetMode === "taskbar") {
      setMode(targetMode);
      if (focusRepoId) {
        setFocusedRepoId(focusRepoId);
        setExpandedRepos((prev) => ({ ...prev, [focusRepoId]: true }));
        setTimelineFilter(focusRepoId);
      }
    }
  };

  const handleMinimize = () => getDesktopBridge()?.minimize_window();
  const handleHideTray = () => getDesktopBridge()?.hide_to_tray();
  const handleQuit = () => getDesktopBridge()?.quit_app();
  const handleOpenFolder = (repoId) => getDesktopBridge()?.open_repo_folder(repoId);
  const handleOpenRemote = (repoId) => getDesktopBridge()?.open_repo_remote(repoId);

  const handleOpenExternalUrl = (url) => {
    if (!url) return;
    const bridge = getDesktopBridge();
    if (bridge?.open_external_url) {
      bridge.open_external_url(url);
    } else {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  };

  const handleOpenPrDrawer = (repoId, repoName, pr) => {
    setPrMenu(null);
    setSettingsOpen(false);
    setCloneOpen(false);
    setManageOpen(false);
    setDiffState(null);
    setPrDrawer({ repoId, repoName, pr });
  };

  const handleOpenPrMenu = (event, repoId, repoName, pr) => {
    if (!pr) return;
    setPrMenu({ x: event.clientX, y: event.clientY, repoId, repoName, pr });
  };

  const handleMergePr = async (repoId, prNumber, mergeMethod = "merge", commitTitle = null, syncLocal = true) => {
    if (prBusy) return false;
    setPrBusy(true);
    setRepoBusy(repoId, "pr");
    try {
      const res = await apiRequest(`/api/repos/${repoId}/prs/${prNumber}/merge`, {
        method: "POST",
        body: JSON.stringify({
          merge_method: mergeMethod,
          commit_title: commitTitle || null,
          sync_local: syncLocal,
        }),
      });
      if (res?.state) setSnapshot(res.state);
      showToast(res?.message || `PR #${prNumber} mesclado com sucesso!`, "success");
      return true;
    } catch (err) {
      showToast(err.message, "error");
      return false;
    } finally {
      setPrBusy(false);
      setRepoBusy(repoId, null);
    }
  };

  const handleUpdatePrBranch = async (repoId, prNumber) => {
    if (prBusy) return false;
    setPrBusy(true);
    setRepoBusy(repoId, "pr");
    try {
      const res = await apiRequest(`/api/repos/${repoId}/prs/${prNumber}/update-branch`, {
        method: "POST",
      });
      if (res?.state) setSnapshot(res.state);
      showToast(res?.message || `Branch do PR #${prNumber} atualizada!`, "success");
      return true;
    } catch (err) {
      showToast(err.message, "error");
      return false;
    } finally {
      setPrBusy(false);
      setRepoBusy(repoId, null);
    }
  };

  const handleClosePr = async (repoId, prNumber) => {
    if (prBusy) return false;
    setPrBusy(true);
    setRepoBusy(repoId, "pr");
    try {
      const res = await apiRequest(`/api/repos/${repoId}/prs/${prNumber}/close`, {
        method: "POST",
      });
      if (res?.state) setSnapshot(res.state);
      showToast(res?.message || `PR #${prNumber} fechado.`, "info");
      return true;
    } catch (err) {
      showToast(err.message, "error");
      return false;
    } finally {
      setPrBusy(false);
      setRepoBusy(repoId, null);
    }
  };

  const handleFocusFirstPr = () => {
    const repoWithPr = repos.find((r) => (r.open_prs || []).length > 0);
    if (!repoWithPr) return;
    setFocusedRepoId(repoWithPr.id);
    setExpandedRepos((prev) => ({ ...prev, [repoWithPr.id]: true }));
    if (summary.open_prs_count === 1 && repoWithPr.open_prs.length === 1) {
      handleOpenPrDrawer(repoWithPr.id, repoWithPr.name, repoWithPr.open_prs[0]);
    }
  };

  const { authenticated, config, repos, timeline, account, ai, summary, logs } = snapshot;
  const isAuthed = Boolean(authenticated && account?.connected);

  const handleToggleTaskbarLock = () => {
    const bridge = getDesktopBridge();
    if (bridge?.toggle_taskbar_lock) {
      bridge.toggle_taskbar_lock(null);
    } else {
      handleUpdateSettings({ taskbar_locked: !config.taskbar_locked });
    }
  };

  const handleSnapTaskbar = () => {
    const bridge = getDesktopBridge();
    if (bridge?.snap_taskbar) {
      bridge.snap_taskbar();
    }
  };

  // Renderização compacta sobre a barra de tarefas (somente quando autenticado)
  if (isAuthed && mode === "taskbar") {
    return (
      <TaskbarBar
        repos={repos}
        isFetching={summary.is_fetching}
        locked={Boolean(config.taskbar_locked)}
        onFetchAll={handleFetchAll}
        onPullRepo={(rid) => handleRepoAction(rid, "pull", "Pull")}
        onExpandPanel={(rid) => switchWindowMode("panel", rid)}
        onToggleLock={handleToggleTaskbarLock}
        onSnapTaskbar={handleSnapTaskbar}
      />
    );
  }

  return (
    <div className="app-shell">
      <TitleBar
        connected={connected}
        authenticated={isAuthed}
        account={account}
        totalRepos={summary.total_repos}
        onSwitchTaskbar={() => switchWindowMode("taskbar")}
        onOpenSettings={() => {
          setCloneOpen(false);
          setManageOpen(false);
          if (settingsOpen && settingsTab === "general") {
            setSettingsOpen(false);
          } else {
            setSettingsTab("general");
            setSettingsOpen(true);
          }
        }}
        onOpenAccount={() => {
          setCloneOpen(false);
          setManageOpen(false);
          setSettingsTab("account");
          setSettingsOpen(true);
        }}
        onMinimize={handleMinimize}
        onHideTray={handleHideTray}
        onQuit={handleQuit}
      />

      {!isAuthed ? (
        <LoginScreen
          account={account}
          onLogin={handleLoginGithub}
          onRemoveSavedToken={handleRemoveSavedToken}
        />
      ) : (
        <>

      <div className="summary-bar">
        <div className="summary-stats">
          {summary.behind_repos > 0 ? (
            <button
              type="button"
              className="stat-pill compact behind"
              onClick={handlePullAll}
              title={`${summary.behind_commits} commit(s) novo(s) em ${summary.behind_repos} repositório(s) — Clique para baixar tudo (Pull All)`}
              aria-label="Baixar atualizações pendentes (Pull All)"
            >
              <ArrowDown size={11} /> {summary.behind_commits}
            </button>
          ) : (
            <span
              className="stat-icon-ok"
              title="Remoto em dia — todos os repositórios estão atualizados"
              aria-label="Remoto em dia"
            >
              <Check size={13} strokeWidth={2.6} />
            </span>
          )}
          {summary.dirty_repos > 0 && (
            <span
              className="stat-pill compact dirty"
              title={`${summary.dirty_repos} repositório(s) com alterações locais pendentes`}
              aria-label={`${summary.dirty_repos} alterado(s)`}
            >
              <span className="stat-dot" aria-hidden="true" /> {summary.dirty_repos}
            </span>
          )}
          {summary.ahead_repos > 0 && (
            <button
              type="button"
              className="stat-pill compact ahead"
              onClick={handlePushAll}
              disabled={pushingAll}
              title={`${summary.ahead_commits || summary.ahead_repos} commit(s) em ${summary.ahead_repos} projeto(s) — Clique para enviar tudo (Push All)`}
              aria-label="Enviar commits pendentes (Push All)"
            >
              {pushingAll ? <RefreshCw size={11} className="spin" /> : <ArrowUp size={11} />}
              {summary.ahead_repos}
            </button>
          )}
          {summary.open_prs_count > 0 && (
            <button
              type="button"
              className="stat-pill compact pr"
              onClick={handleFocusFirstPr}
              title={`${summary.open_prs_count} Pull Request(s) aberto(s) — clique para ver / dar Merge`}
              aria-label={`${summary.open_prs_count} Pull Request(s) aberto(s)`}
            >
              <GitPullRequest size={11} />
              {summary.open_prs_count}
            </button>
          )}
        </div>

        <div className="summary-btns">
          <button
            type="button"
            className="chip-btn summary-action-btn"
            onClick={handlePickFolder}
            title="Adicionar pasta local de projetos"
          >
            <FolderPlus size={11} /> Pasta
          </button>
          <button
            type="button"
            className="chip-btn summary-action-btn"
            onClick={() => {
              setSettingsOpen(false);
              setManageOpen(false);
              setCloneOpen(true);
            }}
            title="Buscar e clonar um repositório direto do GitHub"
          >
            <Github size={11} /> GitHub
          </button>
          <button
            type="button"
            className="chip-btn summary-action-btn"
            onClick={handleFetchAll}
            disabled={summary.is_fetching}
            title="Verificar atualizações em todos os repositórios (Fetch All)"
          >
            <RefreshCw size={11} className={summary.is_fetching ? "spin" : ""} /> Fetch
          </button>
          <button
            type="button"
            className="chip-btn summary-action-btn manage-btn"
            onClick={() => {
              setSettingsOpen(false);
              setCloneOpen(false);
              setManageOpen(true);
            }}
            title="Gerenciar e remover repositórios da lista (sem apagar arquivos do PC)"
          >
            <Trash2 size={11} /> Excluir
          </button>
        </div>
      </div>

      <main className="main-split">
        <section className="repos-section">
          <div className="section-header">
            <span>Repositórios ({repos.length})</span>
          </div>

          <div className="repos-scroll">
            {repos.length === 0 ? (
              <div className="empty-state">
                <p>
                  Escolha uma pasta com seus projetos Git locais ou importe um repositório
                  diretamente da sua conta do GitHub.
                </p>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "center" }}>
                  <button className="chip-btn primary" onClick={handlePickFolder}>
                    <FolderPlus size={13} /> Selecionar Pasta
                  </button>
                  <button
                    type="button"
                    className="chip-btn"
                    onClick={() => setCloneOpen(true)}
                  >
                    <Github size={13} /> Importar do GitHub
                  </button>
                </div>
              </div>
            ) : (
              repos.map((repo) => (
                <RepoCard
                  key={repo.id}
                  repo={repo}
                  expanded={Boolean(expandedRepos[repo.id])}
                  focused={focusedRepoId === repo.id}
                  busyAction={busyMap[repo.id]}
                  onToggleExpand={() => {
                    setFocusedRepoId(repo.id);
                    setExpandedRepos((prev) => ({ ...prev, [repo.id]: !prev[repo.id] }));
                  }}
                  onFetch={(rid) => handleRepoAction(rid, "fetch", "Fetch")}
                  onPull={(rid) => handleRepoAction(rid, "pull", "Pull")}
                  onPush={(rid) => handleRepoAction(rid, "push", "Push")}
                  onCommit={handleCommit}
                  onGenerateCommit={handleGenerateCommit}
                  onOpenDiff={handleOpenDiff}
                  onToggleStage={handleToggleStage}
                  onOpenFolder={handleOpenFolder}
                  onOpenRemote={handleOpenRemote}
                  onOpenPrDrawer={handleOpenPrDrawer}
                  onOpenPrMenu={handleOpenPrMenu}
                />
              ))
            )}
          </div>
        </section>

        <TimelineGraph
          commits={timeline}
          repos={repos}
          selectedRepoId={timelineFilter}
          onSelectRepo={setTimelineFilter}
          onOpenPrMenu={handleOpenPrMenu}
          onOpenPrDrawer={handleOpenPrDrawer}
        />
      </main>

      <footer className={`statusbar ${config.monitoring_paused ? "paused" : ""}`}>
        <div className="statusbar-left">
          <span>
            {config.monitoring_paused
              ? "Monitoramento pausado"
              : summary.is_fetching
              ? "Verificando GitHub..."
              : `Ativo · ciclo ${config.poll_interval_seconds}s`}
          </span>
        </div>
        <div className="statusbar-right">
          {summary.last_fetch_at && <span>Últ. sync {summary.last_fetch_at}</span>}
        </div>
      </footer>

      <DiffDrawer diffState={diffState} onClose={() => setDiffState(null)} />
      <PullRequestDrawer
        drawerState={prDrawer}
        busy={prBusy}
        onClose={() => setPrDrawer(null)}
        onMerge={handleMergePr}
        onUpdateBranch={handleUpdatePrBranch}
        onOpenExternal={handleOpenExternalUrl}
        onClosePr={handleClosePr}
      />
      <PullRequestMenu
        menu={prMenu}
        busy={prBusy}
        onClose={() => setPrMenu(null)}
        onViewDetails={handleOpenPrDrawer}
        onMerge={handleMergePr}
        onUpdateBranch={handleUpdatePrBranch}
        onOpenExternal={handleOpenExternalUrl}
        onClosePr={handleClosePr}
      />
      <ManageReposDrawer
        open={manageOpen}
        repos={repos}
        watchedFolders={config.watched_folders || []}
        ignoredRepos={config.ignored_repos || []}
        onClose={() => setManageOpen(false)}
        onRemoveRepo={handleRemoveRepo}
        onRestoreRepo={handleRestoreRepo}
        onAddFolder={handlePickFolder}
        onRemoveFolder={handleRemoveFolder}
        onOpenCloneGithub={() => {
          setManageOpen(false);
          setCloneOpen(true);
        }}
      />
      <CloneGithubDrawer
        open={cloneOpen}
        watchedFolders={config.watched_folders || []}
        onClose={() => setCloneOpen(false)}
        onCloned={(res) => {
          if (res?.state) setSnapshot(res.state);
          const name = res?.cloned?.name || "Repositório";
          showToast(`${name} clonado com sucesso!`, "success");
        }}
      />
      <SettingsDrawer
        open={settingsOpen}
        activeTab={settingsTab}
        onTabChange={setSettingsTab}
        config={config}
        account={account}
        ai={ai}
        logs={logs}
        onClose={() => setSettingsOpen(false)}
        onPickFolder={handlePickFolder}
        onRemoveFolder={handleRemoveFolder}
        onUpdateSettings={handleUpdateSettings}
        onTestNotification={handleTestNotification}
        onLoginGithub={async (tok) => (await handleLoginGithub(tok)).ok}
        onLogoutGithub={handleLogoutGithub}
        onUpdateAI={handleUpdateAI}
        onQuit={handleQuit}
      />
        </>
      )}

      {toast && <div className={`toast ${toast.kind}`}>{toast.message}</div>}
    </div>
  );
}

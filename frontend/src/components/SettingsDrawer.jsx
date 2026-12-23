import React, { useEffect, useState } from "react";
import {
  Bell,
  BellRing,
  ExternalLink,
  FolderPlus,
  Github,
  Globe,
  Info,
  KeyRound,
  LogOut,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";
import { apiRequest, getDesktopBridge } from "../lib/api.js";

const PROVIDER_META = {
  gemini: {
    defaultModel: "gemini-3.5-flash-lite",
    keyUrl: "https://aistudio.google.com/apikey",
    keyBtnLabel: "Gerar chave grátis no Google AI Studio",
    placeholder: "Cole sua chave Gemini (AIza...)",
  },
  groq: {
    defaultModel: "llama-3.3-70b-versatile",
    keyUrl: "https://console.groq.com/keys",
    keyBtnLabel: "Gerar chave grátis na Groq",
    placeholder: "Cole sua chave Groq (gsk_...)",
  },
  openai: {
    defaultModel: "gpt-4o-mini",
    keyUrl: "https://platform.openai.com/api-keys",
    keyBtnLabel: "Gerar chave na OpenAI",
    placeholder: "Cole sua chave OpenAI (sk-...)",
  },
  ollama: {
    defaultModel: "llama3.2",
    keyUrl: "https://ollama.com/download",
    keyBtnLabel: "Baixar Ollama (100% local / grátis)",
    placeholder: "",
  },
};

const FALLBACK_MODELS = {
  gemini: [{ id: "gemini-3.5-flash-lite", label: "gemini-3.5-flash-lite (recomendado)" }],
  groq: [{ id: "llama-3.3-70b-versatile", label: "llama-3.3-70b-versatile (recomendado)" }],
  openai: [{ id: "gpt-4o-mini", label: "gpt-4o-mini (recomendado)" }],
  ollama: [{ id: "llama3.2", label: "llama3.2" }],
};

export default function SettingsDrawer({
  open,
  activeTab,
  onTabChange,
  config,
  account,
  ai,
  logs,
  onClose,
  onPickFolder,
  onRemoveFolder,
  onUpdateSettings,
  onTestNotification,
  onLoginGithub,
  onLogoutGithub,
  onUpdateAI,
  onQuit,
}) {
  const [internalTab, setInternalTab] = useState("general");
  const tab = activeTab || internalTab;
  const setTab = (next) => {
    setInternalTab(next);
    if (onTabChange) onTabChange(next);
  };
  const [notifTesting, setNotifTesting] = useState(false);
  const [ghToken, setGhToken] = useState("");
  const [clearGcm, setClearGcm] = useState(false);
  const [removeSavedEnv, setRemoveSavedEnv] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [removingFolder, setRemovingFolder] = useState(null);

  const [aiProvider, setAiProvider] = useState(ai?.provider || "gemini");
  const [aiModel, setAiModel] = useState(ai?.model || "gemini-3.5-flash-lite");
  const [aiLang, setAiLang] = useState(ai?.language || "pt-BR");
  const [aiOllamaUrl, setAiOllamaUrl] = useState(ai?.ollama_url || "http://127.0.0.1:11434");
  const [aiKey, setAiKey] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  const [modelsList, setModelsList] = useState(FALLBACK_MODELS[ai?.provider || "gemini"]);
  const [modelsSource, setModelsSource] = useState("suggested");
  const [modelsNotice, setModelsNotice] = useState("");
  const [modelsLoading, setModelsLoading] = useState(false);
  const [appVersion, setAppVersion] = useState("0.2.0");

  useEffect(() => {
    if (!open || tab !== "about") return;
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.version) setAppVersion(String(data.version));
      })
      .catch(() => {});
  }, [open, tab]);

  const loadModels = async (targetProvider, overrideKey = "", overrideOllama = "") => {
    setModelsLoading(true);
    setModelsNotice("");
    try {
      const res = await apiRequest("/api/ai/models", {
        method: "POST",
        body: JSON.stringify({
          provider: targetProvider,
          api_key: overrideKey.trim() || undefined,
          ollama_url: targetProvider === "ollama" ? (overrideOllama || aiOllamaUrl).trim() : undefined,
        }),
      });
      const fetched = Array.isArray(res?.models) && res.models.length > 0
        ? res.models
        : FALLBACK_MODELS[targetProvider] || [];
      setModelsList(fetched);
      setModelsSource(res?.source || "suggested");
      setModelsNotice(res?.notice || "");
      // Se o modelo atual não existir na lista ao vivo do provedor, seleciona o primeiro disponível
      setAiModel((curr) => {
        if (fetched.some((m) => m.id === curr)) return curr;
        return fetched[0]?.id || PROVIDER_META[targetProvider]?.defaultModel || curr;
      });
    } catch (err) {
      setModelsList(FALLBACK_MODELS[targetProvider] || []);
      setModelsSource("suggested");
      setModelsNotice(err.message || "Não foi possível carregar os modelos.");
    } finally {
      setModelsLoading(false);
    }
  };

  const openProviderPage = (url) => {
    const bridge = getDesktopBridge();
    if (bridge?.open_external_url) {
      bridge.open_external_url(url);
    } else {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  };

  useEffect(() => {
    if (ai) {
      const p = ai.provider || "gemini";
      setAiProvider(p);
      setAiModel(ai.model || PROVIDER_META[p]?.defaultModel || "gemini-3.5-flash-lite");
      setAiLang(ai.language || "pt-BR");
      setAiOllamaUrl(ai.ollama_url || "http://127.0.0.1:11434");
    }
  }, [ai]);

  useEffect(() => {
    if (open && tab === "ai") {
      loadModels(aiProvider, aiKey, aiOllamaUrl);
    }
  }, [open, tab, aiProvider]);

  if (!open) return null;

  const folders = config?.watched_folders || [];

  const handleLogin = async () => {
    if (!ghToken.trim() || authBusy) return;
    setAuthBusy(true);
    const ok = await onLoginGithub({ token: ghToken.trim(), save_to_env: true });
    setAuthBusy(false);
    if (ok) setGhToken("");
  };

  const handleLogout = async () => {
    if (authBusy) return;
    setAuthBusy(true);
    await onLogoutGithub(clearGcm, removeSavedEnv);
    setAuthBusy(false);
  };

  const handleSaveAI = async () => {
    setAiBusy(true);
    const typedKey = aiKey.trim();
    const ok = await onUpdateAI({
      provider: aiProvider,
      model: aiModel.trim() || PROVIDER_META[aiProvider]?.defaultModel,
      language: aiLang,
      ollama_url: aiOllamaUrl.trim(),
      api_key: typedKey || undefined,
    });
    setAiBusy(false);
    if (ok) {
      setAiKey("");
      if (typedKey) {
        await loadModels(aiProvider, "", aiOllamaUrl);
      }
    }
  };

  const handleRemoveAIKey = async () => {
    setAiBusy(true);
    await onUpdateAI({ provider: aiProvider, remove_key: true });
    setAiBusy(false);
  };

  const openWindowsNotificationSettings = () => {
    const bridge = getDesktopBridge();
    if (bridge?.open_windows_notification_settings) {
      bridge.open_windows_notification_settings();
    }
  };

  const handleTestNotif = async () => {
    if (notifTesting || !onTestNotification) return;
    setNotifTesting(true);
    try {
      await onTestNotification();
    } finally {
      setNotifTesting(false);
    }
  };

  const notifEnabled = config?.notifications_enabled !== false;
  const groupSummary = Boolean(config?.notification_group_summary);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div className="drawer-tabs">
            <button
              type="button"
              className={`chip-btn drawer-tab-btn ${tab === "general" ? "primary" : ""}`}
              onClick={() => setTab("general")}
            >
              Geral
            </button>
            <button
              type="button"
              className={`chip-btn drawer-tab-btn ${tab === "notifications" ? "primary" : ""}`}
              onClick={() => setTab("notifications")}
            >
              <Bell size={11} /> Notificações
            </button>
            <button
              type="button"
              className={`chip-btn drawer-tab-btn ${tab === "account" ? "primary" : ""}`}
              onClick={() => setTab("account")}
            >
              <User size={11} /> Conta
            </button>
            <button
              type="button"
              className={`chip-btn drawer-tab-btn ${tab === "ai" ? "primary" : ""}`}
              onClick={() => setTab("ai")}
            >
              <Sparkles size={11} /> IA
            </button>
            <button
              type="button"
              className={`chip-btn drawer-tab-btn ${tab === "logs" ? "primary" : ""}`}
              onClick={() => setTab("logs")}
            >
              Logs ({logs?.length || 0})
            </button>
            <button
              type="button"
              className={`chip-btn drawer-tab-btn ${tab === "about" ? "primary" : ""}`}
              onClick={() => setTab("about")}
            >
              <Info size={11} /> Sobre
            </button>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} title="Fechar">
            <X size={15} />
          </button>
        </div>

        {tab === "general" && (
          <div className="drawer-body">
            <div className="setting-card">
              <div className="setting-row">
                <h4>Pastas monitoradas</h4>
                <button className="chip-btn primary" onClick={onPickFolder}>
                  <FolderPlus size={12} /> Adicionar
                </button>
              </div>
              {folders.length === 0 ? (
                <p style={{ fontSize: 11.5, color: "#71717a" }}>
                  Nenhuma pasta adicionada ainda. Adicione a pasta onde ficam seus repositórios.
                </p>
              ) : (
                folders.map((folder) => (
                  <div key={folder} className="folder-item">
                    <span className="folder-path" title={folder}>
                      {folder}
                    </span>
                    <button
                      type="button"
                      className="icon-btn danger"
                      title="Remover pasta da lista"
                      disabled={removingFolder === folder}
                      onClick={async () => {
                        setRemovingFolder(folder);
                        try {
                          await onRemoveFolder(folder);
                        } finally {
                          setRemovingFolder(null);
                        }
                      }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                ))
              )}
            </div>

            <div className="setting-card">
              <h4>Monitoramento e Alertas</h4>
              <div className="setting-row">
                <span>Intervalo de checagem</span>
                <select
                  className="filter-select"
                  value={config?.poll_interval_seconds || 45}
                  onChange={(e) =>
                    onUpdateSettings({ poll_interval_seconds: Number(e.target.value) })
                  }
                >
                  <option value={15}>15s</option>
                  <option value={30}>30s</option>
                  <option value={45}>45s</option>
                  <option value={60}>1 min</option>
                  <option value={120}>2 min</option>
                  <option value={300}>5 min</option>
                </select>
              </div>

              <div className="setting-row">
                <span>Notificações do Windows</span>
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <span className={`notif-status-pill ${notifEnabled ? "on" : "off"}`}>
                    {notifEnabled ? "Ativas" : "Desativadas"}
                  </span>
                  <button
                    type="button"
                    className="chip-btn"
                    style={{ padding: "2px 7px", fontSize: 10.5 }}
                    onClick={() => setTab("notifications")}
                  >
                    <Bell size={11} /> Configurar
                  </button>
                </div>
              </div>

              <label className="setting-row" style={{ cursor: "pointer" }}>
                <span>Fetch automático em segundo plano</span>
                <input
                  type="checkbox"
                  checked={Boolean(config?.auto_fetch_enabled)}
                  onChange={(e) =>
                    onUpdateSettings({ auto_fetch_enabled: e.target.checked })
                  }
                />
              </label>

              <label className="setting-row" style={{ cursor: "pointer" }}>
                <span>Pausar monitoramento</span>
                <input
                  type="checkbox"
                  checked={Boolean(config?.monitoring_paused)}
                  onChange={(e) =>
                    onUpdateSettings({ monitoring_paused: e.target.checked })
                  }
                />
              </label>

              <div className="setting-row">
                <span>Posição do Modo Barra</span>
                <select
                  className="filter-select"
                  value={config?.dock_position || "above"}
                  onChange={(e) =>
                    onUpdateSettings({ dock_position: e.target.value })
                  }
                >
                  <option value="above">Logo acima da barra</option>
                  <option value="overlay">Por cima da barra</option>
                </select>
              </div>

              <div className="setting-row">
                <span>Profundidade de busca</span>
                <select
                  className="filter-select"
                  value={config?.scan_depth || 2}
                  onChange={(e) =>
                    onUpdateSettings({ scan_depth: Number(e.target.value) })
                  }
                >
                  <option value={1}>1 nível</option>
                  <option value={2}>2 níveis</option>
                  <option value={3}>3 níveis</option>
                </select>
              </div>
            </div>

            <div className="setting-card">
              <h4>Encerrar Aplicativo</h4>
              <p style={{ fontSize: 11.5, color: "#a1a1aa" }}>
                O botão <strong>X</strong> encerra o GitWatch completamente. Para manter
                monitorando perto do relógio, use o ícone de <strong>relógio com seta</strong> na barra superior.
              </p>
              <button
                className="chip-btn"
                style={{ borderColor: "#ef4444", color: "#fca5a5" }}
                onClick={onQuit}
              >
                Encerrar GitWatch completamente
              </button>
            </div>
          </div>
        )}

        {tab === "notifications" && (
          <div className="drawer-body">
            <div className="setting-card">
              <div className="setting-row">
                <h4>Notificações do Windows</h4>
                <span className={`notif-status-pill ${notifEnabled ? "on" : "off"}`}>
                  {notifEnabled ? "Ativadas" : "Desativadas"}
                </span>
              </div>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Habilitar notificações nativas (Toast)</strong>
                  <span>Controle geral dos alertas exibidos na Central de Notificações do Windows.</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  checked={notifEnabled}
                  onChange={(e) =>
                    onUpdateSettings({ notifications_enabled: e.target.checked })
                  }
                />
              </label>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Avisos informativos dentro da janela</strong>
                  <span>Mostra o toast discreto no rodapé do GitWatch (erros continuam sempre visíveis).</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  checked={config?.in_app_toasts_enabled !== false}
                  onChange={(e) =>
                    onUpdateSettings({ in_app_toasts_enabled: e.target.checked })
                  }
                />
              </label>
            </div>

            <div className={`setting-card ${!notifEnabled ? "card-disabled" : ""}`}>
              <h4>Quando Notificar</h4>
              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Novos commits no GitHub</strong>
                  <span>Avisa quando o Fetch detecta atualizações remotas disponíveis para Pull.</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  disabled={!notifEnabled}
                  checked={config?.notify_on_remote_commits !== false}
                  onChange={(e) =>
                    onUpdateSettings({ notify_on_remote_commits: e.target.checked })
                  }
                />
              </label>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Alterações locais nos arquivos</strong>
                  <span>Avisa quando um projeto limpo recebe mudanças ou ganha mais arquivos pendentes.</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  disabled={!notifEnabled}
                  checked={Boolean(config?.notify_on_local_changes)}
                  onChange={(e) =>
                    onUpdateSettings({ notify_on_local_changes: e.target.checked })
                  }
                />
              </label>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Erros de sincronização</strong>
                  <span>Avisa em falhas de Fetch, Pull, Push ou Commit (com proteção anti-spam).</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  disabled={!notifEnabled}
                  checked={Boolean(config?.notify_on_errors)}
                  onChange={(e) =>
                    onUpdateSettings({ notify_on_errors: e.target.checked })
                  }
                />
              </label>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Confirmação de ações concluídas</strong>
                  <span>Avisa ao terminar Pull, Push, Pull All, Push All ou Commit &amp; Push.</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  disabled={!notifEnabled}
                  checked={Boolean(config?.notify_on_sync_actions)}
                  onChange={(e) =>
                    onUpdateSettings({ notify_on_sync_actions: e.target.checked })
                  }
                />
              </label>
            </div>

            <div className={`setting-card ${!notifEnabled ? "card-disabled" : ""}`}>
              <h4>Som, Duração e Controle de Spam</h4>

              <div className="setting-row">
                <span>Som da notificação</span>
                <select
                  className="filter-select"
                  disabled={!notifEnabled}
                  value={config?.notification_sound || "default"}
                  onChange={(e) =>
                    onUpdateSettings({ notification_sound: e.target.value })
                  }
                >
                  <option value="default">Padrão do Windows</option>
                  <option value="silent">Silencioso</option>
                  <option value="im">Mensagem (IM)</option>
                  <option value="mail">E-mail</option>
                  <option value="reminder">Lembrete</option>
                  <option value="sms">SMS</option>
                </select>
              </div>

              <div className="setting-row">
                <span>Duração na tela</span>
                <select
                  className="filter-select"
                  disabled={!notifEnabled}
                  value={config?.notification_duration || "short"}
                  onChange={(e) =>
                    onUpdateSettings({ notification_duration: e.target.value })
                  }
                >
                  <option value="short">Curta (~5s)</option>
                  <option value="long">Longa (~25s)</option>
                </select>
              </div>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Agrupar em um único aviso</strong>
                  <span>Se vários projetos atualizarem juntos, exibe apenas 1 notificação resumida.</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  disabled={!notifEnabled}
                  checked={groupSummary}
                  onChange={(e) =>
                    onUpdateSettings({ notification_group_summary: e.target.checked })
                  }
                />
              </label>

              <div className="setting-row">
                <span>Máx. avisos individuais por ciclo</span>
                <select
                  className="filter-select"
                  disabled={!notifEnabled || groupSummary}
                  value={config?.notification_max_per_cycle || 3}
                  onChange={(e) =>
                    onUpdateSettings({ notification_max_per_cycle: Number(e.target.value) })
                  }
                >
                  <option value={1}>1 aviso</option>
                  <option value={2}>2 avisos</option>
                  <option value={3}>3 avisos</option>
                  <option value={5}>5 avisos</option>
                  <option value={10}>10 avisos</option>
                </select>
              </div>

              <div className="setting-row">
                <span>Espera mínima por repo (cooldown)</span>
                <select
                  className="filter-select"
                  disabled={!notifEnabled}
                  value={config?.notification_cooldown_seconds || 60}
                  onChange={(e) =>
                    onUpdateSettings({ notification_cooldown_seconds: Number(e.target.value) })
                  }
                >
                  <option value={15}>15s</option>
                  <option value={30}>30s</option>
                  <option value={60}>1 min</option>
                  <option value={120}>2 min</option>
                  <option value={300}>5 min</option>
                  <option value={600}>10 min</option>
                </select>
              </div>

              <label className="notif-switch-row">
                <div className="notif-label-group">
                  <strong>Exibir ícone do GitWatch</strong>
                  <span>Mostra o ícone do app ao lado do texto da notificação no Windows.</span>
                </div>
                <input
                  type="checkbox"
                  className="toggle-switch"
                  disabled={!notifEnabled}
                  checked={config?.notification_show_icon !== false}
                  onChange={(e) =>
                    onUpdateSettings({ notification_show_icon: e.target.checked })
                  }
                />
              </label>
            </div>

            <div className="setting-card">
              <h4>Teste e Sistema Windows</h4>
              <p className="setting-hint">
                Dispare um teste agora para conferir o visual, a duração e o som escolhido.
                Se não aparecer nada, verifique o modo <strong>Não incomodar</strong> ou as
                permissões do Windows.
              </p>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="chip-btn primary"
                  style={{ flex: 1, justifyContent: "center" }}
                  onClick={handleTestNotif}
                  disabled={notifTesting}
                >
                  <BellRing size={12} />
                  {notifTesting ? "Enviando..." : "Testar notificação"}
                </button>
                <button
                  type="button"
                  className="chip-btn"
                  style={{ justifyContent: "center" }}
                  onClick={openWindowsNotificationSettings}
                  title="Abrir Configurações > Sistema > Notificações do Windows"
                >
                  <SlidersHorizontal size={12} /> Config. do Windows
                </button>
              </div>
              {!notifEnabled && (
                <p className="setting-hint" style={{ color: "#fbbf24" }}>
                  O teste envia um aviso pontual mesmo com as notificações desativadas, para
                  você validar som e aparência antes de ativar.
                </p>
              )}
            </div>
          </div>
        )}

        {tab === "account" && (
          <div className="drawer-body">
            <div className="setting-card">
              <h4>Conta GitHub Ativa</h4>
              <div className="account-card">
                {account?.avatar_url ? (
                  <img
                    className="account-avatar"
                    src={account.avatar_url}
                    alt={account.login || "GitHub"}
                  />
                ) : (
                  <div className="account-avatar-fallback">
                    <User size={18} />
                  </div>
                )}
                <div style={{ minWidth: 0, flex: 1 }}>
                  {account?.connected ? (
                    <>
                      <div style={{ fontWeight: 600 }}>
                        {account.name || account.login} (@{account.login})
                      </div>
                      <div style={{ fontSize: 11, color: "#a1a1aa" }}>
                        {account.mode === "env"
                          ? `Token salvo no .env local (${account.token_masked})`
                          : `Token ativo nesta sessão (${account.token_masked})`}
                      </div>
                    </>
                  ) : (
                    <>
                      <div style={{ fontWeight: 600 }}>
                        Sessão desconectada
                      </div>
                      <div style={{ fontSize: 11, color: "#a1a1aa" }}>
                        Nenhuma credencial armazenada no aplicativo.
                      </div>
                    </>
                  )}
                </div>
              </div>

              {account?.connected && (
                <>
                  {account?.has_saved_token && (
                    <label className="setting-row" style={{ cursor: "pointer", fontSize: 11.5 }}>
                      <span>Apagar também token salvo do arquivo .env</span>
                      <input
                        type="checkbox"
                        checked={removeSavedEnv}
                        onChange={(e) => setRemoveSavedEnv(e.target.checked)}
                      />
                    </label>
                  )}
                  <label className="setting-row" style={{ cursor: "pointer", fontSize: 11.5 }}>
                    <span>Limpar também cache do Git Credential Manager</span>
                    <input
                      type="checkbox"
                      checked={clearGcm}
                      onChange={(e) => setClearGcm(e.target.checked)}
                    />
                  </label>
                  <button
                    className="chip-btn"
                    style={{ borderColor: "#ef4444", color: "#fca5a5", justifyContent: "center" }}
                    onClick={handleLogout}
                    disabled={authBusy}
                  >
                    <LogOut size={12} /> Deslogar conta GitHub
                  </button>
                </>
              )}
            </div>

            <div className="setting-card">
              <h4>{account?.connected ? "Trocar de Conta GitHub" : "Conectar Conta GitHub"}</h4>
              <p style={{ fontSize: 11.3, color: "#a1a1aa" }}>
                Use um <strong>Personal Access Token (PAT)</strong> com permissão <code>repo</code>.
                O token é salvo localmente no arquivo <code>.env</code> (ignorado pelo{" "}
                <code>.gitignore</code>) e nunca é enviado para o GitHub.
              </p>
              <input
                type="password"
                className="text-input"
                placeholder="Cole o token (ghp_... ou github_pat_...)"
                value={ghToken}
                onChange={(e) => setGhToken(e.target.value)}
              />
              <button
                className="chip-btn primary"
                style={{ justifyContent: "center" }}
                onClick={handleLogin}
                disabled={!ghToken.trim() || authBusy}
              >
                <KeyRound size={12} /> {authBusy ? "Validando..." : "Validar e Trocar Conta"}
              </button>
            </div>
          </div>
        )}

        {tab === "ai" && (
          <div className="drawer-body">
            <div className="setting-card">
              <h4>Gerar Mensagem de Commit por IA</h4>
              <p style={{ fontSize: 11.3, color: "#a1a1aa" }}>
                Ativa o botão <strong>Generate</strong> dentro de cada projeto (igual ao Antigravity IDE).
                Cada usuário usa a própria chave — o <strong>Google Gemini</strong> e a{" "}
                <strong>Groq</strong> têm plano gratuito, e o <strong>Ollama</strong> roda 100% local.
              </p>

              <div className="setting-row">
                <span>Provedor</span>
                <select
                  className="filter-select"
                  value={aiProvider}
                  onChange={(e) => {
                    const next = e.target.value;
                    setAiProvider(next);
                    setAiKey("");
                    setAiModel(PROVIDER_META[next]?.defaultModel || "");
                    setModelsList(FALLBACK_MODELS[next] || []);
                    setModelsSource("suggested");
                    setModelsNotice("");
                  }}
                >
                  <option value="gemini">Google Gemini (Grátis)</option>
                  <option value="groq">Groq (Grátis)</option>
                  <option value="openai">OpenAI</option>
                  <option value="ollama">Ollama (Local / Grátis)</option>
                </select>
              </div>

              <div className="setting-row">
                <span>Idioma do commit</span>
                <select
                  className="filter-select"
                  value={aiLang}
                  onChange={(e) => setAiLang(e.target.value)}
                >
                  <option value="pt-BR">Português (PT-BR)</option>
                  <option value="en">Inglês (EN)</option>
                </select>
              </div>

              <div>
                <div style={{ fontSize: 11, color: "#a1a1aa", marginBottom: 4 }}>Modelo</div>
                <div style={{ display: "flex", gap: 4, alignItems: "center" }}>
                  <select
                    className="filter-select ai-model-select"
                    value={aiModel}
                    onChange={(e) => setAiModel(e.target.value)}
                  >
                    {!modelsList.some((m) => m.id === aiModel) && aiModel && (
                      <option value={aiModel}>{aiModel} (atual)</option>
                    )}
                    {modelsList.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    className="icon-btn"
                    title="Atualizar lista de modelos diretamente do provedor"
                    onClick={() => loadModels(aiProvider, aiKey, aiOllamaUrl)}
                    disabled={modelsLoading}
                  >
                    <RefreshCw size={13} className={modelsLoading ? "spin" : ""} />
                  </button>
                </div>
                <div
                  className={`ai-model-hint ${modelsSource === "live" ? "live" : ""}`}
                >
                  {modelsLoading
                    ? "Buscando modelos disponíveis..."
                    : modelsSource === "live"
                    ? `${modelsList.length} modelo(s) carregado(s) da API do provedor.`
                    : modelsNotice || "Exibindo modelos sugeridos."}
                </div>
              </div>

              <button
                type="button"
                className="chip-btn"
                style={{ justifyContent: "center" }}
                onClick={() => openProviderPage(PROVIDER_META[aiProvider]?.keyUrl)}
              >
                <ExternalLink size={12} />
                {PROVIDER_META[aiProvider]?.keyBtnLabel}
              </button>

              {aiProvider === "ollama" ? (
                <div>
                  <div style={{ fontSize: 11, color: "#a1a1aa", marginBottom: 4 }}>
                    URL Local do Ollama
                  </div>
                  <input
                    type="text"
                    className="text-input"
                    value={aiOllamaUrl}
                    onChange={(e) => setAiOllamaUrl(e.target.value)}
                    placeholder="http://127.0.0.1:11434"
                  />
                </div>
              ) : (
                <div>
                  <div style={{ fontSize: 11, color: "#a1a1aa", marginBottom: 4 }}>
                    Chave de API{" "}
                    {ai?.provider === aiProvider && ai?.key_configured
                      ? `(salva: ${ai.key_masked})`
                      : "(não configurada)"}
                  </div>
                  <input
                    type="password"
                    className="text-input"
                    placeholder={PROVIDER_META[aiProvider]?.placeholder}
                    value={aiKey}
                    onChange={(e) => setAiKey(e.target.value)}
                  />
                </div>
              )}

              <div style={{ display: "flex", gap: 6 }}>
                <button
                  className="chip-btn primary"
                  style={{ flex: 1, justifyContent: "center" }}
                  onClick={handleSaveAI}
                  disabled={aiBusy}
                >
                  <Sparkles size={12} /> {aiBusy ? "Salvando..." : "Salvar Configuração IA"}
                </button>
                {aiProvider !== "ollama" && ai?.provider === aiProvider && ai?.key_configured && (
                  <button
                    className="chip-btn"
                    style={{ borderColor: "#ef4444", color: "#fca5a5" }}
                    onClick={handleRemoveAIKey}
                    disabled={aiBusy}
                  >
                    Remover
                  </button>
                )}
              </div>

              <p style={{ fontSize: 10.7, color: "#71717a" }}>
                Privacidade: sua chave de IA é salva localmente no arquivo <code>.env</code>{" "}
                (ignorado pelo <code>.gitignore</code> — nunca enviado para o GitHub). Arquivos
                sensíveis (<code>.env</code>, <code>*.key</code>, <code>*.pem</code>,{" "}
                <code>credentials*</code>) são omitidos antes de enviar o diff.
              </p>
            </div>
          </div>
        )}

        {tab === "logs" && (
          <div className="drawer-body">
            {!logs || logs.length === 0 ? (
              <div className="empty-state">
                <p>Sem eventos registrados ainda.</p>
              </div>
            ) : (
              logs.map((entry, idx) => (
                <div key={idx} className={`log-line ${entry.level}`}>
                  <strong>{entry.time_short}</strong> [{entry.action}]
                  {entry.repo ? ` [${entry.repo}]` : ""} {entry.message}
                </div>
              ))
            )}
          </div>
        )}

        {tab === "about" && (
          <div className="drawer-body">
            <div className="setting-card about-hero-card">
              <div className="about-hero-top">
                <div className="about-logo-badge">
                  <Github size={22} />
                </div>
                <div className="about-hero-meta">
                  <div className="about-app-title">
                    <strong>GitWatch</strong>
                    <span className="about-version-pill">v{appVersion}</span>
                  </div>
                  <span className="about-app-sub">
                    Monitor Git multi-repositório portable para Windows
                  </span>
                </div>
              </div>
              <p className="setting-hint">
                Acompanhe vários projetos em tempo real, clone direto do GitHub, gere
                mensagens de commit com IA e receba notificações nativas do Windows em uma
                janela compacta ou sobre a barra de tarefas.
              </p>
            </div>

            <div className="setting-card">
              <h4>Desenvolvedor</h4>
              <div className="about-dev-row">
                <div>
                  <div className="about-dev-name">Filipe Ramos</div>
                  <div className="about-dev-handle">@filipe-p-ramos</div>
                </div>
              </div>
              <div className="about-links-grid">
                <button
                  type="button"
                  className="chip-btn about-link-btn"
                  onClick={() => openProviderPage("https://github.com/filipe-p-ramos")}
                >
                  <Github size={13} />
                  <span>Perfil no GitHub</span>
                  <ExternalLink size={11} style={{ marginLeft: "auto", opacity: 0.7 }} />
                </button>
                <button
                  type="button"
                  className="chip-btn about-link-btn"
                  onClick={() => openProviderPage("https://www.ramoslab.tec.br/")}
                >
                  <Globe size={13} />
                  <span>ramoslab.tec.br</span>
                  <ExternalLink size={11} style={{ marginLeft: "auto", opacity: 0.7 }} />
                </button>
                <button
                  type="button"
                  className="chip-btn about-link-btn"
                  onClick={() => openProviderPage("https://github.com/filipe-p-ramos/GitWatch")}
                >
                  <ExternalLink size={13} />
                  <span>Repositório GitWatch</span>
                  <ExternalLink size={11} style={{ marginLeft: "auto", opacity: 0.7 }} />
                </button>
              </div>
            </div>

            <div className="setting-card">
              <h4>Tecnologias</h4>
              <div className="about-tech-list">
                {["Python", "FastAPI", "WebSocket", "React", "Vite", "WebView2", "Windows"].map(
                  (tech) => (
                    <span key={tech} className="about-tech-chip">
                      {tech}
                    </span>
                  )
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

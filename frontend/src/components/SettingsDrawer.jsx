import React, { useEffect, useState } from "react";
import {
  FolderPlus,
  KeyRound,
  LogOut,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";

const PROVIDER_MODELS = {
  gemini: "gemini-3.5-flash-lite",
  groq: "llama-3.3-70b-versatile",
  openai: "gpt-4o-mini",
  ollama: "llama3.2",
};

export default function SettingsDrawer({
  open,
  config,
  account,
  ai,
  logs,
  onClose,
  onPickFolder,
  onRemoveFolder,
  onUpdateSettings,
  onLoginGithub,
  onLogoutGithub,
  onUpdateAI,
  onQuit,
}) {
  const [tab, setTab] = useState("general");
  const [ghToken, setGhToken] = useState("");
  const [clearGcm, setClearGcm] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);

  const [aiProvider, setAiProvider] = useState(ai?.provider || "gemini");
  const [aiModel, setAiModel] = useState(ai?.model || "gemini-3.5-flash-lite");
  const [aiLang, setAiLang] = useState(ai?.language || "pt-BR");
  const [aiOllamaUrl, setAiOllamaUrl] = useState(ai?.ollama_url || "http://127.0.0.1:11434");
  const [aiKey, setAiKey] = useState("");
  const [aiBusy, setAiBusy] = useState(false);

  useEffect(() => {
    if (ai) {
      setAiProvider(ai.provider || "gemini");
      setAiModel(ai.model || PROVIDER_MODELS[ai.provider] || "gemini-3.5-flash-lite");
      setAiLang(ai.language || "pt-BR");
      setAiOllamaUrl(ai.ollama_url || "http://127.0.0.1:11434");
    }
  }, [ai]);

  if (!open) return null;

  const folders = config?.watched_folders || [];

  const handleLogin = async () => {
    if (!ghToken.trim() || authBusy) return;
    setAuthBusy(true);
    const ok = await onLoginGithub(ghToken.trim());
    setAuthBusy(false);
    if (ok) setGhToken("");
  };

  const handleLogout = async () => {
    if (authBusy) return;
    setAuthBusy(true);
    await onLogoutGithub(clearGcm);
    setAuthBusy(false);
  };

  const handleSaveAI = async () => {
    setAiBusy(true);
    const ok = await onUpdateAI({
      provider: aiProvider,
      model: aiModel.trim() || PROVIDER_MODELS[aiProvider],
      language: aiLang,
      ollama_url: aiOllamaUrl.trim(),
      api_key: aiKey.trim() || undefined,
    });
    setAiBusy(false);
    if (ok) setAiKey("");
  };

  const handleRemoveAIKey = async () => {
    setAiBusy(true);
    await onUpdateAI({ provider: aiProvider, remove_key: true });
    setAiBusy(false);
  };

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
            <button
              className={`chip-btn ${tab === "general" ? "primary" : ""}`}
              onClick={() => setTab("general")}
            >
              Geral
            </button>
            <button
              className={`chip-btn ${tab === "account" ? "primary" : ""}`}
              onClick={() => setTab("account")}
            >
              <User size={11} /> Conta
            </button>
            <button
              className={`chip-btn ${tab === "ai" ? "primary" : ""}`}
              onClick={() => setTab("ai")}
            >
              <Sparkles size={11} /> IA
            </button>
            <button
              className={`chip-btn ${tab === "logs" ? "primary" : ""}`}
              onClick={() => setTab("logs")}
            >
              Logs ({logs?.length || 0})
            </button>
          </div>
          <button className="icon-btn" onClick={onClose} title="Fechar">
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
                      className="icon-btn danger"
                      title="Remover pasta"
                      onClick={() => onRemoveFolder(folder)}
                    >
                      <Trash2 size={12} />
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

              <label className="setting-row" style={{ cursor: "pointer" }}>
                <span>Notificações nativas do Windows</span>
                <input
                  type="checkbox"
                  checked={Boolean(config?.notifications_enabled)}
                  onChange={(e) =>
                    onUpdateSettings({ notifications_enabled: e.target.checked })
                  }
                />
              </label>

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
                Clicar no <strong>X</strong> apenas minimiza para a bandeja perto do relógio.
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
                        Token no cofre do Windows ({account.token_masked})
                      </div>
                    </>
                  ) : (
                    <>
                      <div style={{ fontWeight: 600 }}>
                        Usando login do sistema (Git/SSH)
                      </div>
                      <div style={{ fontSize: 11, color: "#a1a1aa" }}>
                        {account?.system_git_name
                          ? `${account.system_git_name} ${account.system_git_email ? `<${account.system_git_email}>` : ""}`
                          : "Nenhum autor global detectado"}
                      </div>
                    </>
                  )}
                </div>
              </div>

              {account?.connected && (
                <>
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
                O token é salvo <strong>criptografado no Cofre do Windows</strong> (nunca em texto puro
                na pasta do app — ideal para compartilhar o GitWatch com amigos).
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
                <KeyRound size={12} /> {authBusy ? "Validando..." : "Validar e Conectar Conta"}
              </button>
              <p style={{ fontSize: 10.8, color: "#71717a" }}>
                Se não quiser logar aqui, pode deixar deslogado: o app reaproveita automaticamente
                o login do seu Git Credential Manager ou chave SSH.
              </p>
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
                    setAiModel(PROVIDER_MODELS[next] || "");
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
                <input
                  type="text"
                  className="text-input"
                  value={aiModel}
                  onChange={(e) => setAiModel(e.target.value)}
                  placeholder={PROVIDER_MODELS[aiProvider]}
                />
              </div>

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
                    placeholder={
                      aiProvider === "gemini"
                        ? "Chave grátis em aistudio.google.com/apikey"
                        : "Cole sua API Key"
                    }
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
                Privacidade: arquivos sensíveis (<code>.env</code>, <code>*.key</code>,{" "}
                <code>*.pem</code>, <code>credentials*</code>) são omitidos automaticamente
                antes de enviar o diff para a nuvem.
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
      </div>
    </div>
  );
}

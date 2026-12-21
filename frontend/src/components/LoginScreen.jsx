import React, { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ExternalLink,
  KeyRound,
  Lock,
  ShieldCheck,
  Trash2,
  User,
  UserPlus,
} from "lucide-react";
import { getDesktopBridge } from "../lib/api.js";

export default function LoginScreen({ account, onLogin, onRemoveSavedToken }) {
  const hasSaved = Boolean(account?.has_saved_token);
  const [showTokenForm, setShowTokenForm] = useState(!hasSaved);
  const prevHasSavedRef = useRef(hasSaved);
  const [token, setToken] = useState("");
  const [saveToEnv, setSaveToEnv] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Sincroniza a visão inicial quando o estado do token salvo chega/muda via WebSocket
  useEffect(() => {
    if (hasSaved !== prevHasSavedRef.current) {
      prevHasSavedRef.current = hasSaved;
      setShowTokenForm(!hasSaved);
    }
  }, [hasSaved]);

  const savedDisplayName =
    account?.saved_name || (account?.saved_login ? `@${account.saved_login}` : "Conta GitHub salva");
  const savedHandle = account?.saved_login
    ? `@${account.saved_login}`
    : `Token ${account?.saved_token_masked || "••••"}`;

  const handleSubmitToken = async (e) => {
    e.preventDefault();
    const cleaned = token.trim();
    if (!cleaned || busy) return;
    setError("");
    setBusy(true);
    const res = await onLogin({ token: cleaned, use_saved: false, save_to_env: saveToEnv });
    setBusy(false);
    if (res?.ok) {
      setToken("");
    } else {
      setError(res?.error || "Não foi possível validar o token no GitHub.");
    }
  };

  const handleLoginSaved = async () => {
    if (busy) return;
    setError("");
    setBusy(true);
    const res = await onLogin({ use_saved: true, save_to_env: false });
    setBusy(false);
    if (!res?.ok) {
      setError(res?.error || "Token salvo inválido ou expirado.");
    }
  };

  const handleForgetSaved = async () => {
    if (busy) return;
    setError("");
    setBusy(true);
    await onRemoveSavedToken?.();
    setBusy(false);
    setShowTokenForm(true);
  };

  const handleOpenTokenPage = () => {
    const bridge = getDesktopBridge();
    if (bridge?.open_github_token_page) {
      bridge.open_github_token_page();
    } else {
      window.open(
        "https://github.com/settings/tokens/new?scopes=repo,read:user&description=GitWatch",
        "_blank",
        "noopener,noreferrer"
      );
    }
  };

  // Tela 1: Conta salva (estilo escolha de conta / login rápido)
  if (hasSaved && !showTokenForm) {
    return (
      <div className="login-screen">
        <div className="login-card">
          <div className="login-icon-wrap">
            <Lock size={20} color="#3794ff" />
          </div>
          <h2 className="login-title">Bem-vindo ao GitWatch</h2>
          <p className="login-subtitle">Selecione a conta para iniciar sua sessão.</p>

          <div className="saved-account-card">
            {account?.saved_avatar_url ? (
              <img
                src={account.saved_avatar_url}
                alt={savedDisplayName}
                className="saved-account-avatar"
              />
            ) : (
              <div className="saved-account-avatar-fallback">
                <User size={20} />
              </div>
            )}
            <div className="saved-account-info">
              <div className="saved-account-name" title={savedDisplayName}>
                {savedDisplayName}
              </div>
              <div className="saved-account-handle" title={savedHandle}>
                {savedHandle}
              </div>
            </div>
            <button
              type="button"
              className="icon-btn danger"
              title="Esquecer conta salva (remover do .env)"
              onClick={handleForgetSaved}
              disabled={busy}
            >
              <Trash2 size={13} />
            </button>
          </div>

          {error && <div className="login-error">{error}</div>}

          <button
            type="button"
            className="chip-btn primary login-submit"
            onClick={handleLoginSaved}
            disabled={busy}
          >
            {busy ? "Entrando..." : "Entrar"}
          </button>

          <button
            type="button"
            className="chip-btn login-helper-btn"
            onClick={() => {
              setError("");
              setShowTokenForm(true);
            }}
            disabled={busy}
          >
            <UserPlus size={13} />
            Entrar com outra conta
          </button>

          <div className="login-security-note">
            <ShieldCheck size={13} style={{ flexShrink: 0, color: "#22c55e" }} />
            <span>
              Credenciais salvas apenas no <code>.env</code> local (ignorado pelo Git).
            </span>
          </div>
        </div>
      </div>
    );
  }

  // Tela 2: Formulário limpo para informar token de outra/nova conta
  return (
    <div className="login-screen">
      <form className="login-card" onSubmit={handleSubmitToken}>
        {hasSaved && (
          <button
            type="button"
            className="login-back-btn"
            onClick={() => {
              setError("");
              setShowTokenForm(false);
            }}
          >
            <ArrowLeft size={13} />
            Voltar para {account?.saved_name || account?.saved_login || "conta salva"}
          </button>
        )}

        <div className="login-icon-wrap">
          <KeyRound size={20} color="#3794ff" />
        </div>
        <h2 className="login-title">Entrar com outra conta</h2>
        <p className="login-subtitle">
          Cole seu <strong>Personal Access Token (PAT)</strong> do GitHub com permissão{" "}
          <code>repo</code>.
        </p>

        <div className="login-field">
          <label htmlFor="gh-pat-input">Token de Acesso (GitHub)</label>
          <input
            id="gh-pat-input"
            type="password"
            className="text-input"
            placeholder="ghp_... ou github_pat_..."
            value={token}
            onChange={(e) => setToken(e.target.value)}
            autoFocus
            autoComplete="off"
          />
        </div>

        <label className="login-checkbox">
          <input
            type="checkbox"
            checked={saveToEnv}
            onChange={(e) => setSaveToEnv(e.target.checked)}
          />
          <span>
            Lembrar esta conta neste computador (<code>.env</code> local)
          </span>
        </label>

        {error && <div className="login-error">{error}</div>}

        <button
          type="submit"
          className="chip-btn primary login-submit"
          disabled={!token.trim() || busy}
        >
          {busy ? "Validando no GitHub..." : "Entrar"}
        </button>

        <button
          type="button"
          className="chip-btn login-helper-btn"
          onClick={handleOpenTokenPage}
        >
          <ExternalLink size={12} />
          Gerar novo Token no GitHub
        </button>

        <div className="login-security-note">
          <ShieldCheck size={13} style={{ flexShrink: 0, color: "#22c55e" }} />
          <span>
            O <code>.env</code> é bloqueado pelo <code>.gitignore</code> — nenhuma credencial vai
            para o GitHub ao compartilhar o projeto.
          </span>
        </div>
      </form>
    </div>
  );
}

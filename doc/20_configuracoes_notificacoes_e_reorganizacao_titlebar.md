# Memorial Técnico — Marco 20: Configurações Completas de Notificações e Reorganização da Barra Superior

## 1. Objetivo e Motivação
1. **Notificações do Windows:** Anteriormente, apenas o checkbox genérico `notifications_enabled` existia escondido na aba **Geral**, enquanto `notify_on_local_changes` existia no `config.json` mas não era disparado pelo `MonitorService`, e parâmetros nativos do `winotify` (som, duração, ícone) estavam fixos no código.
2. **Ordem da barra superior (`TitleBar`):** O cabeçalho exibia `GitWatch` → `N projeto(s)` → `@usuario` → `Sincronizar` → `Pasta` → `Barra` → `Configurações` → `Sair`, ficando apertado e fora da ordem desejada pelo usuário.

## 2. Alterações no Backend
- **`backend/core/config.py`**: Adicionadas novas chaves em `DEFAULT_CONFIG` (mantendo `notifications_enabled` e `notify_on_local_changes` no nível raiz para retrocompatibilidade):
  - `notify_on_remote_commits` (`True`)
  - `notify_on_errors` (`False`)
  - `notify_on_sync_actions` (`False`)
  - `notification_sound` (`"default"` | `"silent"` | `"im"` | `"mail"` | `"reminder"` | `"sms"`)
  - `notification_duration` (`"short"` | `"long"`)
  - `notification_show_icon` (`True`)
  - `notification_group_summary` (`False`)
  - `notification_max_per_cycle` (`1..10`, padrão `3`)
  - `notification_cooldown_seconds` (`15..600`, padrão `60`)
  - `in_app_toasts_enabled` (`True`)
- **`backend/schemas/models.py`**: Validação estrita (Pydantic `Literal` e `Field(ge=..., le=...)`) adicionada ao `SettingsUpdateRequest`.
- **`backend/desktop/tray.py`**: Adicionado `ensure_toast_png_file()` para gerar `assets/gitwatch_toast.png` (`128×128`) garantindo ícone confiável no Toast do Windows 10/11.
- **`backend/desktop/notifications.py`**:
  - Suporte completo a `sound`, `duration`, `show_icon`, `icon_path` e `tag`.
  - Quando `sound == "silent"`, não chama `set_audio()` para que o `winotify` emita `<audio silent="true" />`.
  - **Segurança (OWASP / Injection):** Adicionados `_escape_ps_cdata()` (neutraliza `]]>`, `` ` ``, `$` e `"`) e `_sanitize_tag()` (allowlist alfanumérica) para prevenir *XML/CDATA Breakout* e *PowerShell String Injection* no template interno do `winotify`.
- **`backend/services/monitor_service.py`**:
  - Criados `_notification_options()`, `_dispatch_toast()` e `_notify_error_throttled()`.
  - Implementado alerta real de **alterações locais** no `_watch_loop` (transição limpo→alterado ou aumento de pendências com cooldown anti-spam por repositório).
  - Suporte a **agrupamento em um único aviso**, **limite máximo por ciclo**, **notificação de erros** (com cooldown no fetch automático) e **confirmação de Pull/Push/Commit & Push**.
  - Criado `action_test_notification()` para disparo manual de teste com as preferências atuais.
  - Estado de cooldown (`_local_notify_last`, `_error_notify_last`, `_prev_dirty_counts`) limpo no logout.
- **`backend/routes/api.py`**: Adicionada rota autenticada `POST /api/notifications/test`.
- **`backend/launcher.py`**:
  - Geração automática de `assets/gitwatch_toast.png` no boot.
  - `_handle_notify()` encaminha `sound`, `duration`, `show_icon`, `icon_path` e `tag`.
  - Adicionado `open_windows_notification_settings()` usando URI constante `ms-settings:notifications` (sem input externo).

## 3. Alterações no Frontend
- **`frontend/src/components/TitleBar.jsx`**:
  - Nova ordem limpa da esquerda para a direita: **`● GitWatch`** → **`Barra`** → *(espaço flexível arrastável)* → **`@usuario`** (clicável para abrir aba **Conta**) → **`Sincronizar (Fetch)`** → **`Adicionar Pasta`** → **`Configurações`** → **`Deslogar`** → `|` → **`Minimizar`** → **`Ocultar na bandeja`**.
  - Removido o texto redundante `N projeto(s)` da barra estreita (mantido no `title` tooltip e no cabeçalho de `REPOSITÓRIOS`).
- **`frontend/src/components/SettingsDrawer.jsx`**:
  - Nova aba dedicada **`Notificações`** (ícone `Bell`) entre **Geral** e **Conta**, contendo toggle switches estilizados para todas as opções suportadas (chave mestra, avisos internos, 4 eventos, som, duração, agrupamento, máx. por ciclo, cooldown, ícone, botão **Testar notificação** e atalho **Config. do Windows**).
  - Aba **Geral** agora exibe o status (`Ativas`/`Desativadas`) com botão **Configurar** que leva direto à aba **Notificações**.
  - Suporte a `activeTab` / `onTabChange` controlados pelo `App.jsx`.
- **`frontend/src/App.jsx`**:
  - Estado `settingsTab` para abrir diretamente em **Conta** (clicando no `@usuario`) ou **Notificações**.
  - `showToast()` respeita `in_app_toasts_enabled` para mensagens informativas, mantendo erros sempre visíveis.
  - Handler `handleTestNotification()` conectado a `POST /api/notifications/test`.
- **`frontend/src/styles.css`**:
  - Estilos da nova barra superior (`.titlebar-brand`, `.titlebar-barra-btn`, `.titlebar-drag-spacer`, `.titlebar-divider`), abas compactas (`.drawer-tabs`, `.drawer-tab-btn`), pills de status e `.toggle-switch`.

## 4. Validação
- `py_compile` aprovado em todos os módulos Python alterados.
- Testes automatizados de validação Pydantic (rejeitando valores fora dos limites e som inválido), sanitização XML/PowerShell, criação de `assets/gitwatch_toast.png`, rota `/api/notifications/test` e regras de `_dispatch_toast`.
- `npm run build` concluído com sucesso (`frontend/dist/` atualizado).

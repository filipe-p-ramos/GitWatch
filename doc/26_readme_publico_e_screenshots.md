# Memorial Técnico — Marco 26: README Público e Capturas de Tela Higienizadas

## 1. Objetivo e Motivação
Preparar a página inicial do repositório no GitHub para ficar apresentável, clara e segura ao se tornar pública:
- Explicar claramente que `GitWatch.exe` **não** é versionado no Git (por segurança/transparência), sendo compilado localmente em `< 1s` na primeira execução do `iniciar.bat`.
- Adicionar capturas de tela reais do aplicativo com **ofuscamento (Gaussian Blur duplo)** nos nomes e mensagens de commit de projetos privados.
- Remover duplicidades e informações desatualizadas do `README.md`.

## 2. Alterações Realizadas
- **`assets/screenshots/painel-principal.png`** (`459×814`):
  - Captura atualizada do painel principal (`465px` de largura lógica, barra de resumo compactada em 1 linha).
  - Aplicado blur duplo via Pillow (`GaussianBlur(radius=5)`) sobre os 4 projetos privados na lista e sobre todas as 12 linhas privadas na timeline, mantendo o próprio `GitWatch` nítido e preservando a estética original.
- **`assets/screenshots/notificacoes.png`** (`464×810`):
  - Captura da aba dedicada de **Notificações** (sem dados privados).
- **`README.md`**:
  - Reescrito com cabeçalho centralizado, ícone, badges, galeria lado a lado, instruções claras de primeira execução (`iniciar.bat` → gera `GitWatch.exe`), pré-requisitos, resumo de recursos atualizado, exemplo de `.env`, resumo de segurança e árvore de diretórios.

## 3. Validação
- Revisão visual direta de `assets/screenshots/painel-principal.png` confirmando que nenhum nome ou mensagem de repositório privado permanece legível.
- Nota: a alteração de visibilidade do repositório para **Public** no GitHub deve ser feita manualmente pelo proprietário (ou via `gh` CLI/MCP GitHub, não disponíveis neste ambiente).

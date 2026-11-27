# LIA — Personal Generative AI | 6.0 base
Aplicação web privada de uma pessoa, para GitHub Codespaces. Usa Ollama de verdade, sem API generativa paga. O Codespaces é um servidor remoto com cotas de uso; não funciona sem internet no navegador. Nunca torne a porta pública.

## Instalação no Codespaces
1. Crie um repositório **privado**, extraia o ZIP e envie os arquivos (incluindo `.devcontainer` e `.gitignore`). Abra um Codespace.
2. No terminal, na pasta que contém `app.py`, execute:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   bash iniciar_lia.sh
   ```
   O instalador oficial baixa o Ollama; leia o script se quiser verificar antes de executar. O comando inicial baixa Llama 3.2 1B e inicia FastAPI.
3. Na aba PORTS, mantenha 8000 **Private**, abra no navegador. Crie uma senha forte e exclusiva (mínimo 10 caracteres). Nunca encaminhe a porta 11434. Não publique a aplicação sem revisão de segurança.
4. Em outro terminal, para os demais modelos:
   ```bash
   bash instalar_modelos.sh leve
   bash instalar_modelos.sh visao
   ```
   Ou `bash instalar_modelos.sh completo` (mais RAM e disco). No menu Configurações, clique Atualizar modelos.
5. Opcional: `bash instalar_voz.sh` e reinicie o servidor. A primeira instalação usa internet para os pesos. Piper é local no servidor; a voz de exemplo não garante voz feminina. Você pode definir `LIA_PIPER_VOICE` para outro arquivo ONNX português compatível (e seu JSON adjacente). O reconhecimento usa Whisper tiny, em blocos de 4,5 segundos; há atraso e não é conversa full-duplex. O microfone deve ser autorizado e ativado manualmente antes de dizer LIA. A voz não autentica identidade.

## Como usar
- Digite ou diga “LIA, ativar Llama”, “LIA, ativar modo programadora”, “LIA, ativar DeepSeek”, “LIA, que horas são?”, “LIA, abrir notícias”. Os modelos precisam estar instalados. Selecione automático para heurística de roteamento; imagens usam Gemma.
- Chat: respostas progressivas, botão Parar, histórico persistente, copiar respostas. Memória: adicione, edite, apague fatos manualmente. Agenda: tarefas, horários e status (sem notificação em segundo plano).
- Câmera: permita acesso, capture uma imagem e escreva sua pergunta; zoom e rotação manuais. Também é possível anexar imagens.
- Código: editor de texto, salvar arquivos no espaço `.data/workspace`, analisar ZIP (amostras limitadas), enviar conteúdo ao modelo e copiar código. Não executa código nem modifica o repositório automaticamente. Não carregue arquivos com segredos.
- Conexões: atalhos para sites oficiais, não integra contas nem lê mensagens. Use navegador autenticado para cada site. Para celular, abra o endereço privado do Codespace no navegador com a mesma conta GitHub, se permitido, e faça login na LIA. Codespace deve estar ativo; não é hospedagem permanente.
- Notícias: RSS consultado sob demanda; a disponibilidade das fontes depende da internet. Modo privacidade encerra captura e voz, mas não desconecta o navegador do Codespace nem bloqueia toda rede do servidor.

## Estado real desta entrega
Implementado: servidor FastAPI, autenticação por senha e inatividade, chat Ollama streaming, seleção de modelos e modos, memória/histórico SQLite, UI responsiva com esfera de partículas projetadas em 3D (Canvas, não Three.js), temas, janelas flutuantes, agenda, notícias, câmera e anexos, editor simples, ZIP textual, configuração de voz opcional e manifest web.
Parcial: voz contínua por blocos, PWA (manifest, sem cache offline), visão por Gemma após instalar, privacidade de interface, modo automático por palavras-chave. Modelo mantém contexto recente e fatos manuais, não busca semântica.
Não implementado: reconhecimento facial/Windows Hello, duas palmas, gestos por MediaPipe, interrupção por voz enquanto gera, Francisca, Monaco, geração de imagens, OCR dedicado, gráficos interativos, integração real Gmail/Drive/GitHub/redes sociais, agenda com alertas, controle do PC físico, execução isolada de testes, instalação desktop e inicialização automática. Não são simulados como se estivessem funcionando. São etapas futuras.

## Segurança e dados
SQLite, senha com scrypt e salt, cookie de sessão assinado, limite básico de tentativas, porta privada, confirmação para gravações/exclusões. Os dados ficam em `.data` no Codespace, não no computador. Banco não é criptografado; não guarde dados altamente sensíveis. A exclusão do Codespace pode apagar seus dados. Faça backup privado se necessário. Este é um protótipo e não passou por auditoria de segurança. Não exponha na internet.

## Testes
`python -m unittest discover -s tests` após instalar requirements. Testes usam banco temporário e não precisam de Ollama. Câmera, microfone, modelos, RSS e navegador precisam de testes reais no seu Codespace.

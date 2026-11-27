# LIA para Chromebook

## Opção 1 — Codespaces (recomendada para Chromebooks leves)
Extraia o ZIP, envie o conteúdo da pasta LIA para um repositório privado e abra um Codespace. No terminal, instale Ollama conforme README.md e execute `bash iniciar_lia.sh`. Abra a porta 8000 PRIVADA em uma aba do Chrome (não no painel de prévia). Entre na LIA. Use o botão Instalar app quando disponível ou menu do Chrome > Transmitir, salvar e compartilhar > Instalar página como aplicativo (nomes podem variar). O aplicativo aparece no inicializador do ChromeOS. O Codespace deve estar ativo; pode ser necessário reabri-lo e executar o servidor novamente. A URL muda se criar outro Codespace. O GitHub pode cobrar por uso além da cota.

## Opção 2 — Linux do Chromebook (sem servidor remoto)
Disponibilidade depende do modelo e de regras do administrador. Em Configurações do ChromeOS, procure Ambiente de desenvolvimento Linux. Se disponível, ative. No app Arquivos, copie a pasta LIA para Arquivos do Linux. No terminal Linux:

```
sudo apt update
sudo apt install -y python3 python3-venv curl
cd ~/LIA
curl -fsSL https://ollama.com/install.sh | sh
bash iniciar_lia.sh
```

Abra http://localhost:8000 no Chrome e instale como aplicativo. Mantenha o terminal e o servidor ativos. A porta 11434 não deve ser publicada. Comece com llama3.2:1b; a velocidade depende da RAM, arquitetura e CPU. O download inicial requer internet. Modelos e voz não foram testados em hardware ChromeOS. Veja README.md para voz e modelos adicionais. Não há inicialização automática do servidor. Se o Chrome não oferecer instalação, use um atalho para a página.

## Privacidade e limites
A PWA não armazena conversas nem respostas privadas no cache do navegador. O servidor continua necessário, mesmo com o ícone instalado. No Linux local, a IA pode funcionar offline depois dos downloads; notícias e redes sociais exigem internet. A câmera e o microfone dependem de permissões do Chrome. Reconhecimento facial, gestos avançados e geração de imagens permanecem pendentes da versão original. Redes sociais são atalhos, não integração de mensagens. Não é um APK Android.

## Etapa 2 — Trocar a IA durante a conversa

1. Com a LIA em execução, abra outro terminal no mesmo Linux e entre na pasta LIA. Baixe um segundo modelo com `ollama pull qwen3:1.7b`. Em Configurações na LIA, clique em **Atualizar modelos**. O símbolo ✓ indica um modelo instalado.
2. Para usar o microfone, execute `bash instalar_voz.sh` nessa pasta e reinicie a LIA. A primeira instalação baixa os recursos de voz. Clique no microfone e permita o acesso.
3. Diga **“LIA, modo IA Qwen”**. Aguarde a confirmação e faça a próxima pergunta. Para voltar, diga **“LIA, usar Llama”**. Os mesmos comandos funcionam por texto. Uma troca para modelo ausente mostra o comando de instalação e mantém a seleção anterior.
4. Experimente dizer **“Meu projeto se chama Aurora”**, trocar de modelo e perguntar **“Como se chama meu projeto?”**. A conversa recente acompanha a troca.


## Etapa 4 — Voz local e duas palmas

No terminal Linux, dentro da pasta LIA, execute `bash instalar_voz.sh` com internet para instalar a voz brasileira Faber do Piper e o modelo de reconhecimento do Whisper. Em seguida, inicie a LIA com `bash iniciar_lia.sh`. Depois dos downloads, a transcrição e a síntese usam os arquivos locais.

No modo pessoal, clique no microfone e permita o acesso no Chrome. Diga “LIA, que horas são?” ou bata duas palmas curtas, com quase meio segundo entre elas. Quando aparecer “Duas palmas detectadas”, fale normalmente e faça uma pausa ao terminar. A LIA continua aceitando pedidos de voz até você desligar o microfone. A detecção depende do volume e do ruído do ambiente.

O botão Ler reproduz uma resposta também quando o microfone está desligado. O botão Parar interrompe a reprodução. A voz padrão é Faber. Para outra voz local, configure LIA_PIPER_VOICE com o caminho do arquivo .onnx, acompanhado do .onnx.json correspondente.

## Etapa 5 — Acesso pelo dispositivo

Abra a LIA pelo mesmo endereço em cada acesso. A configuração padrão usa http://localhost:8000. Para usar uma porta diferente com PORT, use localhost nessa porta. Em um Codespace privado, defina LIA_ORIGIN com o endereço HTTPS completo da porta encaminhada antes de iniciar a LIA.

Entre com a senha, abra Configurações em até três minutos e clique em **Cadastrar desbloqueio do dispositivo**. Confirme na janela do sistema. Clique em **Bloquear** e depois em **Entrar com o dispositivo**. O sistema escolhe entre os métodos disponíveis (rosto, digital ou PIN). Se a opção estiver indisponível, use a senha. Para excluir a chave da LIA, entre novamente com a senha e use **Remover chave deste cadastro**. A LIA admite uma chave por vez.

O aplicativo armazena a chave pública e os dados de verificação no SQLite. A câmera da LIA não participa do login. Bloquear invalida a sessão no servidor. A pasta de dados e os novos arquivos usam permissões restritas ao usuário Linux. O conteúdo de conversas e arquivos permanece sem criptografia própria da LIA no disco. Na atualização, mantenha a pasta .data existente para preservar sua senha e seu histórico.

## Etapa 6 — Câmera, objetos e documentos

No Linux onde o Ollama roda, execute `ollama pull gemma3:4b` uma vez. O modelo visual precisa caber na memória disponível. Inicie o app com `bash iniciar_lia.sh` para instalar as dependências novas.

Use **＋** para abrir um JPG, PNG, WebP ou PDF (até 12 MB), ou **••• → Câmera → Ativar câmera → Capturar foto**. A câmera desliga após a captura. Em PDFs, use **Anterior** e **Próxima** para escolher a página, inclusive de documentos digitalizados. Zoom e rotação ajustam a prévia.

Selecione **Descrever imagem**, **Identificar objetos** ou **Ler documento**. Acrescente uma pergunta se quiser e clique em **Analisar no chat**. Somente a imagem ou página selecionada segue para o modelo visual. A transcrição e a contagem são estimativas: confira trechos pequenos, números e quantidades no original. A próxima pergunta de texto recebe o histórico textual; para examinar novamente detalhes visuais, anexe a imagem outra vez.

## Etapa 7 — Gestos na prévia

Os recursos do MediaPipe Hand Landmarker estão incluídos no ZIP. Inicie a LIA, abra uma imagem ou página de PDF e clique em **Ativar gestos** no painel da prévia. Se você fotografou o objeto, esse botão reabre a câmera para acompanhar suas mãos. Permita o uso da câmera e mantenha as pontas dos dedos visíveis.

- Com uma mão, encoste o indicador no polegar e arraste a prévia no ar. Separe os dedos para soltar.
- Faça a pinça com as duas mãos. Afaste ou aproxime as mãos para ajustar o zoom; incline a linha entre elas para girar.
- **Restaurar prévia** centraliza a imagem e volta ao tamanho e ângulo originais. **Desativar gestos** desliga a câmera. Os controles manuais continuam disponíveis.

O rastreamento acontece dentro do navegador. Os gestos mudam somente a prévia. O botão **Analisar no chat** continua enviando ao Gemma a imagem ou página original. Se os recursos locais estiverem ausentes, execute `python3 instalar_gestos.py` dentro da pasta LIA com internet.

## Etapa 8 — Programação e projetos

Abra **••• → Código → Criar projeto**. Dê um nome ao projeto, por exemplo Aurora. No campo de caminho, digite `src/main.py`, escreva seu código e clique em **Salvar arquivo**. Ctrl+S também salva quando o cursor está no editor. Para continuar depois, abra Código e selecione o projeto e o arquivo. Arquivos antigos da raiz aparecem em **Arquivos avulsos**.

**Verificar sintaxe** indica erros em Python ou JSON e a linha quando disponível. A verificação não executa o programa. **Revisar com LIA** envia o texto atual para o modelo local após confirmação; a resposta fica no chat. A inspeção de ZIP continua disponível para examinar uma amostra do código de um projeto externo. Os arquivos salvos ficam em `.data/workspace` na instalação padrão.

## Etapa 9 — Memória local

No chat, escreva **Meu nome é Letícia** ou **Guarde que estudo robótica aos sábados**. A LIA confirma quando salva no SQLite. Pergunte **Qual é o meu nome?** para consultar o cadastro. Esses comandos de texto funcionam mesmo se o modelo do Ollama estiver desligado. Para trocar o nome salvo, diga **Meu nome é Gabi**.

Em **••• → Memória**, busque por palavras, edite ou exclua um registro. Excluir uma memória remove a anotação e seu índice de busca; as mensagens antigas em que ela apareceu continuam no histórico até você limpar a conversa. Limpar o histórico preserva os registros do painel Memória.

Nas demais perguntas, a LIA seleciona até cinco anotações relevantes para o modelo local. A busca padrão usa palavras e ignora acentos. Para ativar também a busca por semelhança de significado, instale um modelo de embeddings no seu Ollama e informe seu nome ao iniciar, por exemplo:

```bash
ollama pull nomic-embed-text
LIA_EMBED_MODEL=nomic-embed-text bash iniciar_lia.sh
```

O índice semântico é preenchido aos poucos, durante as consultas. Se o modelo de embeddings estiver indisponível, a busca por palavras continua funcionando. Ao atualizar, preserve a pasta .data para manter as anotações anteriores.

## Etapa 10 — Agenda, tarefas, lembretes e notícias

Em **••• → Agenda**, escolha Tarefa, Compromisso ou Lembrete. Compromissos e lembretes pedem data e horário no fuso indicado. Use **Avisar no horário** em tarefas ou compromissos para receber um aviso na interface. Concluir, reabrir, editar e excluir estão disponíveis na lista. Os itens das versões anteriores continuam como tarefas.

No chat, experimente **Criar tarefa: revisar SQL** ou **Me lembre de estudar amanhã às 18:00**. A LIA salva o item independentemente do modelo de IA. Com o app aberto e desbloqueado, ele consulta os avisos a cada 15 segundos. Ao voltar ao app, lembretes vencidos ainda pendentes reaparecem. **Dispensar** encerra o aviso; **Concluir** encerra a tarefa. Esta versão usa avisos dentro da LIA.

Em **••• → Notícias**, clique em **Atualizar notícias** para consultar as fontes RSS de Brasil e Tecnologia. Se uma fonte falhar, o painel identifica a última cópia salva, com o horário da consulta. O acesso às fontes precisa de internet. Os modos privado e offline bloqueiam a consulta pelo painel.

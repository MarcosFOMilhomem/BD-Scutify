# Scutify

Aplicação acadêmica desktop para gerenciar usuários, artistas, gêneros, álbuns,
músicas, playlists, músicas da playlist e histórico de reprodução no PostgreSQL.
A implementação atual oferece cadastros e consultas; não implementa streaming de áudio.

## Tecnologias e execução

- Python 3.13 (ambiente utilizado nos testes).
- PySide6 para interface, Qt Designer e arquivos `.ui`.
- psycopg2 para comunicação com PostgreSQL.
- python-dotenv para carregar a configuração local sem incorporar credenciais ao código.
- SQL explícito e classes próprias para as operações, sem ORM.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Crie um banco PostgreSQL dedicado e aplique `BD-Scutify.sql` nele uma única vez.
O script define oito tabelas, sequências, restrições e relacionamentos; não é uma
migração incremental. Configure host, porta, banco, usuário e senha num `.env`
local baseado em `.env.example`. O `.env` não deve ser versionado. Variáveis
já definidas no ambiente têm precedência sobre o arquivo.

```powershell
.venv/Scripts/python.exe main.py
```

## Projeto do banco

- [Minimundo](docs/minimundo.md), [modelagem ER e relacional](docs/modelagem.md),
  [normalização](docs/normalizacao.md) e [roteiro da apresentação](docs/roteiro_apresentacao.md).
- `sql/01_restricoes.sql`: `CHECK`, `UNIQUE` e índices.
- `sql/02_dados.sql`: dados fictícios para todas as tabelas.
- `sql/03_visoes.sql`: 10 visões e 10 visões materializadas.
- `sql/04_funcoes_gatilhos.sql`: função, procedimento e gatilho.
- `sql/05_consultas.sql`: um exemplo por recurso SQL.

Para montar tudo em um banco vazio, em vez de aplicar só o `BD-Scutify.sql`:

```powershell
& "C:/Program Files/PostgreSQL/18/bin/createdb.exe" -U postgres BD-Scutify
& "C:/Program Files/PostgreSQL/18/bin/psql.exe" -U postgres -d BD-Scutify -f sql/instalar.sql
```

As senhas dos usuários são gravadas com scrypt (`src/Operacoes/senha.py`).

## Organização e fluxo

- `main.py`: aplicação Qt, ícone global e identificação no Windows.
- `src/Banco/conexao.py`: configuração e criação das conexões.
- `src/Operacoes/tabela.py`: execução parametrizada, transações e fechamento.
- Demais módulos de entidade em `src/Operacoes`: SQL manual de CRUD.
- `src/Interface/gerenciador_janelas.py`: registro das doze telas, navegação,
  confirmação de saída e destruição controlada.
- `src/Interface/layout_janelas.py`: organiza cabeçalho, ações, formulário e tabela de cada tela.
- `src/Interface/visual.py`: cores, títulos, ícones e capas geradas (fonte única da identidade visual).
- `src/Interface/tema.py` e `tema.qss`: tema escuro aplicado a toda a aplicação.
- `src/Interface/barra_lateral.py`: navegação lateral, compacta em janelas estreitas.
- `src/Interface/tabela_visual.py`: aparência das linhas; mostra nomes no lugar de IDs sem mudar os dados.
- `src/Interface/janelas/crud_janela.py`: fluxo visual comum de CRUD.
- Controladores específicos: campos, validações e adaptação dos parâmetros.
- `src/Interface/*.ui`: layouts editáveis no Qt Designer, menus e ações.
- `BD-Scutify.sql`: estrutura das tabelas; `sql/` complementa com restrições, dados e visões.
- `tests/`: testes de navegação, ciclo de vida e ícone.

As telas chamam as operações próprias, que enviam SQL pelo driver ao PostgreSQL.
O código ainda usa tuplas posicionais e mantém validações nos controladores.
O gerenciador mantém uma janela principal nativa e doze páginas reutilizáveis em
um `QStackedWidget`. Os quinze arquivos `.ui` também incluem três componentes
internos do construtor SQL. A primeira abertura maximiza a janela principal.
Depois, `abrir` prepara e atualiza a página de destino antes de trocar a página
visível. O tamanho, a posição e o estado da janela principal pertencem à mesma
janela durante toda a sessão. Menus, barra lateral, formulários e divisores
continuam associados às respectivas páginas.

O gerenciador remove em execução os limites fixos das janelas. Os arquivos `.ui`
dos cadastros e do Terminal permanecem intactos: formulários com posições absolutas
recebem uma grade baseada na disposição do Designer, com tabelas expansíveis e
rolagem quando o espaço não for suficiente. A imagem inicial mantém sua proporção;
os campos multilinha aproveitam o espaço disponível. Essa adaptação é exclusivamente
visual e não altera os controladores de operações.
O menu da própria tela fica desabilitado. A navegação oculta a tela anterior e
preserva formulários em edição; a confirmação de descarte ocorre ao encerrar,
incluindo formulários em janelas ocultas. A saída remove filtros e referências antes da
exclusão das janelas. Alterações de relacionamentos são recarregadas no destino.

O menu `Construtores`, após `Tabelas`, abre `Blocos` e `Terminal` pelo mesmo
fluxo global de navegação. Apenas uma janela de conteúdo fica visível por vez,
com título nativo e menus completos. As interfaces próprias (`BlocosJanela.ui`
e `TerminalJanela.ui`) continuam editáveis no Qt Designer.

### Terminal PostgreSQL

`src/Operacoes/terminal.py` reutiliza `src/Banco/conexao.conectar`, sem alterar o
executor de CRUD. A sessão é criada no primeiro comando e permanece aberta até
o encerramento da aplicação. O texto integral do `QPlainTextEdit` é enviado ao
PostgreSQL em uma única chamada, sem filtros, divisão em ponto e vírgula ou
reescrita. As permissões são as do usuário configurado no banco.

O servidor controla as transações: comandos isolados usam autocommit e
`BEGIN`, `COMMIT`, `ROLLBACK` e savepoints explícitos podem abranger vários
cliques em Executar. Após erro numa transação abortada, o Terminal envia
`ROLLBACK` para permitir novos comandos, informa essa reversão e preserva a
mensagem original do PostgreSQL. Ao encerrar a sessão, transações pendentes são
descartadas. Avisos, status, nomes das colunas, linhas e valores NULL aparecem
na área de retorno, somente leitura; o texto digitado permanece intacto.

Múltiplas instruções são aceitas integralmente, inclusive blocos com `$$`.
O psycopg2 disponibiliza somente o resultado da última instrução de cada envio;
para visualizar cada consulta separadamente, execute-as em envios separados.
Isso evita interpretar ou alterar o SQL. Comandos que exigem protocolo de
streaming, como `COPY ... FROM STDIN`, não têm fluxo de dados interativo nesta
interface. A execução segue o fluxo síncrono já utilizado pelos cadastros.

### Pesquisa nos cadastros

`Pesquisar` libera todos os campos da tela, menos a senha. Os vazios são ignorados e os preenchidos
se somam. Textos buscam por parte da palavra; listas e números, pelo valor exato; datas aceitam dia,
mês ou ano. Cada tela declara seus campos em `campos_pesquisa`, e `src/Operacoes/pesquisa.py` monta a
condição com parâmetros. Os testes ficam em `tests/test_pesquisa.py`.

### Blocos (visual)

Consulta somente leitura com nomes do dia a dia: escolha o que mostrar, as colunas, filtros,
agrupamento, ordem e limite. O resultado muda junto com os blocos, sem botão de executar.
`Exemplos` traz perguntas prontas e `Ver SQL` mostra o comando exato enviado ao PostgreSQL.
As visões do banco entram sozinhas na lista; nas materializadas aparece `Atualizar relatório`,
que executa `pr_atualizar_materializadas` (única gravação da tela).

`src/Operacoes/consulta_visual.py` guarda os nomes, as junções e os exemplos e gera o SQL;
`src/Interface/janelas/blocos_visual_janela.py` desenha os blocos. Os testes ficam em
`tests/test_blocos_visual.py`.

### Construtor de Blocos SQL

Ao executar uma consulta sem `SELECT` ou sem `FROM`, os blocos que faltam são inseridos na tela
antes do envio, desde que os campos apontem para uma única tabela. Comandos de escrita e
`SQL Livre` nunca são completados.

`src/Operacoes/blocos.py` centraliza o catálogo de comandos, os tipos de editor,
as fontes de sugestões e a construção textual. Para ampliar o catálogo, adicione
uma `DefinicaoBloco`; não é preciso criar uma classe por comando.

A janela usa um QSplitter horizontal, inicialmente com 60% da largura para o
construtor e 40% para prévia/resultados. À esquerda ficam metadados, blocos, Limpar
e Executar; à direita há um QSplitter vertical com a prévia, Copiar SQL e resultados.
Ambos os divisores podem ser arrastados e suas posições são preservadas ao navegar.
Os blocos usam margens compactas e controles com altura natural; os campos ficam
lado a lado quando cabem e passam a outras linhas em regiões estreitas. Os botões
de inserção são menores, preservando os labels e a legibilidade.

A janela oferece inserção antes, entre e depois dos blocos, remoção individual,
Limpar, prévia somente leitura, Copiar SQL e Executar. Não há limite configurado
de quantidade ou repetição. Os editores podem ser texto simples, multilinha ou
ComboBox editável; trocar o comando preserva o valor digitado. Os modelos
`BlocosJanela.ui`, `BlocoSQL.ui`, `CampoBloco.ui` e `InserirBloco.ui` podem ser
editados no Qt Designer.

Cada fragmento contém o prefixo do catálogo e seu valor, na ordem visual, com
uma quebra de linha entre blocos. `SQL Livre` contribui apenas com seu texto.
Os campos estruturados geram seus separadores, identificadores e literais SQL;
os campos de Texto livre e o bloco SQL Livre preservam o texto sem reescrita.
Terminadores entre instruções independentes devem ser preenchidos pelo usuário.
Nenhum comando é reorganizado ou tem sua ordem corrigida; o PostgreSQL faz a
validação final.

Ao abrir Blocos e ao clicar em Atualizar, os catálogos do PostgreSQL
fornecem tabelas, colunas, views, índices, funções e bancos acessíveis,
incluindo funções nativas e agregações do `pg_catalog`.
Os nomes de objetos são qualificados pelo esquema, com identificadores escapados
pelo próprio PostgreSQL nas sugestões. Valores editáveis e os modos de
expressão/texto livre permitem aliases, funções e subconsultas. A atualização mantém o conteúdo dos
blocos; falhas mantêm as sugestões anteriores e o erro original fica na dica do
indicador de metadados. Tabelas e views de esquemas internos não são sugeridas.

`BlocosJanela` reutiliza os métodos de execução e apresentação de `TerminalJanela`,
sem modificar seus arquivos. Os comandos usam `Terminal` de `terminal.py`, incluindo
transações, erros, recuperação e a mesma tabela monoespaçada. A consulta de
metadados usa outra instância desse executor para não confirmar nem reverter uma
transação do construtor. Blocos, prévia, resultados e sessões são preservados na
navegação e liberados ao encerrar. Limpar remove os blocos, preservando os resultados.

### Campos inteligentes

O catálogo define estruturas reutilizáveis em `src/Operacoes/campos_blocos.py`.
`WHERE`, `AND` e `OR` compartilham Variável / Comparador / Valor; `ON` usa a mesma
estrutura com referência a coluna como modo inicial do valor. A variável e o
comparador são seletores não editáveis. Os tipos reais do PostgreSQL determinam
os operadores disponíveis, o seletor de data/hora, o seletor TRUE/FALSE e os
campos numéricos ou textuais. BETWEEN exibe dois valores; IS NULL não exibe valor;
IN aceita uma lista de literais ou uma subconsulta no modo Expressão SQL.

Há campos próprios para FROM/JOIN/UPDATE/DELETE FROM (relação e alias), SET,
ORDER BY, GROUP BY, LIMIT/OFFSET e ALTER TABLE. ALTER TABLE inclui ADD COLUMN,
DROP COLUMN, ALTER COLUMN TYPE, RENAME COLUMN e RENAME TO. Os demais comandos
mantêm seus editores livres. O seletor Campos / Texto livre permite usar qualquer
fragmento personalizado também nos comandos estruturados; fragmentos já fornecidos
como texto continuam nesse modo. Mudar de comando, comparador ou modo mantém os
campos não afetados e restaura os valores dos modos de valor já preenchidos.

Os valores têm modos explícitos: Literal aplica aspas/escape conforme o tipo;
Expressão SQL mantém a expressão sem aspas; Coluna seleciona uma referência dos
metadados. No IN, informe o conteúdo sem parênteses externos; listas textuais
podem usar aspas simples para incluir vírgulas (`'a,b', 'O''Brien'`).
Referências a colunas e identificadores são escapados separadamente dos literais.
Identificadores UTF-8 sem aspas normalizam apenas letras ASCII, preservando nomes
e aliases acentuados conforme o PostgreSQL; identificadores entre aspas mantêm a caixa.

Relações simples dos blocos FROM/JOIN/UPDATE/DELETE FROM delimitam as colunas
oferecidas, incluindo seus aliases. Colunas homônimas continuam distintas pela
relação/alias. Relações SQL complexas e SQL Livre permanecem textuais, sem tentativa
de interpretar suas expressões ou inferir colunas derivadas.

As sugestões de valores usam no máximo 200 registros na amostra e retornam até
30 valores distintos. Chaves estrangeiras sugerem IDs da tabela referenciada.
Colunas identificadas como senha (`senha`, `password`, `passwd`, `pwd` e variações)
não são consultadas para valores. O botão Atualizar renova também o cache das
sugestões, preservando entradas personalizadas. Essas consultas usam a sessão de
metadados, sem interferir na transação dos comandos construídos.

## Recursos gráficos

Para mudar uma cor, edite `CORES` ou `TELAS` em `src/Interface/visual.py`. A fonte Outfit
(licença OFL, em `src/Interface/fontes`) acompanha o projeto e não precisa ser instalada.

A logo original é referenciada por `recursos.qrc` e incorporada em
`recursos_rc.py`. Esse último arquivo é gerado pelo compilador de recursos Qt e
registrado pelo import no gerenciador; não é código morto. Para regenerá-lo após
uma alteração intencional dos recursos, com a ferramenta distribuída pelo PySide6:

```powershell
.venv/Scripts/pyside6-rcc.exe src/Interface/recursos.qrc -o src/Interface/recursos_rc.py
```

O ícone usa o mesmo recurso Qt; não depende do diretório de execução.

## Testes

```powershell
.venv/Scripts/python.exe -B -m unittest discover -s tests -v
```

Os testes utilizam widgets Qt reais e persistência simulada isolada. Cobrem as
110 transições, cabeçalhos nativos no Windows, CRUD das oito entidades, chave composta, relacionamentos, proteção
de formulários, eventos pendentes, destruição e finalização do interpretador.
O teste de ícone usa o backend Windows nesse sistema.
`test_redimensionamento.py` verifica as onze janelas no backend nativo, os estilos
de cabeçalho e redimensionamento do Windows, maximização, restauração, navegação,
proporções e preservação dos divisores, disposição dos campos e controles sem
rolagem horizontal dos blocos em 640x480, 800x600, 1024x768 e 1366x768.
O teste de geometria real repete dez acessos a cada tela e dez ciclos alternando
estados, compara o cliente nativo Win32 com QWindow e QWidget e verifica a área
útil do centralWidget, o canvas das áreas roláveis e a extensão dos QSplitters.
Assim, `isMaximized()` sozinho não pode esconder uma divergência de dimensões.

Para repetir os cenários de ciclo de vida no backend nativo Windows:

```powershell
$env:SCUTIFY_TEST_PLATFORM = "windows"
.venv/Scripts/python.exe -B -m unittest discover -s tests -p test_ciclo_vida.py -v
```

Por padrão, os testes não conectam ao banco da aplicação. Para testar SQL real,
há uma suíte que cria e encerra seu próprio cluster PostgreSQL temporário,
escutando apenas em localhost numa porta livre, sem usar o banco do `.env`:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:SCUTIFY_TEST_POSTGRES = "1"
# Opcional, se os binários não estiverem no PATH ou no local padrão do PostgreSQL 18:
# $env:SCUTIFY_POSTGRES_BIN = "C:/Program Files/PostgreSQL/18/bin"
.venv/Scripts/python.exe -B -m unittest discover -s tests -p test_terminal.py -v
```

Essa suíte verifica DDL, DML, DQL, DCL, TCL, múltiplas instruções, avisos, erros
originais e recuperação da mesma sessão após falha. `test_blocos.py` cobre a
montagem e a interface; `test_blocos_postgres.py` testa os comandos gerados pela
interface, JOINs repetidos, LIKE/ILIKE, agregações, subconsultas, funções, triggers
e atualização real dos metadados. `test_campos_blocos.py` e
`test_campos_blocos_postgres.py` verificam os 17 comparadores, dependências de
campos, tipos, aliases, literais, listas, subconsultas, FK, limites de sugestões,
proteção de senhas, UPDATE/SET e as operações de ALTER TABLE. O ciclo do cluster
descartável é compartilhado
em `tests/postgres_temporario.py`; o servidor é validado pelo diretório de dados,
porta, usuário e banco antes de criar objetos, e é removido ao final.

Para executar todas as verificações, mantendo as variáveis de isolamento acima:

```powershell
.venv/Scripts/python.exe -B -m unittest discover -s tests -v
```

## Auxiliares preservados e decisões da poda

| Componente | Classificação | Decisão e evidência |
| --- | --- | --- |
| Controladores, operações e métodos abstratos | UTILIZADO | Chamados por herança, sinais, callbacks e registro central. |
| Janelas e modelos `.ui`, widgets visuais, menus e ações | UTILIZADO | Carregamento por QUiLoader, findChild e conexões de sinais. |
| Logo, `.qrc` e módulo de recursos gerado | UTILIZADO | Recurso da tela inicial e ícone global. |
| `python-dotenv` | UTILIZADO | `load_dotenv()` mantém a configuração local existente. Removê-lo alteraria esse contrato. |
| `maintest.py` | INDETERMINADO quanto à necessidade | Roteiro manual fora do fluxo principal. Insere, altera, exclui e imprime registros; executar somente apontando o `.env` para banco de testes. |
| `src/Operacoes/utilitarios.py` | INDETERMINADO quanto à necessidade | Funções administrativas sem chamada interna identificada, mas com possível uso manual. Preservadas; imprimem registros completos. |
| `usuario_janela copy.py` | REDUNDANTE | Versão anterior da mesma tela, fora do registro/imports, sem entrada autônoma; removida. |
| `TextoQuerryControle.txt` | REDUNDANTE | Conteúdo idêntico ao DDL, confirmado por SHA-256; removido. |
| Atualização específica de playlist–música | REDUNDANTE | O fluxo herdado usa `parametros_id` e preserva os dois IDs; override removido e comportamento testado. |
| Validação de atualização de artista | REDUNDANTE | Corpo repetido substituído por chamada à validação de inserção equivalente. |
| `indice_id` de CrudJanela | NÃO UTILIZADO — COMPROVADO | Apenas atribuído, nunca lido ou passado; parâmetro e atributo removidos. |
| Import de datetime no histórico | NÃO UTILIZADO — COMPROVADO | Conversão já feita por `toPython()`; import removido. |
| Import de recursos em main.py | REDUNDANTE | O gerenciador já registra o módulo antes da configuração do ícone; import duplicado removido. |

Ausência de chamada direta não foi usada para eliminar métodos de Qt, métodos
polimórficos ou ferramentas manuais. O histórico Git e os pacotes instalados no
ambiente virtual não foram alterados durante a poda.

## Driver PostgreSQL próprio

A seleção do driver fica em `src/Banco/conexao.py`. O padrão continua sendo
`psycopg2`. A versão acadêmica pode selecionar o driver próprio com
`SCUTIFY_DB_DRIVER=proprio` no ambiente ou no `.env`. Para voltar ao
psycopg2, remova a variável ou defina `SCUTIFY_DB_DRIVER=psycopg2`.
Os dois recebem as mesmas variáveis `DB_HOST`, `DB_PORT`, `DB_NAME`,
`DB_USER` e `DB_PASSWORD`. A implementação própria fica preservada
em `src/Banco/driver/` como opção acadêmica e, após essa etapa, legada.

O driver próprio usa TCP e protocolo PostgreSQL 3.0. O módulo `protocol`
enquadra mensagens e lê pacotes fragmentados. `authentication` implementa
SCRAM-SHA-256 com SASLprep e verificação da assinatura do servidor.
`connection` administra TLS, startup, sincronização após erros e transações.
`cursor` e `types` expõem metadados, linhas, adaptação de parâmetros e
conversão de valores.

- `DB_SSLMODE=verify-full` é o padrão do driver próprio e verifica a CA
  e o nome do servidor. `verify-ca` verifica a CA. `require` exige TLS e
  verifica a CA se `DB_SSLROOTCERT` estiver configurado. `disable` deve
  ser selecionado explicitamente para servidores sem TLS. Use
  `DB_SSLROOTCERT` para indicar o arquivo PEM da CA do seu servidor.
- `DB_TIMEOUT` define o prazo de cada troca de mensagens, em segundos
  (padrão 30). Se a comunicação falhar, a conexão é fechada sem
  reenviar a consulta. O resultado de um comando já enviado pode ser
  desconhecido, inclusive se a resposta a um COMMIT se perder.
- Consultas sem parâmetros são enviadas integralmente por Simple Query.
  O terminal mantém o resultado do último comando de cada envio e
  acompanha transações explícitas por ReadyForQuery.
- Consultas parametrizadas aceitam um comando e uma tupla ou lista de
  valores. Os marcadores posicionais `%s` viram `$1`, `$2` etc.
  Os valores seguem separados na mensagem Bind. Use `%%` para um
  percentual literal em uma consulta parametrizada.
- Resultados são materializados em memória. Há conversões para inteiros,
  booleanos, ponto flutuante, Decimal, data, hora, timestamp, interval,
  JSON e bytea. NULL vira None e tipos sem conversor são retornados como
  texto. Use UTF8, DateStyle ISO e IntervalStyle postgres. Tipos
  especializados, arrays e extensões podem diferir dos conversores
  do psycopg2.
- A autenticação aceita SCRAM-SHA-256 e AuthenticationOk quando o servidor
  dispensa uma troca de credenciais. SCRAM-SHA-256-PLUS, MD5, senha em
  texto claro, GSSAPI e OAuth não são implementados. O driver também
  não oferece streaming COPY, notificações LISTEN via API, cancelamento,
  protocolos binários de resultados ou cursores no servidor.
- Erros SQL incluem SQLSTATE em `pgcode` e diagnóstico em `diag`.
  A hierarquia de exceções e a apresentação textual podem diferir das
  do psycopg2. A interface implementa os contratos usados pelo Scutify.

Referências do PostgreSQL 18: [protocolo][pg-overview], [fluxo de mensagens][pg-flow],
[formatos de mensagens][pg-formats] e [autenticação SASL][pg-sasl].

[pg-overview]: https://www.postgresql.org/docs/18/protocol-overview.html
[pg-flow]: https://www.postgresql.org/docs/18/protocol-flow.html
[pg-formats]: https://www.postgresql.org/docs/18/protocol-message-formats.html
[pg-sasl]: https://www.postgresql.org/docs/18/sasl-authentication.html

### Testes do driver

No PowerShell, com o ambiente virtual ativado:

```powershell
python -m unittest discover -s tests -p test_driver.py
$env:SCUTIFY_TEST_POSTGRES = "1"
$env:SCUTIFY_TEST_DRIVER = "psycopg2"
python -m unittest discover -s tests
$env:SCUTIFY_TEST_DRIVER = "proprio"
python -m unittest discover -s tests
```

As suítes de integração usam um cluster descartável em loopback, com
senha aleatória e SCRAM. Se necessário, aponte `SCUTIFY_POSTGRES_BIN`
para a pasta `bin` do PostgreSQL 18. O teste TLS gera um certificado
temporário com `openssl` e precisa desse utilitário no PATH.

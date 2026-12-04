# Normalização

## Critérios

- **1FN:** todos os atributos têm domínio atômico.
- **2FN:** nenhum atributo não primo depende de parte de uma chave candidata.
- **3FN:** para toda dependência não trivial X → A, X é superchave ou A pertence a uma chave candidata.
- **BCNF:** para toda dependência não trivial X → Y, X é superchave.
- **4FN:** para toda dependência multivalorada não trivial X ↠ Y, X é superchave.

As dependências abaixo vêm das regras do [minimundo](minimundo.md) e das restrições `UNIQUE`
do banco, não dos dados de exemplo.

## Análise por tabela

| Tabela | Dependências funcionais | Chaves candidatas | Forma |
| --- | --- | --- | --- |
| usuario | id_usuario → todos; email → todos | {id_usuario}, {email} | BCNF |
| artista | id_artista → todos | {id_artista} | BCNF |
| genero | id_genero → nome; nome → id_genero | {id_genero}, {nome} | BCNF |
| album | id_album → todos | {id_album} | BCNF |
| musica | id_musica → todos; (id_album, numero_faixa) → todos | {id_musica}, {id_album, numero_faixa} | BCNF |
| playlist | id_playlist → todos | {id_playlist} | BCNF |
| playlist_musica | (id_playlist, id_musica) → ordem, data_inclusao; (id_playlist, ordem) → id_musica, data_inclusao | {id_playlist, id_musica}, {id_playlist, ordem} | BCNF |
| historico_reproducao | id_historico → todos | {id_historico} | BCNF |

Em todas, o lado esquerdo de cada dependência é uma chave candidata, o que satisfaz a BCNF.
Também não há dependências multivaloradas além das que decorrem dessas chaves, então as
tabelas estão em **4FN**.

## Exemplo: de uma tabela única até a BCNF

Suponha que as playlists fossem guardadas em uma só tabela:

R(id_playlist, playlist, id_usuario, usuario, email, id_musica, musica, duracao, id_album,
album, id_artista, artista, id_genero, genero, ordem, data_inclusao)

**Anomalias**

- Inserção: não é possível cadastrar uma música que não esteja em alguma playlist.
- Atualização: mudar o nome de um artista exige alterar muitas linhas.
- Remoção: apagar a última playlist com uma música apaga a própria música.

**Dependências**

1. id_playlist → playlist, id_usuario
2. id_usuario → usuario, email
3. id_musica → musica, duracao, id_album, id_genero
4. id_album → album, id_artista
5. id_artista → artista
6. id_genero → genero
7. id_playlist, id_musica → ordem, data_inclusao

**Chave:** {id_playlist, id_musica}⁺ contém todos os atributos (aplique 7, 1, 2, 3, 4, 5 e 6).
Nenhum dos dois atributos, sozinho, alcança todos os demais. Para simplificar, este exemplo
omite as chaves alternativas email, (id_playlist, ordem) e nome do gênero.

**Passos**

1. **1FN:** os atributos já são atômicos.
2. **2FN:** 1 e 3 dependem de parte da chave. Separam-se:
   - P(id_playlist, playlist, id_usuario, usuario, email)
   - M(id_musica, musica, duracao, id_album, album, id_artista, artista, id_genero, genero)
   - PM(id_playlist, id_musica, ordem, data_inclusao)
3. **3FN/BCNF:** 2, 4, 5 e 6 são transitivas. Separam-se usuario, album, artista e genero,
   mantendo as chaves estrangeiras.

**Resultado:** usuario, playlist, artista, album, genero, musica e playlist_musica, as tabelas
do projeto com seus demais atributos. O histórico é um fato independente e já nasce separado.

**Junção sem perda:** em cada passo, o atributo comum é chave de uma das partes
(por exemplo, id_album é chave de album).

**Preservação de dependências:** cada dependência de 1 a 7 fica inteira em uma única tabela.

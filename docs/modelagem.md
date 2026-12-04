# Modelagem do banco

## Modelo entidade-relacionamento

![Modelo ER do Scutify](modelo_er.png)

Versão vetorial: [modelo_er.svg](modelo_er.svg).

Como ler: chaves primárias sublinhadas; losangos são relacionamentos; o retângulo
ligado por tracejado a "inclui" traz os atributos do relacionamento. Os números `mín..máx` indicam
de quantos relacionamentos **cada ocorrência daquela entidade** participa. Em "lança",
um álbum participa de exatamente um (`1..1`) e um artista de zero ou mais (`0..*`).
Mínimo 1 é participação total; mínimo 0, parcial.

## Redução para o modelo relacional

- Cada entidade virou uma tabela.
- Cada relacionamento 1:N virou uma chave estrangeira no lado N, `NOT NULL` porque a
  participação desse lado é total.
- O relacionamento N:M "inclui" virou a tabela `playlist_musica`, com chave primária composta.

Notação: **chave primária** em negrito, *chave estrangeira* em itálico.

- usuario(**id_usuario**, nome, email, senha, data_nascimento, plano, data_cadastro)
- artista(**id_artista**, nome_artistico, biografia, pais_origem, foto)
- genero(**id_genero**, nome)
- album(**id_album**, titulo, data_lancamento, capa, *id_artista*)
- musica(**id_musica**, titulo, duracao, numero_faixa, arquivo_audio, *id_album*, *id_genero*)
- playlist(**id_playlist**, nome, descricao, visibilidade, *id_usuario*)
- playlist_musica(***id_playlist***, ***id_musica***, ordem, data_inclusao)
- historico_reproducao(**id_historico**, *id_usuario*, *id_musica*, data_hora)

## Por que o histórico é uma entidade

O mesmo usuário pode ouvir a mesma música muitas vezes. Um relacionamento simples entre
Usuário e Música guardaria cada par uma única vez; por isso cada reprodução tem identidade
própria (`id_historico`).

## Atributos derivados

A idade do usuário e a duração de álbuns e playlists não são armazenadas. Elas são calculadas
em consultas, visões e na função `fn_duracao_playlist`.

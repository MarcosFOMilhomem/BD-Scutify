# Minimundo do Scutify

O Scutify é uma aplicação para gerenciar o catálogo de um serviço de música e o
uso que as pessoas fazem dele. Ela administra cadastros e consultas; não transmite áudio.

## Descrição

Um **usuário** se cadastra com nome, e-mail, senha, data de nascimento e plano
(Gratuito, Básico ou Premium). O e-mail não se repete, e a data de cadastro é registrada.

Um **artista** tem nome artístico, biografia, país de origem e foto. Ele pode lançar
vários **álbuns**, e cada álbum pertence a um único artista. O álbum tem título, data
de lançamento e capa.

Cada **música** pertence a um álbum e a um **gênero**. Ela tem título, duração em
segundos, número da faixa e o caminho do arquivo de áudio. Duas músicas do mesmo álbum
não ocupam a mesma faixa. O nome do gênero não se repete.

Um usuário pode criar várias **playlists**, cada uma com nome, descrição e visibilidade
(Pública ou Privada). Uma playlist reúne várias músicas, e uma música pode estar em várias
playlists. Para cada inclusão, guardam-se a ordem e a data. A mesma música não se repete
em uma playlist, nem duas músicas ocupam a mesma ordem.

Cada vez que um usuário ouve uma música, o sistema registra a data e a hora no
**histórico de reprodução**. A reprodução não pode ser anterior ao cadastro do usuário.

## Relacionamentos

| Relacionamento | Cardinalidade | Participação |
| --- | --- | --- |
| Artista lança Álbum | 1:N | Total em Álbum, parcial em Artista |
| Álbum contém Música | 1:N | Total em Música, parcial em Álbum |
| Gênero classifica Música | 1:N | Total em Música, parcial em Gênero |
| Usuário cria Playlist | 1:N | Total em Playlist, parcial em Usuário |
| Playlist inclui Música | N:M | Parcial nos dois lados; atributos `ordem` e `data_inclusao` |
| Usuário registra Histórico | 1:N | Total em Histórico, parcial em Usuário |
| Histórico refere-se a Música | N:1 | Total em Histórico, parcial em Música |

## Simplificações assumidas

- Um álbum tem um só artista. Participações especiais exigiriam um relacionamento N:M
  entre Música e Artista.
- Uma música tem um só gênero. Vários gêneros exigiriam um relacionamento N:M.
- Foto, capa e áudio são guardados como caminhos de arquivo, não como conteúdo binário.
- Todos os atributos são obrigatórios (`NOT NULL`).

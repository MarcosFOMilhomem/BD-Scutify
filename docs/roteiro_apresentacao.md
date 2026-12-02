# Roteiro da apresentação

1. **Minimundo** ([minimundo.md](minimundo.md)): o que o Scutify controla e as simplificações.
2. **Modelo ER** ([modelagem.md](modelagem.md)): entidades, cardinalidades, participação e o N:M com atributos.
3. **Modelo relacional:** como cada relacionamento virou chave estrangeira ou tabela.
4. **Normalização** ([normalizacao.md](normalizacao.md)): anomalias da tabela única e os passos até a BCNF.
5. **Banco em funcionamento:** tabelas populadas, uma visão, uma materializada e a função.
6. **Aplicação:** um cadastro completo, os Blocos (visual) com as perguntas de `Exemplos` e `Ver SQL`, o Terminal e os Blocos SQL.

## Comandos para demonstrar no Terminal do aplicativo

Execute um por vez.

```sql
SELECT * FROM public.vw_catalogo LIMIT 10;
SELECT * FROM public.vw_artistas_albuns WHERE album IS NULL;
SELECT * FROM public.mv_reproducoes_artista ORDER BY reproducoes DESC;
SELECT nome, public.fn_duracao_playlist(id_playlist) FROM public.playlist;
```

Estes devem **falhar**, mostrando a integridade:

```sql
UPDATE public.musica SET duracao = 0 WHERE id_musica = 1;
INSERT INTO public.historico_reproducao (id_usuario, id_musica, data_hora) VALUES (1, 1, '2000-01-01');
DELETE FROM public.artista WHERE id_artista = 1;
```

## Perguntas prováveis

- **Por que visão materializada?** Guarda o resultado pronto; a leitura é rápida, mas precisa
  de atualização: `CALL public.pr_atualizar_materializadas();`
- **Como evitam injeção de SQL?** Os valores dos cadastros vão como parâmetros do psycopg2,
  nunca concatenados. O Terminal executa SQL livre de propósito, com as permissões do usuário do banco.
- **Como a senha é guardada?** Com scrypt e sal aleatório (`src/Operacoes/senha.py`).
- **Por que um gatilho?** A regra "não ouvir antes de se cadastrar" envolve duas tabelas, e um
  `CHECK` só enxerga a própria linha.
- **Por que criar índices nas chaves estrangeiras?** O PostgreSQL não os cria sozinho, e eles
  ajudam junções e exclusões.

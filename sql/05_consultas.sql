-- Um exemplo de consulta por recurso SQL. Todas rodam sobre os dados de 02_dados.sql.

-- ===== SQL BÁSICO =====

-- DISTINCT
SELECT DISTINCT pais_origem FROM public.artista ORDER BY pais_origem;

-- WHERE com AND, OR e NOT
SELECT titulo, duracao FROM public.musica
WHERE (duracao > 200 OR numero_faixa = 1) AND NOT id_genero = 1;

-- Expressão aritmética, ROUND e alias
SELECT titulo, round(duracao / 60.0, 2) AS minutos FROM public.musica;

-- LIKE e ILIKE
SELECT nome FROM public.usuario WHERE nome LIKE 'A%' OR nome ILIKE '%lima%';

-- BETWEEN
SELECT titulo, data_lancamento FROM public.album
WHERE data_lancamento BETWEEN '2020-01-01' AND '2023-12-31';

-- ORDER BY, LIMIT e OFFSET
SELECT titulo, duracao FROM public.musica ORDER BY duracao DESC, titulo LIMIT 5 OFFSET 2;

-- IS NULL (valor nulo gerado por junção externa)
SELECT artista FROM public.vw_artistas_albuns WHERE album IS NULL;

-- ===== TEXTO, DATA E CONDICIONAIS =====

-- UPPER, LOWER, LENGTH e TRIM
SELECT upper(nome) AS maiusculas, lower(nome) AS minusculas, length(trim(nome)) AS tamanho
FROM public.usuario;

-- Concatenação e SUBSTRING
SELECT substring(titulo FROM 1 FOR 3) || '...' AS abreviado FROM public.musica LIMIT 5;

-- EXTRACT, AGE e CURRENT_DATE
SELECT nome, extract(year FROM age(current_date, data_nascimento)) AS idade FROM public.usuario;

-- CAST
SELECT titulo, CAST(duracao AS VARCHAR) || ' s' AS duracao FROM public.musica LIMIT 5;

-- CASE
SELECT titulo, CASE WHEN duracao < 180 THEN 'curta'
                    WHEN duracao < 240 THEN 'média'
                    ELSE 'longa' END AS classificacao
FROM public.musica;

-- COALESCE
SELECT usuario, COALESCE(playlist, '(sem playlist)') AS playlist FROM public.vw_usuarios_playlists;

-- NULLIF
SELECT playlist, duracao_total / NULLIF(faixas, 0) AS media FROM public.mv_resumo_playlist;

-- ===== AGREGAÇÃO =====

-- COUNT, SUM, AVG, MIN e MAX
SELECT count(*) AS total, sum(duracao) AS soma, round(avg(duracao), 1) AS media,
       min(duracao) AS menor, max(duracao) AS maior
FROM public.musica;

-- GROUP BY e HAVING
SELECT g.nome, count(*) AS musicas
FROM public.musica m JOIN public.genero g USING (id_genero)
GROUP BY g.nome HAVING count(*) >= 4;

-- ===== OPERAÇÕES DE CONJUNTO =====

-- UNION
SELECT nome FROM public.genero UNION SELECT nome FROM public.playlist;

-- INTERSECT: usuários com playlist e com histórico
SELECT id_usuario FROM public.playlist
INTERSECT SELECT id_usuario FROM public.historico_reproducao;

-- EXCEPT: usuários sem histórico
SELECT id_usuario FROM public.usuario
EXCEPT SELECT id_usuario FROM public.historico_reproducao;

-- ===== SUBCONSULTAS =====

-- IN
SELECT titulo FROM public.musica WHERE id_musica IN (SELECT id_musica FROM public.playlist_musica);

-- EXISTS correlacionada
SELECT u.nome FROM public.usuario u
WHERE EXISTS (SELECT 1 FROM public.playlist p WHERE p.id_usuario = u.id_usuario);

-- SOME
SELECT titulo FROM public.musica
WHERE duracao > SOME (SELECT duracao FROM public.musica WHERE id_genero = 2);

-- ALL
SELECT titulo FROM public.musica WHERE duracao >= ALL (SELECT duracao FROM public.musica);

-- Subconsulta escalar
SELECT titulo, round(duracao - (SELECT avg(duracao) FROM public.musica), 1) AS diferenca
FROM public.musica;

-- Subconsulta no FROM
SELECT avg(t.total) AS media_por_album
FROM (SELECT count(*) AS total FROM public.musica GROUP BY id_album) AS t;

-- WITH
WITH totais AS (
    SELECT id_usuario, count(*) AS total FROM public.historico_reproducao GROUP BY id_usuario
)
SELECT u.nome, t.total FROM totais t JOIN public.usuario u USING (id_usuario)
WHERE t.total = (SELECT max(total) FROM totais);

-- ===== JUNÇÕES =====

-- NATURAL JOIN (a única coluna em comum é id_artista)
SELECT titulo, nome_artistico FROM public.album NATURAL JOIN public.artista;

-- INNER JOIN
SELECT m.titulo, al.titulo AS album
FROM public.musica m INNER JOIN public.album al ON al.id_album = m.id_album;

-- LEFT JOIN
SELECT u.nome, p.nome AS playlist FROM public.usuario u LEFT JOIN public.playlist p USING (id_usuario);

-- RIGHT JOIN
SELECT m.titulo, g.nome AS genero FROM public.musica m RIGHT JOIN public.genero g USING (id_genero);

-- FULL JOIN
SELECT p.nome AS playlist, pm.id_musica
FROM public.playlist p FULL JOIN public.playlist_musica pm USING (id_playlist);

-- CROSS JOIN
SELECT g.nome, p.plano
FROM public.genero g CROSS JOIN (SELECT DISTINCT plano FROM public.usuario) AS p;

-- ===== SQL AVANÇADO =====

-- Função própria
SELECT nome, public.fn_duracao_playlist(id_playlist) AS segundos FROM public.playlist;

-- Procedimento próprio
CALL public.pr_atualizar_materializadas();

-- RANK e DENSE_RANK
SELECT musica, reproducoes, rank() OVER (ORDER BY reproducoes DESC) AS posicao,
       dense_rank() OVER (ORDER BY reproducoes DESC) AS posicao_densa
FROM public.mv_reproducoes_musica;

-- ROW_NUMBER com PARTITION BY
SELECT id_album, titulo, row_number() OVER (PARTITION BY id_album ORDER BY duracao DESC) AS posicao
FROM public.musica;

-- Janela deslizante
SELECT mes, reproducoes,
       avg(reproducoes) OVER (ORDER BY mes ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) AS media_movel
FROM public.mv_reproducoes_mes;

-- WITH RECURSIVE: faixas da playlist 1 com o tempo acumulado
WITH RECURSIVE fila(ordem, musica, acumulado) AS (
    SELECT ordem, musica, duracao::bigint
    FROM public.vw_playlist_faixas WHERE id_playlist = 1 AND ordem = 1
    UNION ALL
    SELECT v.ordem, v.musica, f.acumulado + v.duracao
    FROM fila f JOIN public.vw_playlist_faixas v ON v.id_playlist = 1 AND v.ordem = f.ordem + 1
)
SELECT * FROM fila;

-- ROLLUP
SELECT plano, genero, sum(reproducoes) AS total
FROM public.mv_reproducoes_plano GROUP BY ROLLUP (plano, genero);

-- CUBE
SELECT plano, genero, sum(reproducoes) AS total
FROM public.mv_reproducoes_plano GROUP BY CUBE (plano, genero);

-- ===== MODIFICAÇÃO E TRANSAÇÃO (o ROLLBACK desfaz tudo) =====

BEGIN;
INSERT INTO public.genero (nome) VALUES ('Gênero temporário');
UPDATE public.genero SET nome = 'Gênero alterado' WHERE nome = 'Gênero temporário';
DELETE FROM public.genero WHERE nome = 'Gênero alterado';
ROLLBACK;

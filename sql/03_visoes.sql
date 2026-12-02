-- 10 visões e 10 visões materializadas com junções internas e externas.
-- Executar depois de 02_dados.sql (as materializadas guardam os dados do momento).
BEGIN;

-- ===== VISÕES =====

-- 1. Junção interna: catálogo completo.
CREATE VIEW public.vw_catalogo AS
SELECT m.id_musica, m.titulo AS musica, m.duracao, al.titulo AS album,
       ar.nome_artistico AS artista, g.nome AS genero
FROM public.musica m
INNER JOIN public.album al ON al.id_album = m.id_album
INNER JOIN public.artista ar ON ar.id_artista = al.id_artista
INNER JOIN public.genero g ON g.id_genero = m.id_genero;

-- 2. Junção interna: conteúdo das playlists, com a ordem de cada faixa.
CREATE VIEW public.vw_playlist_faixas AS
SELECT p.id_playlist, p.nome AS playlist, pm.ordem, m.titulo AS musica, m.duracao
FROM public.playlist p
INNER JOIN public.playlist_musica pm ON pm.id_playlist = p.id_playlist
INNER JOIN public.musica m ON m.id_musica = pm.id_musica;

-- 3. Junção interna: histórico legível, sem e-mail nem senha.
CREATE VIEW public.vw_historico_detalhado AS
SELECT h.id_historico, u.nome AS usuario, m.titulo AS musica, h.data_hora
FROM public.historico_reproducao h
INNER JOIN public.usuario u ON u.id_usuario = h.id_usuario
INNER JOIN public.musica m ON m.id_musica = h.id_musica;

-- 4. Junção interna com filtro: playlists públicas e seus donos.
CREATE VIEW public.vw_playlists_publicas AS
SELECT p.id_playlist, p.nome AS playlist, p.descricao, u.nome AS dono
FROM public.playlist p
INNER JOIN public.usuario u ON u.id_usuario = p.id_usuario
WHERE p.visibilidade = 'Pública';

-- 5. LEFT JOIN: todos os artistas, mesmo sem álbum.
CREATE VIEW public.vw_artistas_albuns AS
SELECT ar.id_artista, ar.nome_artistico AS artista, al.titulo AS album, al.data_lancamento
FROM public.artista ar
LEFT JOIN public.album al ON al.id_artista = ar.id_artista;

-- 6. LEFT JOIN: todos os usuários, mesmo sem playlist.
CREATE VIEW public.vw_usuarios_playlists AS
SELECT u.id_usuario, u.nome AS usuario, u.plano, p.nome AS playlist
FROM public.usuario u
LEFT JOIN public.playlist p ON p.id_usuario = u.id_usuario;

-- 7. LEFT JOIN como antijunção: músicas nunca reproduzidas.
CREATE VIEW public.vw_musicas_nunca_tocadas AS
SELECT m.id_musica, m.titulo AS musica
FROM public.musica m
LEFT JOIN public.historico_reproducao h ON h.id_musica = m.id_musica
WHERE h.id_historico IS NULL;

-- 8. RIGHT JOIN: todos os gêneros, mesmo sem música.
CREATE VIEW public.vw_generos_musicas AS
SELECT g.id_genero, g.nome AS genero, m.titulo AS musica
FROM public.musica m
RIGHT JOIN public.genero g ON g.id_genero = m.id_genero;

-- 9. FULL JOIN: inclui músicas sem playlist e playlists vazias.
CREATE VIEW public.vw_musicas_e_playlists AS
SELECT m.titulo AS musica, p.nome AS playlist
FROM public.musica m
LEFT JOIN public.playlist_musica pm ON pm.id_musica = m.id_musica
FULL JOIN public.playlist p ON p.id_playlist = pm.id_playlist;

-- 10. Junções interna e externa: última reprodução de cada usuário.
CREATE VIEW public.vw_ultima_reproducao AS
SELECT DISTINCT ON (u.id_usuario)
       u.id_usuario, u.nome AS usuario, r.musica, r.data_hora
FROM public.usuario u
LEFT JOIN (
    SELECT h.id_usuario, h.id_historico, m.titulo AS musica, h.data_hora
    FROM public.historico_reproducao h
    INNER JOIN public.musica m ON m.id_musica = h.id_musica
) r ON r.id_usuario = u.id_usuario
ORDER BY u.id_usuario, r.data_hora DESC NULLS LAST, r.id_historico DESC;

-- ===== VISÕES MATERIALIZADAS =====

-- 1. Reproduções por música (LEFT JOIN).
CREATE MATERIALIZED VIEW public.mv_reproducoes_musica AS
SELECT m.id_musica, m.titulo AS musica, COUNT(h.id_historico) AS reproducoes
FROM public.musica m
LEFT JOIN public.historico_reproducao h ON h.id_musica = m.id_musica
GROUP BY m.id_musica, m.titulo;

-- 2. Reproduções por artista (LEFT JOIN).
CREATE MATERIALIZED VIEW public.mv_reproducoes_artista AS
SELECT ar.id_artista, ar.nome_artistico AS artista, COUNT(h.id_historico) AS reproducoes
FROM public.artista ar
LEFT JOIN public.album al ON al.id_artista = ar.id_artista
LEFT JOIN public.musica m ON m.id_album = al.id_album
LEFT JOIN public.historico_reproducao h ON h.id_musica = m.id_musica
GROUP BY ar.id_artista, ar.nome_artistico;

-- 3. Reproduções por gênero (INNER e RIGHT JOIN).
CREATE MATERIALIZED VIEW public.mv_reproducoes_genero AS
SELECT g.id_genero, g.nome AS genero, COUNT(h.id_historico) AS reproducoes
FROM public.historico_reproducao h
INNER JOIN public.musica m ON m.id_musica = h.id_musica
RIGHT JOIN public.genero g ON g.id_genero = m.id_genero
GROUP BY g.id_genero, g.nome;

-- 4. Faixas e duração total por álbum (LEFT JOIN).
CREATE MATERIALIZED VIEW public.mv_resumo_album AS
SELECT al.id_album, al.titulo AS album, COUNT(m.id_musica) AS faixas,
       COALESCE(SUM(m.duracao), 0) AS duracao_total
FROM public.album al
LEFT JOIN public.musica m ON m.id_album = al.id_album
GROUP BY al.id_album, al.titulo;

-- 5. Faixas e duração total por playlist, inclusive vazias (LEFT JOIN).
CREATE MATERIALIZED VIEW public.mv_resumo_playlist AS
SELECT p.id_playlist, p.nome AS playlist, COUNT(m.id_musica) AS faixas,
       COALESCE(SUM(m.duracao), 0) AS duracao_total
FROM public.playlist p
LEFT JOIN public.playlist_musica pm ON pm.id_playlist = p.id_playlist
LEFT JOIN public.musica m ON m.id_musica = pm.id_musica
GROUP BY p.id_playlist, p.nome;

-- 6. Tempo ouvido por usuário (LEFT JOIN).
CREATE MATERIALIZED VIEW public.mv_tempo_usuario AS
SELECT u.id_usuario, u.nome AS usuario, COALESCE(SUM(m.duracao), 0) AS segundos_ouvidos
FROM public.usuario u
LEFT JOIN public.historico_reproducao h ON h.id_usuario = u.id_usuario
LEFT JOIN public.musica m ON m.id_musica = h.id_musica
GROUP BY u.id_usuario, u.nome;

-- 7. Reproduções por plano e gênero (INNER JOIN).
CREATE MATERIALIZED VIEW public.mv_reproducoes_plano AS
SELECT u.plano, g.nome AS genero, COUNT(*) AS reproducoes
FROM public.historico_reproducao h
INNER JOIN public.usuario u ON u.id_usuario = h.id_usuario
INNER JOIN public.musica m ON m.id_musica = h.id_musica
INNER JOIN public.genero g ON g.id_genero = m.id_genero
GROUP BY u.plano, g.nome;

-- 8. Reproduções por mês (INNER JOIN).
CREATE MATERIALIZED VIEW public.mv_reproducoes_mes AS
SELECT date_trunc('month', h.data_hora)::date AS mes, COUNT(*) AS reproducoes,
       SUM(m.duracao) AS segundos
FROM public.historico_reproducao h
INNER JOIN public.musica m ON m.id_musica = h.id_musica
GROUP BY date_trunc('month', h.data_hora)::date;

-- 9. Em quantas playlists cada música aparece (RIGHT JOIN).
CREATE MATERIALIZED VIEW public.mv_popularidade_playlist AS
SELECT m.id_musica, m.titulo AS musica, COUNT(pm.id_playlist) AS playlists
FROM public.playlist_musica pm
RIGHT JOIN public.musica m ON m.id_musica = pm.id_musica
GROUP BY m.id_musica, m.titulo;

-- 10. Gêneros distintos ouvidos por usuário (LEFT JOIN).
CREATE MATERIALIZED VIEW public.mv_diversidade_usuario AS
SELECT u.id_usuario, u.nome AS usuario, COUNT(DISTINCT m.id_genero) AS generos_distintos
FROM public.usuario u
LEFT JOIN public.historico_reproducao h ON h.id_usuario = u.id_usuario
LEFT JOIN public.musica m ON m.id_musica = h.id_musica
GROUP BY u.id_usuario, u.nome;

COMMIT;

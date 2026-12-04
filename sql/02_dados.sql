-- Dados fictícios para todas as tabelas. Executar em banco recém-criado.
-- A senha de demonstração de todos os usuários é scutify-demo (guardada com scrypt).
BEGIN;

-- USUARIO
INSERT INTO public.usuario (id_usuario, nome, email, senha, data_nascimento, plano, data_cadastro) VALUES
    (1, 'Ana Souza', 'usuario1@example.com', 'scrypt$0dca788b2ad9736278c9c987f48c778b$adeaa97e2ac7a53f98a1e00d4d2811ac0f96085b2ac2d23af1bba5b8ac9ddc32', '1990-01-10', 'Premium', '2026-01-05 10:00:00'),
    (2, 'Bruno Lima', 'usuario2@example.com', 'scrypt$21e02f452a8e5748db40f524b49d593d$65f8dc5d1a48f308bb2e2419de7991accb2fbf36a7d5482f604c7de9e86cb7ca', '1991-02-11', 'Gratuito', '2026-02-05 10:00:00'),
    (3, 'Carla Mendes', 'usuario3@example.com', 'scrypt$e50753a8ee018b09b14bb2b160589385$a2b921efdb197bd7412e7c8a78a419cfd2ca8717eb575879a0dbf0d28f4cf7a4', '1992-03-12', 'Básico', '2026-03-05 10:00:00'),
    (4, 'Diego Rocha', 'usuario4@example.com', 'scrypt$e60e32a166add5763b8087e28b0b85d2$a76eb53d7bea99950e830ce078275678b5fc92214da241608de48267d18aa9de', '1993-04-13', 'Premium', '2026-04-05 10:00:00'),
    (5, 'Elisa Prado', 'usuario5@example.com', 'scrypt$c98069c393b925f4e9a90940048137ee$eaa2ec4e61448b7f96af37d8120a519a5255be79e1f8566ccbaa1b9da08cd346', '1994-05-14', 'Gratuito', '2026-05-05 10:00:00'),
    (6, 'Fábio Nunes', 'usuario6@example.com', 'scrypt$27c5261fa0a87303a60c351a91acc3db$d049258427c233d5956b954aefe43d7ae3a15d944dd5e373c15e04a3614ddaf3', '1995-06-15', 'Básico', '2026-06-05 10:00:00'),
    (7, 'Gabriela Reis', 'usuario7@example.com', 'scrypt$dde1f2f57edb3737f1bee6f657db818b$0f57042cc9478c717e60bab51e732555a2326acce4db401ea6fc6bab8576dd8f', '1996-07-16', 'Premium', '2026-01-05 10:00:00'),
    (8, 'Hugo Teixeira', 'usuario8@example.com', 'scrypt$de042f32c6898fde140fe90b99fd1ecc$defabcfff0073d105d4c7664bba61f664f4374514da3d2a905e06f0001db788f', '1997-08-17', 'Gratuito', '2026-02-05 10:00:00'),
    (9, 'Iara Campos', 'usuario9@example.com', 'scrypt$4821dc6bb052118517b610476250752c$1b0ee9fae0e7a0299ab8633670d414dcdc94ea7ca0fd42559f2e1c6fbb2a069e', '1998-09-18', 'Básico', '2026-03-05 10:00:00'),
    (10, 'João Batista', 'usuario10@example.com', 'scrypt$56094a8b0170cec18bf28bdd444850ce$4c206ea9bfbbe71ef7faeead3efdcd2cbb515df5398d8a495e44dc3fbeeb919f', '1999-01-10', 'Premium', '2026-04-05 10:00:00');

-- ARTISTA
INSERT INTO public.artista (id_artista, nome_artistico, biografia, pais_origem, foto) VALUES
    (1, 'Lua de Barro', 'Artista fictício de demonstração: Lua de Barro.', 'Brasil', 'fotos/artista_1.jpg'),
    (2, 'Trio Cerrado', 'Artista fictício de demonstração: Trio Cerrado.', 'Brasil', 'fotos/artista_2.jpg'),
    (3, 'Northern Static', 'Artista fictício de demonstração: Northern Static.', 'Canadá', 'fotos/artista_3.jpg'),
    (4, 'Marea Alta', 'Artista fictício de demonstração: Marea Alta.', 'Argentina', 'fotos/artista_4.jpg'),
    (5, 'Vento Sul', 'Artista fictício de demonstração: Vento Sul.', 'Brasil', 'fotos/artista_5.jpg'),
    (6, 'Neon Harbor', 'Artista fictício de demonstração: Neon Harbor.', 'Estados Unidos', 'fotos/artista_6.jpg'),
    (7, 'Fado Novo', 'Artista fictício de demonstração: Fado Novo.', 'Portugal', 'fotos/artista_7.jpg'),
    (8, 'Estreante Solo', 'Artista fictício de demonstração: Estreante Solo.', 'Brasil', 'fotos/artista_8.jpg');

-- GENERO
INSERT INTO public.genero (id_genero, nome) VALUES
    (1, 'MPB'),
    (2, 'Rock'),
    (3, 'Samba'),
    (4, 'Eletrônica'),
    (5, 'Forró'),
    (6, 'Pop'),
    (7, 'Fado'),
    (8, 'Jazz');

-- ALBUM
INSERT INTO public.album (id_album, titulo, data_lancamento, capa, id_artista) VALUES
    (1, 'Terra Molhada', '2016-01-20', 'capas/album_1.jpg', 1),
    (2, 'Noite Clara', '2017-02-20', 'capas/album_2.jpg', 1),
    (3, 'Estrada de Chão', '2018-03-20', 'capas/album_3.jpg', 2),
    (4, 'Signal Lost', '2019-04-20', 'capas/album_4.jpg', 3),
    (5, 'Cold Lights', '2020-05-20', 'capas/album_5.jpg', 3),
    (6, 'Orillas', '2021-06-20', 'capas/album_6.jpg', 4),
    (7, 'Pampa', '2022-07-20', 'capas/album_7.jpg', 5),
    (8, 'Harbor Nights', '2023-08-20', 'capas/album_8.jpg', 6),
    (9, 'Saudade Nova', '2024-09-20', 'capas/album_9.jpg', 7),
    (10, 'Cais', '2025-01-20', 'capas/album_10.jpg', 7);

-- MUSICA
INSERT INTO public.musica (id_musica, titulo, duracao, numero_faixa, arquivo_audio, id_album, id_genero) VALUES
    (1, 'Chuva Mansa', 222, 1, 'audio/musica_01.mp3', 1, 1),
    (2, 'Barro', 178, 2, 'audio/musica_02.mp3', 1, 1),
    (3, 'Janela Aberta', 241, 3, 'audio/musica_03.mp3', 1, 1),
    (4, 'Clarão', 306, 1, 'audio/musica_04.mp3', 2, 1),
    (5, 'Madrugada', 152, 2, 'audio/musica_05.mp3', 2, 1),
    (6, 'Silêncio', 158, 3, 'audio/musica_06.mp3', 2, 1),
    (7, 'Poeira', 277, 1, 'audio/musica_07.mp3', 3, 5),
    (8, 'Sanfona Velha', 164, 2, 'audio/musica_08.mp3', 3, 5),
    (9, 'Porteira', 233, 3, 'audio/musica_09.mp3', 3, 5),
    (10, 'Static', 289, 1, 'audio/musica_10.mp3', 4, 2),
    (11, 'Lost Signal', 154, 2, 'audio/musica_11.mp3', 4, 2),
    (12, 'Radio Ghost', 269, 3, 'audio/musica_12.mp3', 4, 2),
    (13, 'Cold Light', 194, 1, 'audio/musica_13.mp3', 5, 2),
    (14, 'Winter Road', 149, 2, 'audio/musica_14.mp3', 5, 2),
    (15, 'Glass', 162, 3, 'audio/musica_15.mp3', 5, 2),
    (16, 'Orilla', 251, 1, 'audio/musica_16.mp3', 6, 6),
    (17, 'Marea', 247, 2, 'audio/musica_17.mp3', 6, 6),
    (18, 'Sal', 157, 3, 'audio/musica_18.mp3', 6, 6),
    (19, 'Pampa', 201, 1, 'audio/musica_19.mp3', 7, 3),
    (20, 'Minuano', 163, 2, 'audio/musica_20.mp3', 7, 3),
    (21, 'Fogo de Chão', 281, 3, 'audio/musica_21.mp3', 7, 3),
    (22, 'Harbor', 248, 1, 'audio/musica_22.mp3', 8, 4),
    (23, 'Night Drive', 155, 2, 'audio/musica_23.mp3', 8, 4),
    (24, 'Neon', 284, 3, 'audio/musica_24.mp3', 8, 4),
    (25, 'Saudade', 171, 1, 'audio/musica_25.mp3', 9, 7),
    (26, 'Rua Antiga', 197, 2, 'audio/musica_26.mp3', 9, 7),
    (27, 'Guitarra', 301, 3, 'audio/musica_27.mp3', 9, 7),
    (28, 'Cais', 300, 1, 'audio/musica_28.mp3', 10, 7),
    (29, 'Partida', 289, 2, 'audio/musica_29.mp3', 10, 7),
    (30, 'Regresso', 155, 3, 'audio/musica_30.mp3', 10, 7);

-- PLAYLIST
INSERT INTO public.playlist (id_playlist, nome, descricao, visibilidade, id_usuario) VALUES
    (1, 'Manhã Tranquila', 'Seleção Manhã Tranquila', 'Pública', 1),
    (2, 'Treino', 'Seleção Treino', 'Privada', 1),
    (3, 'Viagem', 'Seleção Viagem', 'Pública', 2),
    (4, 'Estudo', 'Seleção Estudo', 'Pública', 3),
    (5, 'Festa Junina', 'Seleção Festa Junina', 'Pública', 4),
    (6, 'Noite', 'Seleção Noite', 'Privada', 5),
    (7, 'Favoritas', 'Seleção Favoritas', 'Pública', 6),
    (8, 'Para Organizar', 'Seleção Para Organizar', 'Privada', 7);

-- PLAYLIST_MUSICA
INSERT INTO public.playlist_musica (id_playlist, id_musica, ordem, data_inclusao) VALUES
    (1, 19, 1, '2026-07-01 12:00:00'),
    (1, 13, 2, '2026-07-02 12:00:00'),
    (1, 2, 3, '2026-07-03 12:00:00'),
    (1, 8, 4, '2026-07-04 12:00:00'),
    (1, 18, 5, '2026-07-05 12:00:00'),
    (2, 5, 1, '2026-07-01 12:00:00'),
    (2, 10, 2, '2026-07-02 12:00:00'),
    (2, 14, 3, '2026-07-03 12:00:00'),
    (2, 18, 4, '2026-07-04 12:00:00'),
    (2, 4, 5, '2026-07-05 12:00:00'),
    (3, 19, 1, '2026-07-01 12:00:00'),
    (3, 10, 2, '2026-07-02 12:00:00'),
    (3, 18, 3, '2026-07-03 12:00:00'),
    (3, 27, 4, '2026-07-04 12:00:00'),
    (3, 22, 5, '2026-07-05 12:00:00'),
    (4, 6, 1, '2026-07-01 12:00:00'),
    (4, 4, 2, '2026-07-02 12:00:00'),
    (4, 19, 3, '2026-07-03 12:00:00'),
    (4, 21, 4, '2026-07-04 12:00:00'),
    (4, 7, 5, '2026-07-05 12:00:00'),
    (5, 12, 1, '2026-07-01 12:00:00'),
    (5, 4, 2, '2026-07-02 12:00:00'),
    (5, 18, 3, '2026-07-03 12:00:00'),
    (5, 23, 4, '2026-07-04 12:00:00'),
    (5, 3, 5, '2026-07-05 12:00:00'),
    (6, 19, 1, '2026-07-01 12:00:00'),
    (6, 2, 2, '2026-07-02 12:00:00'),
    (6, 20, 3, '2026-07-03 12:00:00'),
    (6, 7, 4, '2026-07-04 12:00:00'),
    (6, 16, 5, '2026-07-05 12:00:00'),
    (7, 22, 1, '2026-07-01 12:00:00'),
    (7, 18, 2, '2026-07-02 12:00:00'),
    (7, 14, 3, '2026-07-03 12:00:00'),
    (7, 25, 4, '2026-07-04 12:00:00'),
    (7, 11, 5, '2026-07-05 12:00:00');

-- HISTORICO_REPRODUCAO
INSERT INTO public.historico_reproducao (id_historico, id_usuario, id_musica, data_hora) VALUES
    (1, 8, 19, '2026-10-12 16:15:00'),
    (2, 3, 23, '2026-08-03 16:33:00'),
    (3, 8, 11, '2026-10-10 09:07:00'),
    (4, 9, 14, '2026-08-25 17:09:00'),
    (5, 8, 14, '2026-07-22 09:48:00'),
    (6, 9, 19, '2026-09-11 18:38:00'),
    (7, 8, 19, '2026-10-03 09:17:00'),
    (8, 8, 23, '2026-07-02 16:41:00'),
    (9, 8, 10, '2026-10-22 18:01:00'),
    (10, 8, 12, '2026-08-20 10:31:00'),
    (11, 1, 7, '2026-09-05 14:25:00'),
    (12, 7, 16, '2026-07-06 21:25:00'),
    (13, 9, 9, '2026-08-27 20:55:00'),
    (14, 9, 9, '2026-10-12 19:14:00'),
    (15, 3, 3, '2026-08-05 14:42:00'),
    (16, 4, 1, '2026-10-27 12:16:00'),
    (17, 5, 1, '2026-08-14 18:39:00'),
    (18, 6, 5, '2026-11-20 08:29:00'),
    (19, 9, 13, '2026-10-13 19:06:00'),
    (20, 8, 21, '2026-10-02 13:04:00'),
    (21, 4, 15, '2026-08-04 17:38:00'),
    (22, 1, 4, '2026-07-19 11:34:00'),
    (23, 2, 12, '2026-11-01 09:55:00'),
    (24, 4, 20, '2026-10-05 15:22:00'),
    (25, 6, 16, '2026-07-04 22:29:00'),
    (26, 8, 16, '2026-09-03 11:06:00'),
    (27, 6, 24, '2026-09-16 12:33:00'),
    (28, 1, 7, '2026-11-12 11:44:00'),
    (29, 9, 1, '2026-11-10 09:44:00'),
    (30, 5, 17, '2026-09-06 18:49:00'),
    (31, 4, 18, '2026-11-25 17:40:00'),
    (32, 4, 20, '2026-08-26 14:52:00'),
    (33, 7, 24, '2026-08-07 22:22:00'),
    (34, 1, 1, '2026-09-16 15:12:00'),
    (35, 6, 15, '2026-09-12 09:14:00'),
    (36, 2, 8, '2026-10-07 17:13:00'),
    (37, 8, 20, '2026-11-27 07:30:00'),
    (38, 6, 26, '2026-07-27 10:58:00'),
    (39, 7, 26, '2026-08-16 12:27:00'),
    (40, 6, 3, '2026-10-15 19:47:00'),
    (41, 2, 24, '2026-08-06 11:01:00'),
    (42, 3, 19, '2026-10-26 11:39:00'),
    (43, 8, 22, '2026-09-05 11:01:00'),
    (44, 1, 26, '2026-07-17 11:27:00'),
    (45, 4, 27, '2026-08-01 15:13:00'),
    (46, 5, 17, '2026-08-25 17:16:00'),
    (47, 9, 14, '2026-08-02 18:57:00'),
    (48, 8, 22, '2026-11-27 20:52:00'),
    (49, 9, 5, '2026-11-05 07:55:00'),
    (50, 8, 25, '2026-08-20 07:49:00'),
    (51, 3, 6, '2026-08-16 10:35:00'),
    (52, 1, 11, '2026-11-17 22:50:00'),
    (53, 2, 18, '2026-07-08 13:17:00'),
    (54, 1, 25, '2026-07-17 21:35:00'),
    (55, 1, 25, '2026-07-15 17:39:00'),
    (56, 9, 20, '2026-11-07 15:28:00'),
    (57, 9, 18, '2026-10-17 14:44:00'),
    (58, 9, 9, '2026-11-07 21:08:00'),
    (59, 7, 4, '2026-10-15 17:04:00'),
    (60, 4, 14, '2026-07-07 16:50:00');

-- Ajusta as sequências, pois os IDs foram informados acima.
SELECT setval('public.usuario_id_seq', (SELECT max(id_usuario) FROM public.usuario));
SELECT setval('public.artista_id_seq', (SELECT max(id_artista) FROM public.artista));
SELECT setval('public.genero_id_seq', (SELECT max(id_genero) FROM public.genero));
SELECT setval('public.album_id_seq', (SELECT max(id_album) FROM public.album));
SELECT setval('public.musica_id_seq', (SELECT max(id_musica) FROM public.musica));
SELECT setval('public.playlist_id_seq', (SELECT max(id_playlist) FROM public.playlist));
SELECT setval('public.historico_reproducao_id_seq', (SELECT max(id_historico) FROM public.historico_reproducao));

COMMIT;

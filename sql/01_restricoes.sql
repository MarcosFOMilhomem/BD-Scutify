-- Restrições de integridade e índices. Executar depois de BD-Scutify.sql.
-- Em um banco já usado, falha (sem alterar nada) se houver dados que violem as regras.
BEGIN;

ALTER TABLE public.usuario
    ADD CONSTRAINT ck_usuario_plano CHECK (plano IN ('Gratuito', 'Básico', 'Premium')),
    ADD CONSTRAINT ck_usuario_email CHECK (email LIKE '%_@_%');

ALTER TABLE public.musica
    ADD CONSTRAINT ck_musica_duracao CHECK (duracao > 0),
    ADD CONSTRAINT ck_musica_faixa CHECK (numero_faixa > 0),
    ADD CONSTRAINT uq_musica_album_faixa UNIQUE (id_album, numero_faixa);

ALTER TABLE public.playlist
    ADD CONSTRAINT ck_playlist_visibilidade CHECK (visibilidade IN ('Pública', 'Privada'));

ALTER TABLE public.playlist_musica
    ADD CONSTRAINT ck_playlist_musica_ordem CHECK (ordem > 0),
    ADD CONSTRAINT uq_playlist_musica_ordem UNIQUE (id_playlist, ordem);

-- O PostgreSQL não cria índices para chaves estrangeiras automaticamente.
-- musica(id_album) e playlist_musica(id_playlist) já são prefixos de índices únicos.
CREATE INDEX ix_album_artista ON public.album (id_artista);
CREATE INDEX ix_musica_genero ON public.musica (id_genero);
CREATE INDEX ix_playlist_usuario ON public.playlist (id_usuario);
CREATE INDEX ix_playlist_musica_musica ON public.playlist_musica (id_musica);
CREATE INDEX ix_historico_usuario_data ON public.historico_reproducao (id_usuario, data_hora);
CREATE INDEX ix_historico_musica ON public.historico_reproducao (id_musica);

COMMIT;

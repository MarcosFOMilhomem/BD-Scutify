-- Função, procedimento e gatilho. Executar depois de 03_visoes.sql.
BEGIN;

-- Duração total de uma playlist, em segundos.
CREATE FUNCTION public.fn_duracao_playlist(p_playlist INTEGER)
RETURNS BIGINT LANGUAGE sql STABLE AS $$
    SELECT COALESCE(SUM(m.duracao), 0)
    FROM public.playlist_musica pm
    INNER JOIN public.musica m ON m.id_musica = pm.id_musica
    WHERE pm.id_playlist = p_playlist;
$$;

-- Atualiza todas as visões materializadas do Scutify.
CREATE PROCEDURE public.pr_atualizar_materializadas()
LANGUAGE plpgsql AS $$
DECLARE
    visao RECORD;
BEGIN
    FOR visao IN
        SELECT matviewname FROM pg_matviews
        WHERE schemaname = 'public' AND starts_with(matviewname, 'mv_')
    LOOP
        EXECUTE format('REFRESH MATERIALIZED VIEW public.%I', visao.matviewname);
    END LOOP;
END;
$$;

-- Regra entre tabelas, que um CHECK não expressa: ninguém ouve antes de se cadastrar.
CREATE FUNCTION public.fn_validar_reproducao()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.data_hora < (SELECT data_cadastro FROM public.usuario
                        WHERE id_usuario = NEW.id_usuario) THEN
        RAISE EXCEPTION 'A reprodução não pode ser anterior ao cadastro do usuário.';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER tg_validar_reproducao
BEFORE INSERT OR UPDATE ON public.historico_reproducao
FOR EACH ROW EXECUTE FUNCTION public.fn_validar_reproducao();

COMMIT;

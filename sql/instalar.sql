-- Monta o banco completo em um banco vazio:
--   psql -U postgres -d BD-Scutify -f sql/instalar.sql
\set ON_ERROR_STOP on
\encoding UTF8
\ir ../BD-Scutify.sql
\ir 01_restricoes.sql
\ir 02_dados.sql
\ir 03_visoes.sql
\ir 04_funcoes_gatilhos.sql

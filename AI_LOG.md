# Log de uso de inteligência artificial

Este registro descreve **como** a inteligência artificial generativa foi usada neste
projeto. A conclusão é curta:

> **A IA foi utilizada somente para a estrutura do projeto e para a ajuda no deploy,
> com micro ajustes pontuais. As regras de negócio, os fluxos de pagamento e a
> revisão final do código são responsabilidade do autor do projeto.**

## 1. Resumo

| Fase | Peso no projeto | Ferramenta |
| --- | --- | --- |
| Estrutura do projeto | desenho inicial das pastas, camadas, arquivos de configuração e roteiro de commits | Claude (Anthropic) |
| Ajuda no deploy | configuração do Neon + Render + Vercel e os micro ajustes que o ambiente publicado exigiu | opencode (modelo local) |

Nenhuma parte da IA escreveu as regras de negócio do produto (carrinho, checkout,
Pix, webhook, fila de operação) sem que o autor lesse, rodasse e testasse o
resultado.

## 2. Fase 1 — Estrutura do projeto

O que a IA propôs (e o autor revisou, ajustou e manteve):

- **Organização em duas partes**: `backend/` (API FastAPI) e `frontend/` (SPA React +
  Vite), com o `backend/` dividido em camadas (`routers`, `schemas`, `services`,
  `gateways`, `core`, `models`) e o `frontend/` dividido por *features*
  (`catalogo`, `checkout`, `pedidos`, `auth`, `admin`, `jogo`).
- **Arquivos de configuração**: `Dockerfile`, `docker-compose.yml`, `alembic.ini`,
  `.env.example` no backend e no front, `tsconfig`, `vite.config.ts`.
- **Roteiro de commits**: a divisão em commits pequenos e funcionais
  (`feat(...)`, `test(...)`, `docs`, `build(...)`), que é o padrão que o histórico do
  repositório segue.

## 3. Fase 2 — Ajuda no deploy (micro ajustes)

Todo o deploy está descrito em **[DEPLOY.md](DEPLOY.md)**. A IA cuja principal
contribuição foi nesta fase, e os ajustes que ela propôs e o autor aplicou:

| Ajuste | Motivo |
| --- | --- |
| `render.yaml` (blueprint do Render) | criar o serviço da API com as variáveis de ambiente, o health check e o plano free |
| `frontend/vercel.json` | build do Vite, rewrite de SPA e headers de segurança |
| Normalização da URL do Neon | o painel entrega `postgresql://...?sslmode=require&channel_binding=require`; a API converte para `postgresql+psycopg://`, remove o `pgbouncer=true` e preserva o TLS |
| Pool de conexões (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_RECYCLE`, `pool_pre_ping`) | o Neon serverless limita conexões e derruba conexões ociosas |
| `HEALTHCHECK` do Dockerfile usando `$PORT` | a porta fixa em 8000 deixava o container `unhealthy` no Render, que injeta a própria porta |
| Remoção do `rootDirectory` do `vercel.json` | a Vercel recusa essa propriedade (a Root Directory é ajuste do dashboard) |
| Remoção do `cleanUrls` do `vercel.json` | com ele ligado, a Vercel tira a extensão do destino do rewrite e as rotas da SPA (`/pedidos`) respondem 404 |
| `scripts/create_admin.py --redefinir-senha` | trocar a senha da conta de operação sem recriar a conta |
| Diagnóstico do ambiente publicado | `VITE_API_URL` vazia na Vercel, chave do Asaas colada com aspas no Render e token de webhook com menos de 32 caracteres (a API não subia) |
| Documentação | `DEPLOY.md`, seções de deploy dos READMEs e a tabela de problemas comuns |

## 4. O que a IA não fez

- Não definiu as regras de negócio, o contrato da API ou o desenho das telas.
- Não rodou o deploy: a criação das contas (Neon, Render, Vercel, Asaas), o cadastro
  das variáveis de ambiente e a publicação foram feitos pelo autor.
- Não substituiu a revisão do autor: cada trecho sugerido foi lido, executado e
  testado antes de entrar no repositório.

## 5. Como o resultado foi validado

- **Testes automatizados**: 208 testes do backend (pytest) e 22 do front (Vitest),
  todos passando.
- **Sandbox do Asaas**: criação de cobrança Pix com QR Code (imagem PNG em base64 e
  código copia-e-cola), confirmação simulada do pagamento, webhook com token errado
  (401) e com token certo (200).
- **Ambiente publicado** (Neon + Render + Vercel): `GET /health` e `GET /health/ready`,
  catálogo semeado, CORS com a origem da Vercel, checkout Pix com QR Code, idempotência
  (mesma `Idempotency-Key` devolve o mesmo pagamento), login e fila de operação da
  conta admin e a entrega real do webhook do Asaas gravada no Neon.

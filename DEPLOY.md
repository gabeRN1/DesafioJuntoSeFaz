# Deploy: Neon (banco) + Render (API) + Vercel (front)

Guia de ponta a ponta para colocar a loja no ar. Cada serviço é de uma plataforma
diferente porque cada uma resolve uma parte bem:

```
   navegador
      │  https://cartucho.vercel.app        (Vercel: HTML, CSS e JS)
      ▼
   Vercel ──HTTPS──▶ https://cartucho-api.onrender.com   (Render: FastAPI)
                                                   │
                                                   ▼
                                        Neon (PostgreSQL serverless)
                                                   │
                                                   ▼
                                        Asaas (gateway de pagamento)
```

| Parte | Onde | O que é |
| --- | --- | --- |
| Front | Vercel | SPA React/Vite (build estático) |
| API | Render | FastAPI em Docker (`backend/Dockerfile`) |
| Banco | Neon | PostgreSQL serverless (TLS obrigatório) |
| Gateway | Asaas | Pix e boleto no **sandbox** (o projeto é uma demonstração de portfólio) |

O repositório já vem com o que cada plataforma precisa:

- `render.yaml` — blueprint do Render (serviço, env vars e health check).
- `frontend/vercel.json` — build do Vite, rewrite de SPA e headers. A Vercel usa
  `frontend` como Root Directory (ajuste do dashboard), então é esse arquivo que vale.
- `backend/Dockerfile` — imagem da API, com `$PORT`, health check e migration na subida.
- `backend/app/core/config.py` — entende a URL do Neon (`postgresql://...`) e monta o pool.

> **Sandbox de propósito.** A API conversa com o Asaas **sandbox**
> (`https://api-sandbox.asaas.com/v3`), e a chave do gateway é a de sandbox. É o
> suficiente para demonstrar o fluxo completo (Pix, QR Code, webhook, aprovação
> manual) sem movimentar dinheiro real. Para ir para produção, bastam a chave de
> produção e `GATEWAY_BASE_URL=https://api.asaas.com/v3` no Render.

---

## 1. Neon (banco)

1. Crie uma conta em <https://neon.tech> e um projeto (escolha a região mais próxima do
   Render, para o ping ser curto).
2. Em **Connection Details**, pegue a **connection string "pooled"** (o host com
   `-pooler`). É ela que a API vai usar: o pooler do Neon segura as conexões e o app
   não estoura o limite do plano.
3. A URL tem este formato:

   ```
   postgresql://USER:SENHA@ep-xxx-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require
   ```

   A API normaliza essa URL sozinha: troca o esquema para `postgresql+psycopg://`
   (driver instalado) e remove parâmetros que o driver não entende (o `pgbouncer=true`
   que o painel adiciona, por exemplo). O `sslmode=require` é preservado — o Neon exige
   TLS e a conexão sem ele é recusada — e o `channel_binding=require` que o painel
   entrega hoje também é aceito pelo driver.
4. Guarde a URL. Ela vai para `DATABASE_URL` no Render. **Não** coloque no `.env`
   versionado nem no front: `VITE_*` vai para o navegador.

Notas:

- Use a URL **pooled** no Render. A URL direta (sem `-pooler`) funciona, mas cada
  processo da API abre uma conexão nova e o plano free do Neon derruba o app.
- O `sslmode=require` precisa continuar na URL. O Neon não aceita conexão sem TLS.

---

## 2. Render (API)

### 2.1 Pelo blueprint (recomendado)

1. No Render: **New → Blueprint** e aponte para o repositório.
2. O Render lê o `render.yaml` da raiz e cria o serviço `cartucho-api`.
3. Preencha as variáveis marcadas como `sync: false`:

   | Variável | Valor |
   | --- | --- |
   | `DATABASE_URL` | a URL pooled do Neon (passo 1) |
   | `GATEWAY_API_KEY` | chave da API do Asaas (`GATEWAY_BASE_URL` sandbox ou produção) |
   | `CORS_ORIGINS` | domínio do front na Vercel, sem barra: `https://cartucho.vercel.app` |

   `SECRET_KEY` e `GATEWAY_WEBHOOK_TOKEN` o Render gera sozinho (valores aleatórios
   seguros). Se preferir controlá-los, troque por `sync: false` e use
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
4. **Create Blueprint**. O primeiro deploy compila a imagem, roda
   `alembic upgrade head`, sincroniza o catálogo e sobe a API.

### 2.2 Pela dashboard (sem blueprint)

1. **New → Web Service** → repositório.
2. Runtime: **Docker**. Context: `./backend`. Dockerfile: `./backend/Dockerfile`.
3. Health check path: `/health`.
4. Plane: **Starter** (o plano free hiberna o serviço e derruba o webhook do Asaas).
5. As mesmas variáveis de ambiente da tabela acima.

### 2.3 O que acontece na subida

O `CMD` do Dockerfile roda, em ordem:

```sh
alembic upgrade head          # aplica as migrations pendentes (idempotente)
python -m scripts.seed_products # sincroniza o catálogo de jogos (idempotente)
uvicorn app.main:app --port $PORT ...
```

Ou seja: **deploy é só push no git**. O Render recompila, roda a migration e publica.

Endpoints úteis:

- `GET /health` → `{"status":"ok"}` (é o health check do Render).
- `GET /health/ready` → `200` só se o banco também responde; `503` se o banco falhar.
- `GET /docs` → Swagger da API.

Variáveis que valem ajustar:

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `WEB_CONCURRENCY` | `1` | processos uvicorn no container (mais CPU, mais conexões) |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `5` / `5` | conexões por processo (some com o `WEB_CONCURRENCY`) |
| `DB_POOL_RECYCLE` | `1800` | recicla conexões antigas (Neon derruba conexões ociosas) |
| `TRUSTED_PROXIES` | `*` | confia em `X-Forwarded-For` para o rate limit ver o IP real |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | validade do token de sessão |

---

## 3. Vercel (front)

1. No Vercel: **Add New → Project** e importe o repositório.
2. Em **Settings → Build & Deployment → Root Directory**, escolha **`frontend`**.
   Esse é o ajuste que aponta a build para a pasta certa — não existe
   `rootDirectory` dentro do `vercel.json` (a Vercel recusa a propriedade), e a
   Vercel só lê **um** arquivo de configuração por projeto: o `vercel.json` que
   fica na Root Directory, neste caso `frontend/vercel.json` (build `npm run
   build`, saída em `dist`, rewrite de SPA e headers).
3. Em **Settings → Environment Variables**, crie:

   | Nome | Valor |
   | --- | --- |
   | `VITE_API_URL` | `https://cartucho-api.onrender.com` (sem barra no final) |

4. **Deploy**. A primeira build roda `npm ci` e `npm run build`.
5. Anote o domínio final (ex.: `https://cartucho.vercel.app`).

Para publicar pela CLI:

```bash
cd frontend
npm i -g vercel
vercel            # primeiro deploy (pede login)
vercel --prod     # produção
```

Detalhes que já estão configurados:

- **SPA**: todo caminho que não é arquivo (`/pedidos`, `/pedido/:id`) reescreve para
  `index.html`, senão o React Router não encontra a rota.
- **Headers**: `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options` e
  `Permissions-Policy` em todas as respostas; cache de 1 ano nos assets com hash no
  nome e revalidação do `index.html`.
- **`VITE_API_URL` é a única configuração**: nenhuma chave do Asaas ou do banco vai
  para o navegador.

---

## 4. Ligando as pontas

### 4.1 CORS

O front na Vercel e a API no Render são domínios diferentes: a API precisa liberar a
origem do front.

1. No Render, edite `CORS_ORIGINS` com o domínio do front:
   `https://cartucho.vercel.app` (sem barra no final, vários separados por vírgula).
2. Salve: o Render reinicia o serviço.

Sem isso, o navegador bloqueia a chamada e o front mostra "Não conseguimos falar com o
servidor".

### 4.2 Webhook do Asaas

O Asaas avisa a API quando o pagamento acontece. A URL pública da API é o domínio do
Render.

1. No painel do Asaas (**Sandbox**, o mesmo da `GATEWAY_API_KEY`), cadastre um webhook:
   - URL: `https://cartucho-api.onrender.com/webhooks/asaas`
   - Token de autenticação: **o mesmo valor** de `GATEWAY_WEBHOOK_TOKEN` no Render
   - Eventos: cobrança (pagamento confirmado, cancelado, estornado, vencido).
2. Teste: o Asaas sandbox tem um botão de simular pagamento na tela da cobrança. O
   front recebe o webhook e muda o status para "Aprovado" em alguns segundos.

Sem webhook, o status ainda muda: `GET /payments/{id}` reconsulta o gateway. O webhook
é o que faz o status mudar sozinho.

### 4.3 Conta de operação

Quem aprova, cancela e estorna é uma conta com `is_admin` no banco. Ela é criada no
servidor, não pelo front:

```bash
# no console do Render (Shell) ou localmente apontando para o mesmo banco:
cd backend
DATABASE_URL="<url do neon>" python -m scripts.create_admin "op@cartucho.com.br" "<senha de pelo menos 8 caracteres>"
```

A senha não fica no repositório: defina uma no deploy e guarde-a com você. Se
esquecer, o script troca a senha da conta existente:

```bash
DATABASE_URL="<url do neon>" python -m scripts.create_admin "op@cartucho.com.br" "<nova senha>" --redefinir-senha
```

Depois de entrar com essa conta, o front mostra o link **Operação** no cabeçalho e a
página `/operacao` com a fila de cobranças.

---

## 5. Checklist de validação

```bash
API=https://cartucho-api.onrender.com

# 1. a API está de pé
curl -s $API/health           # {"status":"ok"}
curl -s $API/health/ready     # {"status":"ok","database":"ok"}

# 2. o catálogo foi semeado
curl -s $API/products | head -c 120

# 3. cadastro + pagamento (Pix) devolvem QR Code
TOKEN=$(curl -s -X POST $API/auth/register -H 'Content-Type: application/json' \
  -d '{"name":"Teste Deploy","email":"teste@exemplo.com","password":"senha-segura-1"}' \
  | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

curl -s -X POST $API/payments -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"product_id":"hades","customer_name":"Teste Deploy","customer_email":"teste@exemplo.com","customer_cpf":"123.456.789-09","method":"pix","billingType":"PIX"}' \
  | python -c "import json,sys; d=json.load(sys.stdin); print(d['status'], bool(d.get('pix')))"
```

No navegador:

- `https://cartucho.vercel.app` abre a vitrine;
- comprar um jogo mostra o QR Code do Pix e o código copia-e-cola;
- a URL muda para `/pedido/<id>` e o status vira "Aprovado" quando o pagamento é
  confirmado (pelo webhook ou pelo polling de 5 s);
- `/pedidos` mostra o histórico com o status atualizado.

---

## 6. Atualizar o deploy

```bash
git push                       # Render e Vercel recompilam sozinhos (auto deploy)
```

Ou, pelo painel: Render → **Manual Deploy** / Vercel → **Redeploy**.

Regras: **migration nova** roda sozinha na subida (o `alembic upgrade head` do CMD);
**variável nova** precisa ser adicionada no painel e o serviço reiniciado; **front**
recompila com o `VITE_API_URL` que estiver no ambiente da Vercel.

---

## 7. Problemas comuns

| Sintoma | Causa provável | Solução |
| --- | --- | --- |
| `502 gateway_error` da API | chave do Asaas vazia ou com aspas duplas no `.env` | use aspas simples no `.env` local; no Render, cole a chave sem aspas |
| Front mostra "não conseguimos falar com o servidor" | `CORS_ORIGINS` sem o domínio da Vercel | acrescente o domínio (sem barra final) e reinicie o Render |
| `401 invalid_token` logo após entrar | `SECRET_KEY` diferente entre instâncias | defina uma `SECRET_KEY` fixa (a do blueprint) |
| Webhook não chega | token do webhook diferente do `GATEWAY_WEBHOOK_TOKEN` | copie o mesmo valor para os dois lados |
| API demora para responder | plano free do Render hibernando | use o plano Starter (ou o Neon + API em-region) |
| `too many connections` | URL do Neon sem `-pooler` ou `WEB_CONCURRENCY` alto | use a URL pooled e mantenha o pool pequeno |
| Migration falhou na subida | banco sem permissão de DDL | confira a URL e rode `alembic upgrade head` manualmente |
| `pix: null` no checkout | conta do Asaas sem chave Pix cadastrada | cadastre a chave Pix no painel do Asaas |

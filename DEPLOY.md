# Deploy: Neon (banco) + Render (API) + Vercel (front)

Guia de ponta a ponta para colocar a loja no ar. Cada serviço é de uma plataforma
diferente porque cada uma resolve uma parte bem:

```
   navegador
      │  https://desafio-junto-se-faz.vercel.app        (Vercel: HTML, CSS e JS)
      ▼
   Vercel ──HTTPS──▶ https://desafiojuntosefaz.onrender.com   (Render: FastAPI)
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

O serviço pode ser criado de duas formas. O **plano free** é o suficiente para a
demonstração (com as limitações descritas em [2.4](#24-plano-free-o-que-muda)).

### 2.1 Pela dashboard (New → Web Service)

1. No Render: **New → Web Service** → repositório.
2. **Runtime: Docker**. **Dockerfile Path: `./backend/Dockerfile`**.
   **Docker Context Path: `./backend`**.
3. **Health Check Path: `/health`**.
4. **Plan: Free** (0,1 CPU / 512 MB). O plano pago só muda o tempo de resposta e a
   hibernação — ver [2.4](#24-plano-free-o-que-muda).
5. **Environment Variables** (todas):

   | Variável | Valor |
   | --- | --- |
   | `DATABASE_URL` | a URL pooled do Neon (passo 1) |
   | `SECRET_KEY` | 32+ caracteres: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `GATEWAY_API_KEY` | chave da API do Asaas **sandbox** |
   | `GATEWAY_WEBHOOK_TOKEN` | **o mesmo** token cadastrado no painel do Asaas (32+ caracteres, começa com `whsec_`) |
   | `CORS_ORIGINS` | `https://desafio-junto-se-faz.vercel.app` (sem barra final) |
   | `TRUSTED_PROXIES` | `*` |
   | `GATEWAY_BASE_URL` | `https://api-sandbox.asaas.com/v3` |
   | `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
   | `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `5` / `5` |
   | `DB_POOL_RECYCLE` | `1800` |
   | `WEB_CONCURRENCY` | `1` |

   Sem `SECRET_KEY` e sem `GATEWAY_WEBHOOK_TOKEN` válidos a API **não sobe**: o
   `Settings` valida os dois no boot e derruba o processo. O token do webhook tem que
   ter 32+ caracteres (regra do Asaas) e ser **idêntico** ao que está no painel do
   Asaas — um caractere diferente e o webhook responde 401.

### 2.2 Pelo blueprint (opcional)

1. No Render: **New → Blueprint** e aponte para o repositório.
2. O Render lê o `render.yaml` da raiz e cria o serviço `desafiojuntosefaz`.
3. Preencha as variáveis marcadas como `sync: false`:

   | Variável | Valor |
   | --- | --- |
   | `DATABASE_URL` | a URL pooled do Neon (passo 1) |
   | `GATEWAY_API_KEY` | chave da API do Asaas (sandbox) |
   | `CORS_ORIGINS` | domínio do front na Vercel, sem barra: `https://desafio-junto-se-faz.vercel.app` |
   | `GATEWAY_WEBHOOK_TOKEN` | o mesmo token do painel do Asaas (32+ caracteres) |

   `SECRET_KEY` o Render gera sozinho (valor aleatório e seguro). Para o blueprint
   servir de espelho do que foi feito na dashboard, troque o `plan: starter` por
   `plan: free` e o `SECRET_KEY` por `sync: false`.
4. **Create Blueprint**. O primeiro deploy compila a imagem, roda
   `alembic upgrade head`, sincroniza o catálogo e sobe a API.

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

### 2.4 Plano free: o que muda

O plano **Free** (0,1 CPU / 512 MB) roda o projeto inteiro, com três efeitos
práticos:

| Efeito | Como fica | Contorno |
| --- | --- | --- |
| **Hiberna após 15 min sem tráfego** | a próxima requisição acorda o serviço e leva ~1 min (o Render mostra uma página de carregamento nesse intervalo) | é o comportamento normal do front: a vitrine abre, a API responde e o polling de 5 s continua |
| **O webhook do Asaas chega com o serviço dormindo** | o Asaas tenta entregar e falha; ele reenvia e penaliza a fila do webhook | o status **ainda** muda: `GET /payments/{id}` reconsulta o gateway (seção [4.2](#42-webhook-do-asaas)) — o webhook só é o atalho que muda o status sozinho |
| **Sem Shell no painel** | não dá para rodar `python -m scripts.create_admin` dentro do Render | rode o script **localmente** apontando para o mesmo Neon (seção [4.3](#43-conta-de-operação)) — o banco é o mesmo, então a conta vale para a API no Render |

Além disso: 750 horas de instância por mês por workspace (uma instância sempre
ligada passaria de 720 h, mas a hibernação mantém o consumo bem abaixo), sem disco
persistente (o banco é no Neon, então nada se perde) e sem escalonamento (uma
instância só, `WEB_CONCURRENCY=1`).

Se um dia o projeto virar produto, o plano pago (`starter`) resolve a hibernação e o
webhook passa a funcionar de ponta a ponta sem depender do polling.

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
   | `VITE_API_URL` | `https://desafiojuntosefaz.onrender.com` (sem barra no final) |

   O valor tem que ser a URL completa: se a variável existir mas estiver **vazia**, o
   front passa a chamar a própria origem da Vercel e nenhuma tela funciona (o
   navegador pede `/products` no domínio do front e recebe 404). Depois de alterar
   a variável é preciso **redeploy** — ela é embutida no bundle no build.

4. **Deploy**. A primeira build roda `npm ci` e `npm run build`.
5. Anote o domínio final (ex.: `https://desafio-junto-se-faz.vercel.app`).

Para publicar pela CLI:

```bash
cd frontend
npm i -g vercel
vercel            # primeiro deploy (pede login)
vercel --prod     # produção
```

Detalhes que já estão configurados:

- **SPA**: todo caminho que não é arquivo (`/pedidos`, `/pedido/:id`) reescreve para
  `index.html`, senão o React Router não encontra a rota. O `cleanUrls` fica **fora**:
  com ele ligado, a Vercel remove a extensão do destino (`/index.html` → `/index`) e
  a rota da SPA responde 404.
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
   `https://desafio-junto-se-faz.vercel.app` (sem barra no final, vários separados por vírgula).
2. Salve: o Render reinicia o serviço.

Sem isso, o navegador bloqueia a chamada e o front mostra "Não conseguimos falar com o
servidor".

### 4.2 Webhook do Asaas

O Asaas avisa a API quando o pagamento acontece. A URL pública da API é o domínio do
Render.

1. No painel do Asaas (**Sandbox**, o mesmo da `GATEWAY_API_KEY`), cadastre um webhook:
   - URL: `https://desafiojuntosefaz.onrender.com/webhooks/asaas`
   - Token de autenticação: **o mesmo valor** de `GATEWAY_WEBHOOK_TOKEN` no Render
     (32+ caracteres, começa com `whsec_` — um caractere diferente e o webhook
     responde 401)
   - Eventos: cobrança (pagamento confirmado, cancelado, estornado, vencido).
2. Teste: o Asaas sandbox tem um botão de simular pagamento na tela da cobrança. O
   front recebe o webhook e muda o status para "Aprovado" em alguns segundos.

Sem webhook, o status ainda muda: `GET /payments/{id}` reconsulta o gateway. O webhook
é o que faz o status mudar sozinho — e, no plano free, ele chega só quando o serviço
está acordado (veja [2.4](#24-plano-free-o-que-muda)).

### 4.3 Conta de operação

Quem aprova, cancela e estorna é uma conta com `is_admin` no banco. Ela é criada no
servidor, não pelo front:

```bash
cd backend
DATABASE_URL="<url do neon>" python -m scripts.create_admin "op@cartucho.com.br" "<senha de pelo menos 8 caracteres>"
```

Rode **localmente** apontando para o mesmo Neon (é o mesmo banco do Render, então a
conta vale para a API publicada). No plano free o Render não dá Shell, então esse é o
caminho — ou, se o serviço for pago, o console do Render serve ao mesmo propósito.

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
API=https://desafiojuntosefaz.onrender.com

# 1. a API está de pé
curl -s $API/health           # {"status":"ok"}
curl -s $API/health/ready     # {"status":"ok","database":"ok"}

# 2. o catálogo foi semeado
curl -s $API/products | head -c 120

# 3. o front na Vercel está com a SPA e com a API certa
curl -s -o /dev/null -w '%{http_code}\n' https://desafio-junto-se-faz.vercel.app/pedidos   # 200 (rewrite da SPA)
curl -s https://desafio-junto-se-faz.vercel.app/ | grep -o '/assets/[^"]*\.js' | head -1
curl -s https://desafio-junto-se-faz.vercel.app/assets/SEU-BUNDLE.js | grep -c 'desafiojuntosefaz.onrender.com'  # 1 (VITE_API_URL embutida)

# 4. cadastro + pagamento (Pix) devolvem QR Code
TOKEN=$(curl -s -X POST $API/auth/register -H 'Content-Type: application/json' \
  -d '{"name":"Teste Deploy","email":"teste@exemplo.com","password":"senha-segura-1"}' \
  | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

curl -s -X POST $API/payments -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"product_id":"hades","customer_name":"Teste Deploy","customer_email":"teste@exemplo.com","customer_cpf":"123.456.789-09","method":"pix","billingType":"PIX"}' \
  | python -c "import json,sys; d=json.load(sys.stdin); print(d['status'], bool(d.get('pix')))"
```

O webhook do Asaas (sandbox) está em
`https://desafiojuntosefaz.onrender.com/webhooks/asaas`, com o token `asaas-access-token`
(você pode conferir em **Sandbox → Webhooks** no painel do Asaas; o mesmo valor tem que
estar em `GATEWAY_WEBHOOK_TOKEN` no Render).

No navegador:

- `https://desafio-junto-se-faz.vercel.app` abre a vitrine;
- comprar um jogo mostra o QR Code do Pix e o código copia-e-cola;
- a URL muda para `/pedido/<id>` e o status vira "Aprovado" quando o pagamento é
  confirmado (pelo webhook ou pelo polling de 5 s);
- `/pedidos` mostra o histórico com o status atualizado.

### 5.1 Verificado no ambiente publicado

Validação rodada em 30/11/2026, no ambiente real (Neon + Render free + Vercel +
Asaas sandbox):

| Verificação | Resultado |
| --- | --- |
| `GET /health` | 200 `{"status":"ok"}` |
| `GET /health/ready` | 200 `{"status":"ok","database":"ok"}` (Neon respondendo) |
| `GET /products` | 200 com os 12 jogos do catálogo |
| CORS preflight da origem Vercel | 200 com `access-control-allow-origin: https://desafio-junto-se-faz.vercel.app` |
| `POST /auth/register` | 201/200 com token de sessão |
| `POST /payments` (Pix) | 200 `pending` + `pix.image_base64` (PNG, 1272 chars) + `pix.copy_paste` (`000201…br.gov.bcb.pix…`) |
| `POST /payments` repetido com a mesma `Idempotency-Key` | devolve o **mesmo** `id` de pagamento |
| Confirmação simulada no sandbox (`/sandbox/payment/{id}/confirm`) | Asaas `RECEIVED` → API `approved` |
| Webhook do Asaas entregue na API | gravado no Neon: `PAYMENT_CREATED` e `PAYMENT_RECEIVED` (4 eventos) |
| Webhook com token errado | 401 |
| `POST /auth/login` da conta de operação | 200 + `/auth/me` com `is_admin: true` |
| `GET /admin/payments` | 200 com a fila de cobranças |
| Front na Vercel | `/` 200, `/pedidos` 200 (rewrite da SPA), bundle com `desafiojuntosefaz.onrender.com` embutido |

Plano free: a primeira requisição depois de 15 min sem tráfego leva ~1 min para
acordar o serviço (o Render mostra a página de carregamento nesse intervalo).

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
| `502 gateway_error` da API | chave do Asaas vazia, com aspas ou do ambiente errado | no Render, cole a chave **sem aspas** (a do `.env` está entre aspas simples: tire-as) e confira `GATEWAY_BASE_URL=https://api-sandbox.asaas.com/v3`. No **Logs** do Render, a linha `gateway_error: POST /customers -> 401: ...` confirma chave; `... ConnectError` aponta rede |
| Checkout na API publicada devolve `gateway_error` | a chave do Asaas não chegou ao container | o payload do front está certo, mas a variável `GATEWAY_API_KEY` do Render está vazia/com aspas — a API sobe mesmo assim (o campo é só um `SecretStr`) e só quebra na hora de cobrar |
| Front mostra "não conseguimos falar com o servidor" | `CORS_ORIGINS` sem o domínio da Vercel | acrescente o domínio (sem barra final) e reinicie o Render |
| `401 invalid_token` logo após entrar | `SECRET_KEY` diferente entre instâncias | defina uma `SECRET_KEY` fixa (a do blueprint) |
| Webhook não chega | token do webhook diferente do `GATEWAY_WEBHOOK_TOKEN` | copie o mesmo valor para os dois lados |
| API demora para responder | plano free do Render hibernando | use o plano Starter (ou o Neon + API em-region) |
| `too many connections` | URL do Neon sem `-pooler` ou `WEB_CONCURRENCY` alto | use a URL pooled e mantenha o pool pequeno |
| Migration falhou na subida | banco sem permissão de DDL | confira a URL e rode `alembic upgrade head` manualmente |
| `pix: null` no checkout | conta do Asaas sem chave Pix cadastrada | cadastre a chave Pix no painel do Asaas |
| Front abre, mas toda tela dá erro e o console mostra `GET /products 404` no domínio da Vercel | `VITE_API_URL` vazia (a variável existe, mas sem valor) | preencha `VITE_API_URL` com a URL da API e faça **redeploy** |
| Rota da SPA dá 404 (`/pedidos`, `/pedido/1`) | `cleanUrls` ligado: a Vercel tira o `.html` do destino do rewrite | deixe `cleanUrls` fora do `vercel.json` (o destino continua `/index.html`) |
| `404 Not Found` com `x-render-routing: no-server` | não existe serviço nesse domínio | o nome do serviço no Render define o domínio; confira em **Settings → Public URL** |
| A API não sobe: `SECRET_KEY inválida` / `GATEWAY_WEBHOOK_TOKEN precisa ter 32+ caracteres` | variável faltando ou curta demais no painel do Render | `SECRET_KEY`: `secrets.token_urlsafe(48)`; token do webhook: 32+ caracteres, **igual** ao do Asaas |
| Demora ~1 min para a página abrir | serviço free hibernado (15 min sem tráfego) | comportamento normal do plano free; o Render mostra a página de carregamento enquanto acorda |
| Status do Pix não muda sozinho | webhook chegou com o serviço dormindo | o polling de 5 s do front reconsulta o gateway e corrige o status; para webhook sempre, use plano pago |

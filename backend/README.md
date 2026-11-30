# 🛒 Loja Digital

> Loja de **games para PC** com **API de pagamentos própria** (Pix e boleto via **Asaas**), autenticação de usuários e confirmação automática de pagamento por **webhook**, acompanhada de um **frontend em React** que consome a API.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Testes](https://img.shields.io/badge/testes-230-brightgreen)

**🔗 Aplicação hospedada:** [https://desafio-junto-se-faz.vercel.app](https://desafio-junto-se-faz.vercel.app) (frontend) · [https://desafiojuntosefaz.onrender.com/docs](https://desafiojuntosefaz.onrender.com/docs) (documentação interativa da API)

---

## 📑 Sumário

1. [Sobre o projeto](#1-sobre-o-projeto)
2. [Objetivo da aplicação](#2-objetivo-da-aplicação)
3. [Principais funcionalidades](#3-principais-funcionalidades)
4. [Tecnologias utilizadas](#4-tecnologias-utilizadas)
5. [Arquitetura e estrutura do repositório](#5-arquitetura-e-estrutura-do-repositório)
6. [Gateway de pagamento escolhido: Asaas](#6-gateway-de-pagamento-escolhido-asaas)
7. [Como a integração com o gateway funciona](#7-como-a-integração-com-o-gateway-funciona)
8. [Configuração das variáveis de ambiente](#8-configuração-das-variáveis-de-ambiente)
9. [Execução local](#9-execução-local)
10. [Roteiro para testar o fluxo completo](#10-roteiro-para-testar-o-fluxo-completo)
11. [Referência da API](#11-referência-da-api)
12. [Segurança e decisões técnicas](#12-segurança-e-decisões-técnicas)
13. [Banco de dados e migrations](#13-banco-de-dados-e-migrations)
14. [Testes automatizados](#14-testes-automatizados)
15. [Deploy](#15-deploy)
16. [Utilização de inteligência artificial](#16-utilização-de-inteligência-artificial)
17. [Autor](#17-autor)

---

## 1. Sobre o projeto

**Loja Digital** é uma aplicação full stack de e-commerce de **jogos digitais**, dividida em duas partes que conversam por HTTP:

| Parte | Pasta | O que é |
| --- | --- | --- |
| **Backend** | `backend/` | API REST em Python (FastAPI). Cuida de cadastro e login, catálogo, criação e acompanhamento de pagamentos, histórico de compras e recebimento de webhooks do gateway. |
| **Frontend** | `frontend/` | Interface em React (Vite + TypeScript). Mostra o catálogo, permite criar conta, fazer login, comprar com Pix ou boleto e acompanhar os pedidos. |

O coração do projeto é o **fluxo de pagamento**: ele foi construído pensando em situações reais (cliente que clica duas vezes, queda de rede no meio da cobrança, webhook que chega repetido ou fora de ordem), e não apenas no "caminho feliz".

## 2. Objetivo da aplicação

Entregar uma loja em que o **pagamento é tratado com a robustez de um sistema real**, demonstrando:

- **Integração com um gateway de pagamento de verdade** (Asaas, em ambiente sandbox), com Pix (QR Code e Copia e Cola) e boleto.
- **Segurança do valor cobrado**: o cliente escolhe o produto, mas quem decide o preço é sempre o servidor.
- **Confiabilidade**: nenhuma cobrança duplicada, nenhum pagamento "perdido" e nenhum status aprovado sendo desfeito por evento atrasado.
- **Boas práticas de backend**: arquitetura em camadas, validação de dados, autenticação segura, erros padronizados, rate limit, migrations versionadas e testes automatizados.
- **Experiência completa para o usuário**: do catálogo ao pagamento confirmado, em uma interface simples e responsiva.

## 3. Principais funcionalidades

### Backend

- **Cadastro e login** com senha protegida (Argon2id) e sessão por token **JWT** de curta duração.
- **Catálogo de jogos guardado no banco** (tabela `products`): nome, descrição, gênero, plataforma, ano, capa e preço em centavos. Há listagem, detalhe por id e a opção de tirar um jogo de venda sem apagá-lo.
- **Criação de pagamento** por **Pix** (devolve imagem do QR Code e código Copia e Cola) ou **boleto**.
- **Histórico de pagamentos** do usuário, paginado, do mais recente para o mais antigo.
- **Consulta de um pagamento**: se ainda estiver pendente, a API reconsulta o gateway e devolve o status atualizado.
- **Idempotência** com o header `Idempotency-Key`: repetir a mesma requisição não cobra de novo.
- **Webhook do Asaas** protegido por token, que atualiza o status do pagamento automaticamente e processa cada evento uma única vez.
- **Recuperação de pagamentos "órfãos"** (quando o processo cai no meio da criação), por consulta automática ou por script agendável.
- **Rate limit** por IP, **CORS** restrito, **erros em formato padronizado** e validação de CPF.

### Frontend

- **Catálogo de jogos** carregado da API, com capa, gênero, ano e preço.
- **Cadastro e login**, com a sessão mantida no navegador e rotas protegidas.
- **Checkout** com formulário (nome, e-mail, CPF) e escolha entre **Pix** e **boleto**.
- **Tela de pagamento Pix** com QR Code e botão de copiar o código; a tela acompanha o status até a confirmação.
- **Histórico de compras** com o status de cada pagamento (pendente, aprovado, expirado etc.).
- Mensagens de erro claras, usando os códigos de erro devolvidos pela API.

## 4. Tecnologias utilizadas

**Backend**

| Tecnologia | Para que serve no projeto |
| --- | --- |
| Python 3.14 | Linguagem do backend |
| FastAPI + Uvicorn | Framework web e servidor ASGI; gera a documentação interativa em `/docs` |
| SQLAlchemy 2 | ORM para acesso ao banco |
| Alembic | Migrations versionadas do banco |
| PostgreSQL (psycopg 3) | Banco de dados relacional |
| Pydantic 2 e pydantic-settings | Validação de entrada/saída e leitura das variáveis de ambiente |
| argon2-cffi | Hash de senhas (Argon2id) |
| PyJWT | Criação e validação de tokens JWT |
| httpx | Cliente HTTP usado para falar com o Asaas |
| slowapi | Rate limit |
| pytest e respx | Testes automatizados e simulação das respostas HTTP do gateway |
| Docker | Empacotamento e execução da API |

**Frontend**

| Tecnologia | Para que serve no projeto |
| --- | --- |
| React 18 | Biblioteca de interface |
| TypeScript | Tipagem estática |
| Vite | Servidor de desenvolvimento e build |
| Vercel | Hospedagem do frontend |

**Integração externa:** [Asaas](https://www.asaas.com/) (gateway de pagamento).

## 5. Arquitetura e estrutura do repositório

```
.
├── backend/
│   ├── alembic/                  # migrations do banco
│   │   └── versions/
│   ├── app/
│   │   ├── core/                 # config, banco, segurança (JWT/Argon2), dependências, erros, rate limit
│   │   ├── gateways/             # contrato PaymentGateway + implementação do Asaas
│   │   ├── models/               # tabelas: Product, User, Payment, WebhookEvent
│   │   ├── routers/              # rotas: auth, products, payments, webhooks
│   │   ├── schemas/              # validação de entrada e saída (Pydantic)
│   │   ├── services/             # regras de negócio: catálogo (banco), auth, pagamentos, webhook
│   │   └── main.py               # ponto de entrada da API
│   ├── scripts/                  # seed do catálogo, reconciliação de pagamentos e smoke test do Asaas
│   ├── tests/                    # 208 funções de teste
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── .env.example
│   └── vercel.json
├── DEPLOY.md                    # publicação no Neon + Render + Vercel
├── AI_LOG.md                    # registro do uso de IA
├── render.yaml                   # blueprint do Render
├── docker-compose.yml
├── .gitignore
└── README.md
```

O backend segue uma arquitetura em camadas, cada uma com uma responsabilidade:

```
Requisição ─► Router ─► Service ─► Gateway (Asaas)
                │          │
                │          └────► Banco de dados (SQLAlchemy)
                └─ valida entrada e saída (Pydantic)
```

- **Routers** só recebem a requisição e devolvem a resposta. Não têm regra de negócio.
- **Services** concentram as regras (`PaymentService`, `AuthService`, `WebhookService`).
- **Gateway** é uma interface (`PaymentGateway`). O `AsaasGateway` é a **única** parte do sistema que conhece a API do Asaas. Para trocar de gateway, basta escrever outra implementação da interface, sem mexer nos services.
- **Injeção de dependências** do FastAPI monta, a cada requisição, a sessão do banco, o gateway, os services e o usuário autenticado.

## 6. Gateway de pagamento escolhido: Asaas

O gateway escolhido foi o **[Asaas](https://www.asaas.com/)**.

**Por que o Asaas:**

- Oferece **Pix e boleto** pela mesma API.
- Possui **ambiente sandbox gratuito**, com endpoint para simular o pagamento, o que permite testar o fluxo completo sem dinheiro real.
- Tem **webhooks** de cobrança e filtro por `externalReference`, essenciais para a confiabilidade da integração.
- Documentação em português e foco no mercado brasileiro.

Por padrão o projeto aponta para o sandbox (`https://api-sandbox.asaas.com/v3`). Para produção, basta trocar `GATEWAY_BASE_URL` e a chave de API.

## 7. Como a integração com o gateway funciona

Todo o código de integração está em `backend/app/gateways/asaas.py`. O resto do sistema só enxerga a interface `PaymentGateway`.

### 7.1 Criação do pagamento (`POST /payments`)

1. O front envia apenas o **`product_id`**, os dados do cliente (nome, e-mail, CPF) e o **método** (`pix` ou `boleto`). O valor **não** é enviado: a API recusa qualquer campo extra, como `amount`.
2. A API busca o preço na tabela **`products` do banco** (só jogos ativos) e grava o pagamento no banco com status `pending`, **antes** de falar com o Asaas. Assim a tentativa nunca se perde.
3. A API chama `POST /customers` no Asaas (a plataforma exige um cliente cadastrado). O CPF trafega **somente** nesta chamada e não é guardado.
4. A API chama `POST /payments` no Asaas com: o valor convertido de centavos para reais, o tipo de cobrança (`PIX` ou `BOLETO`), o vencimento (1 dia para Pix, 3 dias para boleto) e o campo **`externalReference`** com o id do pagamento local, para cruzar os registros dos dois lados.
5. O id da cobrança e o status retornados são salvos. O status do Asaas é traduzido para o vocabulário interno.

### 7.2 QR Code do Pix

Para um Pix pendente, a API consulta `GET /payments/{id}/pixQrCode` no Asaas e devolve ao front a **imagem do QR Code** (`image_base64`, PNG em base64), o **código Copia e Cola** (`copy_paste`) e a **data de expiração**. Esses dados são buscados na hora e **não são salvos** no banco.

- **Retry curto**: logo depois de criar a cobrança, o QR pode ainda não existir (o Asaas responde 404). O gateway tenta de novo (até 3 vezes, com 0,7 s de intervalo) para que o QR chegue **na mesma resposta do checkout**. Recusa de configuração (400, por exemplo conta sem chave Pix cadastrada) não é retentada: repetir não resolve.
- **Falha não derruba o pedido**: se o QR ainda assim não vier, o pagamento é criado normalmente e volta com `pix: null`. O front mostra "o QR Code ainda não chegou" e oferece "Tentar de novo"; a consulta seguinte (`GET /payments/{id}`) busca o QR de novo.
- O status do Pix segue pelo webhook (`PAYMENT_RECEIVED`) ou pela reconsulta da própria cobrança.

### 7.3 Tradução de status

O mapeamento fica em um único lugar do código (`STATUS_MAP`):

| Status no Asaas | Status interno |
| --- | --- |
| `PENDING` | `pending` |
| `CONFIRMED`, `RECEIVED`, `RECEIVED_IN_CASH` | `approved` |
| `OVERDUE` | `expired` |
| `REFUNDED` | `refunded` |
| evento `PAYMENT_DELETED` | `canceled` |
| qualquer status desconhecido | `pending` (**nunca** aprova sem certeza) |

Status internos possíveis: `pending`, `approved`, `declined`, `expired`, `refunded`, `canceled` e `failed`.

### 7.4 Confirmação por webhook (`POST /webhooks/asaas`)

Quando o cliente paga, o Asaas avisa a API:

1. **Autenticação**: o header `asaas-access-token` é comparado com `GATEWAY_WEBHOOK_TOKEN` em tempo constante. Sem token configurado, o webhook recusa tudo (falha fechada).
2. **Idempotência**: cada evento é registrado na tabela `webhook_events` com `event_id` único. Se o Asaas reenviar o mesmo evento, ele é reconhecido e ignorado.
3. **Transições válidas**: o Asaas entrega eventos "pelo menos uma vez" e sem garantia de ordem. Por isso só são aplicadas mudanças de status permitidas (exemplo: um evento atrasado de "pendente" **não** desfaz um pagamento já aprovado).
4. **Localização do pagamento**: pelo id do gateway ou, se ele ainda não tiver sido gravado, pelo `externalReference`.
5. **Resposta**: sempre `200` para evento válido (inclusive repetido). Responder erro faria o Asaas reenviar e, depois de várias falhas, pausar a fila.

### 7.5 Reconsulta e recuperação de falhas

- `GET /payments/{id}` reconsulta o Asaas quando o pagamento está **pendente ou expirado** (um Pix pode ser pago depois do vencimento). Por isso o sistema funciona mesmo que o webhook não esteja configurado.
- **Pagamento órfão**: se o servidor cair entre gravar o pagamento e receber o id do gateway, o registro fica `pending` sem id. Depois de 2 minutos, a API procura a cobrança no Asaas pelo `externalReference`: se achar, adota; se não achar, marca como `failed`. O script `python -m scripts.reconcile_payments` faz isso em lote e pode ser agendado (cron).
- Falha de rede ou erro do Asaas vira um erro padronizado (`502 gateway_error`), sem vazar detalhes internos nem segredos.

### 7.6 Configurando o webhook no Asaas

1. Defina `GATEWAY_WEBHOOK_TOKEN` no backend (mínimo 32 caracteres, regra do Asaas).
2. No painel do Asaas, cadastre um webhook apontando para a URL pública da API (`https://SUA-API/webhooks/asaas`, ou o domínio do Render no deploy), usando o mesmo valor como token de autenticação, e marque os eventos de cobrança.
3. Em ambiente local, o Asaas precisa alcançar sua máquina: use um túnel (por exemplo, ngrok). É opcional para testes, pois a reconsulta em `GET /payments/{id}` já atualiza o status.

### 7.7 Ações de operação (baixa manual, cancelamento e estorno)

Uma conta de operação (`users.is_admin`) pode decidir sobre uma cobrança direto na API. São três
ações, todas delegadas ao Asaas e todas com o webhook como confirmação final:

| Ação | Rota | No Asaas |
| --- | --- | --- |
| Baixar (dar entrada) | `POST /payments/{id}/approve` | `POST /payments/{id}/receiveInCash` |
| Cancelar | `POST /payments/{id}/cancel` | `DELETE /payments/{id}` |
| Estornar | `POST /payments/{id}/refund` | `POST /payments/{id}/refund` |

Regras:

- **A permissão é do servidor.** A rota exige `is_admin`; qualquer outra conta recebe `403 forbidden`.
  O front só decide se mostra o botão — quem autoriza é a API.
- **Baixa manual** (`receiveInCash`): o Asaas marca a cobrança como `RECEIVED_IN_CASH` (traduzido
  para `approved` internamente) e dispara o evento `PAYMENT_RECEIVED`, que o webhook processa.
- **O Asaas recusa data futura** na baixa manual. Como o relógio do sandbox às vezes anda um dia
  atrás do nosso, o gateway tenta a data da compra e, se recusada, o dia anterior.
- **Estorno tem regra do gateway**: só é possível estornar cobrança que o próprio Asaas processou
  (Pix ou cartão recebidos/confirmados). Baixa manual e boleto não são estornáveis por lá. Quando o
  Asaas recusa, a API responde `409 refund_not_allowed` em vez de um `502` genérico.
- **Cancelamento** remove a cobrança no Asaas (`deleted: true`); o evento `PAYMENT_DELETED` chega
  pelo webhook e confirma o `canceled`.

A conta de operação **não é criada pelo front**. Ela nasce no servidor:

```bash
cd backend
python -m scripts.create_admin "op@exemplo.com" "uma senha forte"     # cria
python -m scripts.create_admin "op@exemplo.com" "outra" --promover   # promove uma conta existente
```

O front descobre se a conta é de operação lendo `GET /auth/me` (campo `is_admin`).

## 8. Configuração das variáveis de ambiente

**Nenhuma credencial é versionada.** Cada parte do projeto tem um arquivo `.env.example` com os nomes das variáveis e valores de exemplo. Para usar, copie para `.env` e preencha. O `.env` está no `.gitignore`.

### `backend/.env`

| Variável | Obrigatória | Padrão | Descrição |
| --- | :---: | --- | --- |
| `DATABASE_URL` | ✅ | n/a | URL do PostgreSQL. Ex.: `postgresql+psycopg://usuario:senha@localhost:5432/loja` |
| `SECRET_KEY` | ✅ | n/a | Chave de assinatura do JWT, **mínimo 32 caracteres**. A API se recusa a subir com chave curta ou de exemplo |
| `GATEWAY_API_KEY` | ✅ | n/a | Chave de API do Asaas (sandbox ou produção). **Use aspas simples**: o Docker Compose interpola `$` em arquivos `.env`, e a chave do Asaas começa com `$aact_`. Com aspas duplas, a variável chega vazia no container e a API responde `502 gateway_error` |
| `GATEWAY_BASE_URL` | | `https://api-sandbox.asaas.com/v3` | URL base do Asaas |
| `GATEWAY_WEBHOOK_TOKEN` | | vazio | Token do webhook (32+ caracteres). Vazio = webhook desligado |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | | `30` | Validade do token JWT |
| `CORS_ORIGINS` | | `http://localhost:5173` | Origens permitidas, separadas por vírgula. Em produção, inclua a URL do frontend |
| `RATE_LIMIT_PAYMENTS` | | `10/minute` | Limite por IP em `POST /payments` |
| `RATE_LIMIT_AUTH` | | `5/minute` | Limite por IP em cadastro e login |
| `TRUSTED_PROXIES` | | vazio | Proxies de confiança (ex.: `*` no Render/Railway), para enxergar o IP real do cliente |

Exemplo de `backend/.env.example`:

```env
DATABASE_URL=postgresql+psycopg://usuario:senha@localhost:5432/loja
SECRET_KEY=troque-por-uma-chave-aleatoria-gerada-com-o-comando-abaixo
ACCESS_TOKEN_EXPIRE_MINUTES=30

GATEWAY_BASE_URL=https://api-sandbox.asaas.com/v3
GATEWAY_API_KEY='cole-aqui-a-chave-do-sandbox'
GATEWAY_WEBHOOK_TOKEN=

CORS_ORIGINS=http://localhost:5173
RATE_LIMIT_PAYMENTS=10/minute
RATE_LIMIT_AUTH=5/minute
TRUSTED_PROXIES=
```

Para gerar uma `SECRET_KEY` segura:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### `frontend/.env`

| Variável | Obrigatória | Padrão | Descrição |
| --- | :---: | --- | --- |
| `VITE_API_URL` | | `http://localhost:8000` | URL pública da API do backend |

Exemplo de `frontend/.env.example`:

```env
VITE_API_URL=http://localhost:8000
```

## 9. Execução local

### Pré-requisitos

- [Python 3.14](https://www.python.org/) (ou apenas Docker)
- [Node.js 18+](https://nodejs.org/)
- [PostgreSQL](https://www.postgresql.org/) em execução
- Conta gratuita no [sandbox do Asaas](https://sandbox.asaas.com/) para gerar a chave de API

### Passo 1: clonar o repositório

```bash
git clone https://github.com/gabeRN1/DesafioJuntoSeFaz.git
cd DesafioJuntoSeFaz
```

### Passo 2: backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # preencha DATABASE_URL, SECRET_KEY e GATEWAY_API_KEY
alembic upgrade head               # cria as tabelas no banco
python -m scripts.seed_products    # carrega os jogos no catálogo (pode repetir sem duplicar)
uvicorn app.main:app --reload
```

- API: `http://localhost:8000`
- Documentação interativa (Swagger): `http://localhost:8000/docs`
- Verificação rápida: `http://localhost:8000/health` deve responder `{"status": "ok"}`

**Alternativa com Docker:**

```bash
cd backend
docker build -t loja-digital-api .
docker run --env-file .env -p 8000:8000 loja-digital-api
```

O container roda com usuário sem privilégios e, antes de subir a API, aplica as migrations (`alembic upgrade head`) e sincroniza o catálogo de jogos (`python -m scripts.seed_products`). O banco PostgreSQL precisa estar acessível a partir do container.

### Passo 3: frontend

```bash
cd frontend
npm install
cp .env.example .env               # ajuste VITE_API_URL se necessário
npm run dev
```

O frontend abre em `http://localhost:5173` (essa origem já vem liberada no CORS do backend).

## 10. Roteiro para testar o fluxo completo

Passo a passo para validar o projeto pelo terminal (ou pela interface em `/docs`), do cadastro ao pagamento aprovado no sandbox:

**1. Criar conta** (a resposta já traz o token):

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Maria Silva", "email": "maria@example.com", "password": "senha-segura-123"}'
```

Guarde o `access_token` retornado: `export TOKEN=<token>`

**2. Ver o catálogo de jogos** (e o detalhe de um deles):

```bash
curl http://localhost:8000/products
curl http://localhost:8000/products/hades
```

**3. Criar um pagamento Pix** (use um CPF válido de teste):

```bash
curl -X POST http://localhost:8000/payments \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: $(uuidgen)" \
  -H "Content-Type: application/json" \
  -d '{
    "product_id": "hades",
    "customer_name": "Maria Silva",
    "customer_email": "maria@example.com",
    "customer_cpf": "123.456.789-09",
    "method": "pix"
  }'
```

A resposta traz o `id` do pagamento, `status: "pending"` e o bloco `pix` com `image_base64` e `copy_paste`.

**3.1 Testar a idempotência:** repita o mesmo comando **com a mesma** `Idempotency-Key`. A API devolve o mesmo pagamento, sem criar outra cobrança.

**4. Simular o pagamento no sandbox.** O Asaas fornece um endpoint de sandbox para isso, já encapsulado em um script:

```bash
cd backend
python -m scripts.asaas_smoke_test confirm <id-da-cobranca-no-asaas>
```

O id da cobrança (`pay_...`) aparece no painel do sandbox. Com o webhook configurado, o status muda sozinho.

**5. Consultar o pagamento:**

```bash
curl http://localhost:8000/payments/<id> -H "Authorization: Bearer $TOKEN"
```

O status deve vir `approved` (a consulta reconsulta o gateway se o webhook não tiver chegado).

**6. Ver o histórico:**

```bash
curl "http://localhost:8000/payments?page=1&page_size=10" -H "Authorization: Bearer $TOKEN"
```

## 11. Referência da API

| Método | Rota | Auth | Descrição |
| --- | --- | :---: | --- |
| `GET` | `/health` | | Verifica se a API está de pé |
| `GET` | `/products` | | Lista os jogos à venda (preços em centavos) |
| `GET` | `/products/{id}` | | Detalhe de um jogo (404 se não existir ou estiver fora de venda) |
| `POST` | `/auth/register` | | Cria a conta e devolve o token |
| `POST` | `/auth/login` | | Entra com e-mail e senha |
| `GET` | `/auth/me` | 🔒 | Dados do usuário logado |
| `POST` | `/payments` | 🔒 | Cria um pagamento (Pix ou boleto). Aceita `Idempotency-Key`. O método pode vir em `method` (`pix`/`boleto`) ou em `billingType` (`PIX`/`BOLETO`) |
| `GET` | `/payments` | 🔒 | Histórico paginado (`page`, `page_size` até 50) |
| `GET` | `/payments/{id}` | 🔒 | Detalhe do pagamento, com os dados do Pix se estiver pendente |
| `GET` | `/admin/payments` | 🔒 admin | Pagamentos de todos os clientes (fila de operação) |
| `POST` | `/payments/{id}/approve` | 🔒 admin | Baixa manual da cobrança (`receiveInCash` no Asaas) |
| `POST` | `/payments/{id}/cancel` | 🔒 admin | Cancela a cobrança no gateway |
| `POST` | `/payments/{id}/refund` | 🔒 admin | Estorna o valor recebido |
| `POST` | `/webhooks/asaas` | token | Recebe eventos do Asaas (header `asaas-access-token`) |

🔒 = exige o header `Authorization: Bearer <token>`.

**Formato padronizado de erro** (nunca expõe stack trace nem o valor enviado pelo cliente):

```json
{
  "error": {
    "code": "validation_error",
    "message": "Dados inválidos.",
    "fields": [{ "field": "customer_cpf", "message": "CPF inválido" }]
  }
}
```

| Status | `code` | Quando acontece |
| --- | --- | --- |
| 401 | `invalid_token` / `invalid_credentials` | Token ausente, expirado ou login incorreto |
| 404 | `product_not_found` / `payment_not_found` | Recurso inexistente (ou pertencente a outro usuário) |
| 403 | `forbidden` | A conta não é de operação e tentou uma ação de operação |
| 409 | `idempotency_conflict` / `email_already_registered` / `refund_not_allowed` | Chave de idempotência reutilizada com outro pedido, e-mail já cadastrado ou estorno recusado pelo gateway |
| 422 | `validation_error` | Dados inválidos (lista os campos) |
| 429 | `rate_limited` | Muitas tentativas em pouco tempo |
| 502 | `gateway_error` | Falha ao falar com o Asaas |

## 12. Segurança e decisões técnicas

| Decisão | Por quê |
| --- | --- |
| **Preço sempre do servidor** (`extra="forbid"` no schema, preço lido da tabela `products`) | Impede que alguém altere o valor pelo navegador ou por requisição manual |
| **Catálogo no banco**, com `CHECK (amount > 0)` e flag `active` | Preço e jogos mudam sem deploy; jogo fora de venda não pode ser comprado, mas o histórico de pagamentos continua intacto |
| **Valores em centavos (inteiros)** | Evita erros de arredondamento com decimais; só vira reais na chamada ao Asaas |
| **Senhas com Argon2id** | Algoritmo recomendado para hash de senha; resistente a ataques de força bruta |
| **Login com mesma resposta e mesmo tempo** para e-mail inexistente e senha errada | Não revela quais e-mails estão cadastrados |
| **Conta de operação no servidor** (`users.is_admin`, criada por script) | O front não decide o que é privileged; ele pergunta ao servidor (`GET /auth/me`) e só mostra os botões. Quem autoriza é a API |
| **Sessão do front guarda só o token** | Nome, e-mail e permissão não ficam guardados no navegador: são lidos do servidor a cada abertura |
| **JWT com algoritmo fixo e expiração curta** | Recusa tokens `alg: none` e troca de algoritmo; limita o estrago de um token vazado |
| **CPF não é salvo nem logado** | Dado pessoal sensível: só passa pela chamada ao gateway |
| **Idempotência por usuário** + constraint `UNIQUE (user_id, idempotency_key)` | Evita cobrança duplicada por clique duplo, retry ou requisições simultâneas |
| **Webhook idempotente, com token e falha fechada** | Eventos repetidos ou atrasados não corrompem o estado; sem token configurado, nada é aceito |
| **Pagamento gravado antes de chamar o gateway** | Nenhuma tentativa é perdida; falhas são recuperáveis (pagamentos órfãos) |
| **Rate limit por IP** (login, cadastro, pagamentos) | Reduz abuso e tentativas de força bruta; suporta proxy reverso confiável |
| **CORS restrito** às origens configuradas | Só o frontend autorizado chama a API pelo navegador |
| **Segredos como `SecretStr`** e validados na inicialização | Não vazam em logs; a API não sobe com configuração insegura |
| **Gateway atrás de uma interface** | Facilita trocar de provedor e testar com um gateway falso |
| **Erros padronizados** | Frontend trata erros de forma previsível; nada interno é exposto |

## 13. Banco de dados e migrations

Tabelas principais:

- **`products`**: o catálogo de jogos. Id em formato slug (ex.: `hades`), nome, descrição, preço em centavos, moeda, gênero, plataforma, ano de lançamento, URL da capa e flag `active`. Possui `CHECK (amount > 0)`. Os pagamentos guardam uma cópia do nome e do valor no momento da compra, então mudar o preço depois não altera o histórico.
- **`users`**: id, nome, e-mail (único, guardado em minúsculas), hash da senha, data de criação.
- **`payments`**: id, usuário, produto, descrição, valor em centavos, moeda, dados do cliente, método, status, id da cobrança no gateway (único), chave de idempotência, resposta bruta do gateway (para auditoria, sem segredos nem CPF) e datas. Possui `UNIQUE (user_id, idempotency_key)`.
- **`webhook_events`**: id do evento (único), tipo, id da cobrança e data de processamento. Garante que cada evento seja tratado uma só vez.

Comandos úteis (a partir de `backend/`):

```bash
alembic upgrade head                              # aplica todas as migrations
alembic revision --autogenerate -m "descricao"    # gera uma nova migration
alembic downgrade -1                              # desfaz a última migration
```

## 14. Testes automatizados

```bash
cd backend
pytest
```

São **146 funções de teste** cobrindo: schemas e validação de CPF, formato dos erros, segurança (hash e JWT), autenticação (serviço e API), catálogo no banco e seed dos jogos, gateway Asaas (respostas HTTP simuladas com `respx`), regras de pagamento (idempotência, órfãos, transições), API de pagamentos, webhooks e rate limit.

O arquivo `tests/conftest.py` **força** variáveis de ambiente de teste (banco SQLite em memória, chaves falsas). Os testes **nunca** tocam no banco nem no gateway reais, nem em credenciais verdadeiras.

Scripts utilitários (a partir de `backend/`):

```bash
python -m scripts.seed_products                              # carrega/atualiza os jogos do catálogo (idempotente)
python -m scripts.reconcile_payments                       # resolve pagamentos órfãos (pode ir no cron)
python -m scripts.asaas_smoke_test create 12345678909      # cria cliente + cobrança Pix no sandbox
python -m scripts.asaas_smoke_test get pay_xxxxxxxx        # consulta uma cobrança
python -m scripts.asaas_smoke_test confirm pay_xxxxxxxx    # simula o pagamento (só sandbox)
python -m scripts.asaas_smoke_test find <id-do-pagamento>  # busca por externalReference
```

## 15. Deploy

O passo a passo completo (Neon + Render + Vercel, com checklist e problemas comuns)
está em **[DEPLOY.md](DEPLOY.md)**. Resumo:

**Frontend (Vercel)**

1. Importe o repositório na Vercel (**Add New → Project**).
2. Em **Settings → Build & Deployment → Root Directory**, escolha `frontend`. É esse
   ajuste que aponta a build para a pasta certa: a Vercel não aceita `rootDirectory`
   dentro do `vercel.json` e lê só o arquivo de configuração da Root Directory
   (`frontend/vercel.json`).
3. Em **Environment Variables**, defina `VITE_API_URL` com a URL pública do backend.
4. Faça o deploy e copie a URL gerada.

**Backend (Render)**

1. **New → Blueprint** apontando para o repositório: o Render lê o `render.yaml` e cria o serviço.
2. Preencha `DATABASE_URL` (Neon, URL *pooled*), `GATEWAY_API_KEY` e `CORS_ORIGINS`.
3. Na subida, a imagem roda `alembic upgrade head`, sincroniza o catálogo e sobe a API (`$PORT`).

**Banco (Neon)**

A URL do Neon (`postgresql://...-pooler.../neondb?sslmode=require`) é normalizada pela
API: o esquema vira `postgresql+psycopg://` e os parâmetros que o driver não entende
(`pgbouncer=true`) são removidos. O `sslmode=require` é preservado porque o Neon exige TLS.

**Depois de subir**

- `GET /health` (health check do Render) e `GET /health/ready` (verifica também o banco).
- `CORS_ORIGINS` precisa conter o domínio do front, sem barra no final.
- `TRUSTED_PROXIES=*` para o rate limit enxergar o IP real atrás do proxy do Render.
- Cadastre a URL pública da API (`https://SUA-API/webhooks/asaas`, ou o domínio do Render no deploy) no painel do Asaas com o mesmo
  `GATEWAY_WEBHOOK_TOKEN` ([seção 7.6](#76-configurando-o-webhook-no-asaas)).

## 16. Utilização de inteligência artificial

Ferramentas de IA generativa foram usadas como **apoio de estrutura e de deploy**, não
como autora do produto. O registro completo está em [AI_LOG.md](../AI_LOG.md).

| Área | Como a IA foi usada |
| --- | --- |
| **Estrutura** | desenho das pastas e das camadas do backend, esqueleto da SPA React/Vite, arquivos de configuração (Dockerfile, docker-compose, `.env.example`, Alembic) e o roteiro de commits |
| **Deploy** | configuração do Neon + Render + Vercel (`render.yaml`, `frontend/vercel.json`, `DEPLOY.md`) e os micro ajustes que o ambiente publicado exigiu (porta do health check, URL do banco, pool de conexões, rewrite da SPA, variáveis de ambiente) |
| **Documentação** | revisão e organização dos READMEs, do `.env.example` e do `DEPLOY.md` |
| **Regras de negócio** | fora do escopo do uso de IA: o fluxo de pagamento, o webhook, a conta de operação e a revisão final do código são responsabilidade do autor |

**Como lidei com o resultado:** tudo que a IA produziu foi lido, entendido, executado e
testado antes de entrar no projeto — os testes automatizados (208 no backend, 22 no
front), a validação manual no sandbox do Asaas e a validação no ambiente publicado
confirmam o comportamento.

## 17. Autor

**Gabriel** — GitHub: [@gabeRN1](https://github.com/gabeRN1)

E-mail e LinkedIn: preencha aqui antes de publicar.

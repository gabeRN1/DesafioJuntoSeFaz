# 🛒 Cartucho — Loja de jogos digitais

> Loja de **games para PC** com **API de pagamentos própria** (Pix e boleto via **Asaas**), autenticação de usuários e confirmação automática de pagamento por **webhook**, com **frontend em React** consumindo a API.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Testes](https://img.shields.io/badge/testes-230-brightgreen)

**🔗 Aplicação hospedada:** [https://desafio-junto-se-faz.vercel.app](https://desafio-junto-se-faz.vercel.app) (frontend) · [https://desafiojuntosefaz.onrender.com/docs](https://desafiojuntosefaz.onrender.com/docs) (documentação interativa da API)

---

## 🖼️ Prints

| Vitrine | Página do jogo |
| --- | --- |
| ![Catálogo com os 12 jogos, filtro por busca, gênero e ano](prints/catalogo.png) | ![Página do jogo com a capa, gênero, plataforma, ano e o preço que o servidor definiu](prints/pagina-do-jogo.png) |
| **Catálogo** — os 12 jogos vindos da API, com busca e filtros. | **Página do jogo** — preço e disponibilidade decididos pelo servidor. |

| Checkout | Recibo do pedido |
| --- | --- |
| ![Checkout com os dados do cliente, validação de CPF e a escolha entre Pix e boleto](prints/checkout.png) | ![Recibo do pedido pago com o botão de estornar da conta de operação](prints/recibo-aprovado.png) |
| **Checkout** — validação de CPF no navegador e escolha do método. | **Recibo** — pagamento aprovado, com as ações de operação. |

| Meus pedidos | Operação |
| --- | --- |
| ![Histórico de pedidos com o status de cada cobrança](prints/meus-pedidos.png) | ![Fila de cobranças da conta de operação com as ações de estornar e cancelar](prints/operacao.png) |
| **Meus pedidos** — histórico com o status atualizado. | **Operação** — fila de cobranças e ações sobre cada uma. |

---

## 📑 Sumário

1. [Sobre o projeto](#1-sobre-o-projeto)
2. [Funcionalidades](#2-funcionalidades)
3. [Tecnologias](#3-tecnologias)
4. [Arquitetura](#4-arquitetura)
5. [Rodando local](#5-rodando-local)
6. [Testes](#6-testes)
7. [Deploy](#7-deploy)
8. [Documentação](#8-documentação)
9. [Uso de IA](#9-uso-de-ia)
10. [Autor](#10-autor)

---

## 1. Sobre o projeto

E-commerce de **jogos digitais** em duas partes que conversam por HTTP:

| Parte | Pasta | O que é |
| --- | --- | --- |
| **Backend** | `backend/` | API REST em Python (FastAPI): cadastro e login, catálogo, criação e acompanhamento de pagamentos, histórico de compras, webhooks do gateway e fila de operação. |
| **Frontend** | `frontend/` | Interface em React (Vite + TypeScript): vitrine, conta, checkout com Pix ou boleto, tela do QR Code e histórico de pedidos. |

O núcleo do projeto é o **fluxo de pagamento**, construído para situações reais —
cliente que clica duas vezes, queda de rede no meio da cobrança, webhook que chega
repetido ou fora de ordem — e não só para o "caminho feliz".

O gateway é o **Asaas**, em ambiente **sandbox**: a cobrança Pix devolve a imagem do
QR Code e o código Copia e Cola, e o status do pagamento muda sozinho quando o
webhook chega.

## 2. Funcionalidades

**Backend**

- Cadastro e login com senha em **Argon2id** e sessão por **JWT** de curta duração.
- Catálogo no banco (tabela `products`), com listagem, detalhe e retirada de venda.
- Criação de pagamento por **Pix** (QR Code + Copia e Cola) ou **boleto**.
- **Idempotência** com o header `Idempotency-Key`: repetir a requisição não cobra de novo.
- **Webhook do Asaas** protegido por token, processando cada evento uma única vez.
- Recuperação de pagamentos "órfãos" (quando o processo cai no meio da criação).
- Histórico paginado e consulta de um pagamento que reconsulta o gateway quando ainda
  está pendente.
- Conta de **operação** (`is_admin`) que aprova, cancela e estorna cobranças.
- **Rate limit** por IP, CORS restrito, erros em formato padronizado e validação de CPF.

**Frontend**

- Vitrine com capa, gênero, ano e preço, vindos da API.
- Cadastro, login e rotas protegidas.
- Checkout com **Pix** ou **boleto**, QR Code, botão de copiar o código e acompanhamento
  do status até a confirmação.
- Histórico de compras com o status de cada pedido.
- Página **Operação** com a fila de cobranças e as ações sobre cada uma.

## 3. Tecnologias

**Backend:** Python 3.14 · FastAPI · Uvicorn · SQLAlchemy 2 · Alembic · PostgreSQL
(psycopg 3) · Pydantic 2 · Argon2 · PyJWT · httpx · slowapi · pytest · respx · Docker

**Frontend:** React 18 · TypeScript · Vite · TanStack Query · React Router · Vitest

**Plataforma:** [Neon](https://neon.tech/) (PostgreSQL serverless) ·
[Render](https://render.com/) (API em Docker) · [Vercel](https://vercel.com/) (SPA) ·
[Asaas](https://www.asaas.com/) (gateway de pagamento)

## 4. Arquitetura

```
   navegador
      │  https://desafio-junto-se-faz.vercel.app      (Vercel: HTML, CSS e JS)
      ▼
   Vercel ──HTTPS──▶ https://desafiojuntosefaz.onrender.com   (Render: FastAPI)
                                                   │
                                                   ▼
                                        Neon (PostgreSQL serverless)
                                                   │
                                                   ▼
                                        Asaas (gateway de pagamento)
```

O backend segue uma arquitetura em camadas, cada uma com uma responsabilidade:

| Camada | Pasta | Responsabilidade |
| --- | --- | --- |
| Rotas | `app/routers` | HTTP: valida a entrada e devolve a resposta |
| Schemas | `app/schemas` | Contrato de entrada e saída (Pydantic) |
| Regras | `app/services` | Regra de negócio (catálogo, auth, pagamentos, webhook) |
| Gateway | `app/gateways` | Única parte que conhece a API do Asaas |
| Base | `app/core`, `app/models` | Config, banco, segurança, erros, tabelas |

Decisões que valem destacar: o **preço é sempre o do servidor** (o cliente escolhe o
produto, não o valor); **idempotência por usuário** evita cobrança duplicada; o
**webhook é autenticado por token** e gravado em `webhook_events` antes de ser
processado, então evento repetido não reprocessa; e o status **nunca volta de
"aprovado"** por um evento atrasado.

## 5. Rodando local

### Com Docker (o caminho mais curto)

```bash
git clone https://github.com/gabeRN1/DesafioJuntoSeFaz.git
cd DesafioJuntoSeFaz
cp backend/.env.example backend/.env   # preencha DATABASE_URL, SECRET_KEY e GATEWAY_API_KEY
docker compose up --build
```

O compose sobe o **PostgreSQL** e a **API** (`http://localhost:8000`, docs em
`http://localhost:8000/docs`). O front roda em outro terminal, com `npm run dev`
(`http://localhost:5173`).

### Sem Docker

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                    # preencha DATABASE_URL, SECRET_KEY e GATEWAY_API_KEY
alembic upgrade head                    # cria as tabelas
python -m scripts.seed_products         # carrega o catálogo (idempotente)
uvicorn app.main:app --reload

# frontend (outro terminal)
cd frontend
npm ci
cp .env.example .env                    # VITE_API_URL=http://localhost:8000
npm run dev
```

## 6. Testes

| Suíte | Como rodar | Cobertura |
| --- | --- | --- |
| Backend (208 testes) | `cd backend && pytest` | API, regras de negócio, webhook, idempotência, auth, gateway (com `respx`) e scripts |
| Frontend (22 testes) | `cd frontend && npm test` | sessão, CPF, formatação e idempotência do checkout |

As duas suítes também rodam no CI a cada push (`.github/workflows/ci.yml`).

## 7. Deploy

| Parte | Onde | Como |
| --- | --- | --- |
| Banco | Neon | PostgreSQL serverless com URL *pooled* e TLS obrigatório |
| API | Render | Web Service em Docker; na subida roda `alembic upgrade head` e sincroniza o catálogo |
| Front | Vercel | SPA React/Vite com rewrite de SPA e headers de segurança |

O passo a passo completo (variáveis de ambiente, webhook do Asaas, conta de operação,
plano free e seus efeitos, tabela de problemas comuns) está em **[DEPLOY.md](DEPLOY.md)**.
O ambiente publicado foi validado ponta a ponta: checkout Pix com QR Code, idempotência,
fila de operação e a entrega real do webhook do Asaas gravada no Neon.

## 8. Documentação

| Documento | Conteúdo |
| --- | --- |
| [backend/README.md](backend/README.md) | Documentação completa da API: arquitetura, gateway, variáveis, execução local, roteiro de testes, referência das rotas, segurança, migrations e testes |
| [frontend/README.md](frontend/README.md) | Documentação do front: estrutura por *features*, estado, sessão, acessibilidade e publicação |
| [DEPLOY.md](DEPLOY.md) | Publicação no Neon + Render + Vercel, checklist e resolução de problemas |
| [AI_LOG.md](AI_LOG.md) | Registro do uso de inteligência artificial no projeto |

## 9. Uso de IA

A IA generativa foi usada **somente para a estrutura do projeto e para a ajuda no
deploy, com micro ajustes pontuais**. As regras de negócio e a revisão final do
código são responsabilidade do autor. Detalhes em [AI_LOG.md](AI_LOG.md).

## 10. Autor

**Gabriel** — GitHub: [@gabeRN1](https://github.com/gabeRN1)

E-mail e LinkedIn: preencha aqui antes de publicar.

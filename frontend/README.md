# Cartucho — frontend

Loja de jogos para PC: vitrine, compra por Pix ou boleto e acompanhamento do pedido.
Interface em português do Brasil, com cara de revista de games impressa e recibo de compra.

O front consome a API que já existe em `../backend`. Ele não tem banco, não guarda segredo
e só conversa com a API por `VITE_API_URL`.

## Printes

| Vitrine | Página do jogo | Checkout | Recibo | Meus pedidos | Operação |
| --- | --- | --- | --- | --- | --- |
| ![Catálogo com os 12 jogos, filtro por busca, gênero e ano](../prints/catalogo.png) | ![Página do jogo com a capa, gênero, plataforma, ano e o preço que o servidor definiu](../prints/pagina-do-jogo.png) | ![Checkout com os dados do cliente, validação de CPF e a escolha entre Pix e boleto](../prints/checkout.png) | ![Recibo do pedido pago com o botão de estornar da conta de operação](../prints/recibo-aprovado.png) | ![Histórico de pedidos com o status de cada cobrança](../prints/meus-pedidos.png) | ![Fila de cobranças da conta de operação com as ações de estornar e cancelar](../prints/operacao.png) |

## Stack

- React 18 + TypeScript + Vite
- `react-router-dom` para as rotas
- TanStack Query para os dados do servidor
- CSS próprio com variáveis de design (`src/shared/styles/tokens.css`) e CSS Modules
- Vitest para os testes unitários

Sem biblioteca de componentes, sem framework de CSS, sem pacote de animação.

## Como rodar

```bash
cd frontend
npm install
cp .env.example .env      # aponte VITE_API_URL para a API local
npm run dev               # http://localhost:5173
```

### Scripts

| Script | O que faz |
| --- | --- |
| `npm run dev` | Servidor de desenvolvimento do Vite (porta 5173). |
| `npm run build` | Checagem de tipos (`tsc -b`) + build de produção em `dist/`. |
| `npm run typecheck` | Só a checagem de tipos, sem emitir arquivos. |
| `npm test` | Testes unitários (Vitest). |
| `npm run preview` | Serve o build de produção localmente. |

## API local (modo de desenvolvimento)

Para testar o fluxo completo sem depender de produção, suba o backend com o gateway em
sandbox:

```bash
# na raiz do repositório
cp backend/.env.example backend/.env
# preencha GATEWAY_API_KEY com a chave do sandbox do Asaas
docker compose up --build
```

Com isso a API sobe em `http://localhost:8000` (Postgres 16 junto) e o catálogo é carregado
no start. O front continua com `VITE_API_URL=http://localhost:8000`.

Detalhe do sandbox: o Pix criado no sandbox não é pago de verdade, então o status não vira
`approved` sozinho. Para ver a tela de aprovação, aprove o pagamento pela aba de pagamentos
do Asaas sandbox, ou use a **baixa manual** que o próprio projeto oferece (veja
"Operação" abaixo). O front acompanha qualquer mudança de status por polling, então o resto
do fluxo funciona igual.

### Conta de operação

Quem pode baixar, cancelar ou estornar uma cobrança é uma conta de operação, marcada no
servidor (`users.is_admin`). Ela é criada no backend, não pelo front:

```bash
cd ../backend
python -m scripts.create_admin "op@exemplo.com" "uma senha forte"
```

Depois de entrar com essa conta, o front mostra o link **Operação** no cabeçalho e a página
`/operacao` com a fila de cobranças e os botões de ação. A permissão é conferida pela API:
uma conta comum que chamar as rotas de operação recebe `403 forbidden`.

Se a `GATEWAY_API_KEY` do `backend/.env` estiver inválida, a API responde `502` com
`gateway_error` e o front mostra "O pagamento não passou agora. Tente outra vez em
instantes." — nesse caso o pedido é criado e fica com status `failed`.

Para o QR Code do Pix aparecer, a conta do Asaas precisa ter uma chave Pix cadastrada
(boa parte das contas de sandbox não tem). Sem ela, o Asaas responde "Você não possui uma
chave Pix cadastrada para recebimentos de cobranças via Pix", a API devolve o pagamento com
`pix: null` e o front avisa que o QR Code ainda não chegou. O fluxo de boleto funciona
mesmo sem chave Pix.

O `CORS_ORIGINS` do backend precisa incluir `http://localhost:5173` (já é o padrão).

## Variáveis de ambiente

| Variável | Uso |
| --- | --- |
| `VITE_API_URL` | Base da API. Única configuração do front. Sem segredo: é só a URL pública da API. |

## Estrutura

```
src/
├── features/
│   ├── catalogo/   vitrine com busca, filtro por gênero e ordenação (?q=, ?genero=, ?ordem=)
│   ├── jogo/       página do jogo
│   ├── auth/       entrar e criar conta
│   ├── checkout/   recibo do checkout e a tela do pedido (Pix, boleto e status)
│   ├── pedidos/   histórico paginado
│   └── admin/      fila de operação e as ações sobre a cobrança
├── shared/
│   ├── api/        tipos, cliente HTTP único e tradução dos erros
│   ├── auth/       sessão (JWT em memória + sessionStorage) e contexto de autenticação
│   ├── lib/        funções puras (CPF, moeda, datas)
│   ├── styles/     tokens e estilos globais
│   └── ui/         componentes compartilhados (capa, botão, input, status, skeletons)
└── App.tsx         rotas e proteção de sessão
```

## Decisões que valem registro

- **Sessão.** O JWT vive na memória e tem uma cópia em `sessionStorage`. Qualquer `401`
  limpa a sessão e leva para `/entrar` guardando a rota de origem; a tela avisa
  "Sua sessão expirou. Entre de novo para continuar."
- **A conta vive no servidor.** No `sessionStorage` só ficam o token e o prazo dele. Nome,
  e-mail e a permissão (`is_admin`) são lidos do servidor em `GET /auth/me` a cada abertura
  do site — o front não guarda cópia da conta nem decide, por conta própria, quem tem
  permissão. O botão de operação aparece porque o servidor disse que a conta é de operação;
  quem autoriza a ação é a API.
- **Operação.** `src/features/admin/AdminActions.tsx` monta as três ações (aprovar, cancelar,
  estornar) com confirmação em dois toques e erro legível na tela. Depois da ação, as
  consultas de pedido e de lista são invalidadas. A página `/operacao` (rota protegida,
  `/operacao` só para conta de operação) lista as cobranças de todos os clientes.
- **Idempotência.** Cada tentativa de checkout usa um UUID no header `Idempotency-Key`. A
  chave fica em `sessionStorage` até o pagamento ser criado, então clique duplo, F5 e retry
  reaproveitam a mesma chave. Quando o jogo ou os dados mudam, nasce outra chave.
- **CPF.** Vive só no estado do formulário: nunca vai para storage, URL, log ou estado global.
  A máscara e os dígitos verificadores são validados no cliente com o mesmo algoritmo do
  backend (`src/shared/lib/cpf.ts`).
- **Pagamento.** While `pending`, a tela consulta `GET /payments/{id}` a cada 5 s e pausa
  quando a aba fica oculta (`visibilitychange`). Status final encerra o polling. A lista de
  "Meus pedidos" também se atualiza sozinha enquanto houver pedido pendente, e é invalidada
  quando o status do pedido muda.
- **Pix.** O checkout manda o método nos dois vocabulários: `method` (`pix`/`boleto`) e
  `billingType` (`PIX`/`BOLETO`, o nome do gateway). A resposta traz `pix` com a imagem do
  QR Code em base64 (`image_base64`), o código copia-e-cola (`copy_paste`) e a expiração.
  Se o QR ainda não tiver chegado, a tela mostra "Tentar de novo" em vez de deixar o
  cliente sem caminho.
- **Simular o Pix pago (sandbox).** A ação de operação da tela do pedido ("Simular Pix
  pago") chama `POST /payments/{id}/approve`, que dá baixa manual no Asaas
  (`receiveInCash`); o webhook do gateway confirma o estado. A tela continua consultando o
  gateway a cada 5 s até o status virar `approved`.
- **Erros.** O cliente HTTP único (`src/shared/api/client.ts`) lança `ApiError` tipado e
  traduz o `code` da API para textos em pt-BR. A mensagem crua da API nunca aparece na tela.
- **Capas.** `cover_url` pode vir nulo ou quebrado: a capa reserva o espaço com
  `aspect-ratio` e cai num fallback tipográfico feito com o nome e o gênero do jogo.

## Divergências em relação ao contrato inicial

O backend é a fonte da verdade. O que mudou na implementação:

- A resposta de `POST /payments` e de `GET /payments/{id}` é **plana** (`PaymentDetail`
  estende `Payment` e ganha `pix`), não vem aninhada em `payment`.
- `GET /payments` aceita `page_size` de 1 a 50; o front usa 10, como pedido.
- O header `Idempotency-Key` aceita de 8 a 64 caracteres em `[A-Za-z0-9_-]`. O UUID gerado
  por `crypto.randomUUID()` cabe no padrão.
- O CPF é devolvido só com os dígitos pelo backend; o front manda os dígitos para evitar
  dupla validação de formato.
- `POST /payments` aceita o método em `method` (`pix`/`boleto`) ou em `billingType`
  (`PIX`/`BOLETO`, vocabulário do Asaas). O front manda os dois, sempre iguais. Se o
  backend receber os dois diferentes, a resposta é `422 validation_error`.

## TODO(backend)

- **Boleto:** a API não devolve o link nem o código de barras do boleto. A tela de pedido
  mostra que o boleto foi gerado e acompanha o status; o ponto onde o botão de abrir o
  boleto entraria está marcado com `TODO(backend)` em
  `src/features/checkout/PaymentPage.tsx`. Nada de campo inventado.
- **Estorno:** o Asaas só estorna cobrança que ele mesmo processou (Pix ou cartão
  recebidos). Cobrança baixada à mão (receiveInCash) ou boleto não são estornáveis por lá;
  a API responde `409 refund_not_allowed` e a tela explica isso em vez de mostrar um erro
  genérico.
- **Chave Pix da conta:** para o QR Code aparecer, a conta do Asaas precisa ter uma chave
  Pix cadastrada. Onde ela não existe, o backend responde `pix: null` e a tela avisa.

## Publicação na Vercel

O `vercel.json` desta pasta (`frontend/vercel.json`) já traz a configuração:

- Build command: `npm run build`
- Output directory: `dist`
- Install command: `npm ci`
- Rewrite de todas as rotas para `index.html` (SPA)
- Headers de segurança (`X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`,
  `Permissions-Policy`) e cache de 1 ano nos assets com hash no nome

No projeto da Vercel, a pasta `frontend` precisa ser a **Root Directory**
(Settings → Build & Deployment → Root Directory). A Vercel recusa `rootDirectory`
dentro do `vercel.json` e lê só o arquivo de configuração da Root Directory — por
isso existe só este, e não uma cópia na raiz do repositório.

Variável de ambiente (a única): `VITE_API_URL` apontando para a API pública
(`https://desafiojuntosefaz.onrender.com`, sem barra no final).

O passo a passo com Render e Neon está em [../DEPLOY.md](../DEPLOY.md).

## Acessibilidade

HTML semântico, foco visível em âncora laranja, navegação por teclado, contraste AA,
`alt` descritivo nas capas, estados de carregamento/erro/vazio em todas as telas e
`prefers-reduced-motion` desligando as transições.

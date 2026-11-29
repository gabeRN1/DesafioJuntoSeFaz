"""Popula (ou atualiza) o catálogo de jogos no banco. Seguro para rodar várias vezes.

Rode a partir de backend/:
    python -m scripts.seed_products

Jogo novo é inserido; jogo que já existe (mesmo id) tem nome, descrição, preço e capa
atualizados. O campo "active" nunca é alterado aqui: quem tirou um jogo de venda continua
com ele fora. Preços em centavos (BRL). Os valores são fictícios, só para a demonstração.
"""
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.product import Product

_STEAM = "https://cdn.cloudflare.steamstatic.com/steam/apps/{}/header.jpg"

GAMES: list[dict] = [
    {
        "id": "hades",
        "name": "Hades",
        "description": "Fuja do submundo grego em combates rápidos. Cada tentativa muda armas, poderes e história.",
        "amount": 5990,
        "genre": "Roguelike",
        "release_year": 2020,
        "cover_url": _STEAM.format(1145360),
    },
    {
        "id": "celeste",
        "name": "Celeste",
        "description": "Escale uma montanha em fases de plataforma precisas, com uma história sobre ansiedade e superação.",
        "amount": 3990,
        "genre": "Plataforma",
        "release_year": 2018,
        "cover_url": _STEAM.format(504230),
    },
    {
        "id": "hollow-knight",
        "name": "Hollow Knight",
        "description": "Explore um reino subterrâneo de insetos, cheio de segredos, chefes difíceis e mapas para desbravar.",
        "amount": 4690,
        "genre": "Metroidvania",
        "release_year": 2017,
        "cover_url": _STEAM.format(367520),
    },
    {
        "id": "stardew-valley",
        "name": "Stardew Valley",
        "description": "Herde uma fazenda, plante, pesque, explore minas e crie laços com a vizinhança.",
        "amount": 2490,
        "genre": "Simulação",
        "release_year": 2016,
        "cover_url": _STEAM.format(413150),
    },
    {
        "id": "dead-cells",
        "name": "Dead Cells",
        "description": "Ação frenética em um castelo que muda a cada tentativa, com combate ágil e muitas armas.",
        "amount": 5490,
        "genre": "Roguelite",
        "release_year": 2018,
        "cover_url": _STEAM.format(588650),
    },
    {
        "id": "disco-elysium",
        "name": "Disco Elysium",
        "description": "RPG de investigação sem combate tradicional, guiado por diálogos e pelas vozes da cabeça do detetive.",
        "amount": 7990,
        "genre": "RPG",
        "release_year": 2019,
        "cover_url": _STEAM.format(632470),
    },
    {
        "id": "elden-ring",
        "name": "Elden Ring",
        "description": "Mundo aberto sombrio com combate desafiador, exploração livre e chefes memoráveis.",
        "amount": 22990,
        "genre": "RPG de ação",
        "release_year": 2022,
        "cover_url": _STEAM.format(1245620),
    },
    {
        "id": "baldurs-gate-3",
        "name": "Baldur's Gate 3",
        "description": "RPG de turnos baseado em Dungeons & Dragons, com escolhas que mudam a campanha e modo cooperativo.",
        "amount": 19990,
        "genre": "RPG",
        "release_year": 2023,
        "cover_url": _STEAM.format(1086940),
    },
    {
        "id": "balatro",
        "name": "Balatro",
        "description": "Roguelike de pôquer em que combos e curingas transformam mãos simples em pontuações absurdas.",
        "amount": 3990,
        "genre": "Cartas",
        "release_year": 2024,
        "cover_url": _STEAM.format(2379780),
    },
    {
        "id": "outer-wilds",
        "name": "Outer Wilds",
        "description": "Explore um sistema solar preso em um ciclo de 22 minutos e descubra o que está por trás dele.",
        "amount": 4590,
        "genre": "Aventura",
        "release_year": 2019,
        "cover_url": _STEAM.format(753640),
    },
    {
        "id": "slay-the-spire",
        "name": "Slay the Spire",
        "description": "Monte seu baralho enquanto sobe uma torre, combinando cartas e relíquias em um roguelike estratégico.",
        "amount": 4990,
        "genre": "Cartas",
        "release_year": 2019,
        "cover_url": _STEAM.format(646570),
    },
    {
        "id": "vampire-survivors",
        "name": "Vampire Survivors",
        "description": "Sobreviva a hordas crescentes com armas que disparam sozinhas; o desafio é escolher as melhorias certas.",
        "amount": 1990,
        "genre": "Roguelite",
        "release_year": 2022,
        "cover_url": _STEAM.format(1794680),
    },
]


def seed(db: Session) -> tuple[int, int]:
    """Insere os jogos novos e atualiza os existentes. Devolve (criados, atualizados)."""
    created = updated = 0
    for game in GAMES:
        product = db.get(Product, game["id"])
        if product is None:
            db.add(Product(platform="PC", **game))
            created += 1
        else:
            for field, value in game.items():
                setattr(product, field, value)
            updated += 1
    db.commit()
    return created, updated


def main() -> None:
    with SessionLocal() as db:
        created, updated = seed(db)
    print(f"Catálogo sincronizado: {created} criados, {updated} atualizados.")


if __name__ == "__main__":
    main()

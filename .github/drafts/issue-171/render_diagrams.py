"""Render the issue #171 C4 drafts as local, accessible SVG files."""

from html import escape
from pathlib import Path
from textwrap import wrap


ROOT = Path(__file__).resolve().parent
LANGUAGES = {
    "pt-BR": {
        "context": "C4: contexto do portfólio",
        "containers": "C4: contêineres do portfólio",
        "visitor": "Visitante",
        "agent": "Agente compatível",
        "browser": "Navegador / PWA",
        "edge": "Cloudflare",
        "pages": "GitHub Pages",
        "backend": "Backend Web Push Azure",
        "data": "Cosmos DB e Storage Queue",
        "vault": "Key Vault",
        "push": "Serviços Web Push",
        "function": "Functions API (.NET isolated)",
        "worker": "Functions worker de envio",
        "cosmos": "Cosmos DB",
        "queue": "Storage Queue",
        "release": "GitHub Actions",
        "public": "HTTPS público",
        "api": "HTTPS direto à API",
        "enqueue": "enfileira",
        "consume": "consome",
        "send": "envia",
        "notify": "entrega possível",
        "secret": "acessa segredo",
        "read": "lê conteúdo público",
        "static": "entrega arquivos estáticos",
        "legend": "Linha contínua: chamada síncrona; linha tracejada: fluxo assíncrono ou eventual.",
        "person": "Pessoa", "edge_kind": "Borda", "static_kind": "Site estático",
        "system": "Sistema", "managed": "Serviços gerenciados", "external": "Sistema externo",
        "browser_kind": "Navegador + SW", "dns_kind": "DNS / borda", "api_kind": "API HTTPS",
        "data_kind": "Dados", "queue_kind": "Mensagens assíncronas", "worker_kind": "Gatilho de fila",
        "secret_kind": "Segredos", "release_kind": "CI / release",
    },
    "en": {
        "context": "C4: portfolio context",
        "containers": "C4: portfolio containers",
        "visitor": "Visitor",
        "agent": "Compatible agent",
        "browser": "Browser / PWA",
        "edge": "Cloudflare",
        "pages": "GitHub Pages",
        "backend": "Azure Web Push backend",
        "data": "Cosmos DB and Storage Queue",
        "vault": "Key Vault",
        "push": "Web Push services",
        "function": "Functions API (.NET isolated)",
        "worker": "Functions send worker",
        "cosmos": "Cosmos DB",
        "queue": "Storage Queue",
        "release": "GitHub Actions",
        "public": "public HTTPS",
        "api": "direct HTTPS to API",
        "enqueue": "enqueues",
        "consume": "consumes",
        "send": "sends",
        "notify": "possible delivery",
        "secret": "reads secret",
        "read": "reads public content",
        "static": "serves static files",
        "legend": "Solid line: synchronous call; dashed line: asynchronous or eventual flow.",
        "person": "Person", "edge_kind": "Edge", "static_kind": "Static site",
        "system": "System", "managed": "Managed services", "external": "External system",
        "browser_kind": "Browser + SW", "dns_kind": "DNS / edge", "api_kind": "HTTPS API",
        "data_kind": "Data", "queue_kind": "Async messages", "worker_kind": "Queue trigger",
        "secret_kind": "Secrets", "release_kind": "CI / release",
    },
    "es-419": {
        "context": "C4: contexto del portafolio",
        "containers": "C4: contenedores del portafolio",
        "visitor": "Visitante",
        "agent": "Agente compatible",
        "browser": "Navegador / PWA",
        "edge": "Cloudflare",
        "pages": "GitHub Pages",
        "backend": "Backend Web Push Azure",
        "data": "Cosmos DB y Storage Queue",
        "vault": "Key Vault",
        "push": "Servicios Web Push",
        "function": "Functions API (.NET isolated)",
        "worker": "Functions para envíos",
        "cosmos": "Cosmos DB",
        "queue": "Storage Queue",
        "release": "GitHub Actions",
        "public": "HTTPS público",
        "api": "HTTPS directo a la API",
        "enqueue": "encola",
        "consume": "consume",
        "send": "envía",
        "notify": "posible entrega",
        "secret": "accede al secreto",
        "read": "lee contenido público",
        "static": "sirve archivos estáticos",
        "legend": "Línea continua: llamada síncrona; línea discontinua: flujo asíncrono o eventual.",
        "person": "Persona", "edge_kind": "Borde", "static_kind": "Sitio estático",
        "system": "Sistema", "managed": "Servicios gestionados", "external": "Sistema externo",
        "browser_kind": "Navegador + SW", "dns_kind": "DNS / borde", "api_kind": "API HTTPS",
        "data_kind": "Datos", "queue_kind": "Mensajes asíncronos", "worker_kind": "Disparador de cola",
        "secret_kind": "Secretos", "release_kind": "CI / release",
    },
}


def box(x, y, width, title, kind, fill="#18324b"):
    lines = wrap(title, width=19, break_long_words=False)
    title_lines = "".join(
        f'<text x="{x + width/2}" y="{y + (25 if len(lines)>1 else 31) + i*19}" '
        f'class="name" text-anchor="middle">{escape(part)}</text>'
        for i, part in enumerate(lines)
    )
    return (f'<g><rect x="{x}" y="{y}" width="{width}" height="76" rx="8" '
            f'fill="{fill}" stroke="#76c8d5" stroke-width="2"/>'
            f'{title_lines}<text x="{x + width/2}" y="{y + (64 if len(lines)>1 else 55)}" '
            f'class="kind" text-anchor="middle">{escape(kind)}</text></g>')


def line(x1, y1, x2, y2, label="", dashed=False):
    dash = ' stroke-dasharray="8 6"' if dashed else ""
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2 - 9
    return (f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="#b7e9ef" '
            f'stroke-width="2" marker-end="url(#arrow)"{dash}/>'
            f'<text x="{cx}" y="{cy}" class="label" text-anchor="middle">{escape(label)}</text>')


def route(points, dashed=False):
    dash = ' stroke-dasharray="8 6"' if dashed else ""
    coordinates = " ".join(f"{x},{y}" for x, y in points)
    return (f'<polyline points="{coordinates}" fill="none" stroke="#b7e9ef" '
            f'stroke-width="2" marker-end="url(#arrow)"{dash}/>')


def svg(lang, title, description, body, height):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
            f'viewBox="0 0 1000 {height}" role="img" aria-labelledby="title desc" lang="{lang}">'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>'
            '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" '
            'orient="auto"><path d="M0 0 L8 4 L0 8 Z" fill="#b7e9ef"/></marker></defs>'
            '<style>svg{background:#0b1422;font-family:Arial,sans-serif}.name{fill:#fff;font-size:15px;font-weight:bold}'
            '.kind{fill:#d7e8f2;font-size:13px}.label{fill:#f3d397;font-size:13px}.legend{fill:#d7e8f2;font-size:14px}'
            '.boundary{fill:none;stroke:#88a8c4;stroke-width:2;stroke-dasharray:6 5}</style>'
            f'{body}<text x="20" y="{height - 15}" class="legend">{escape(description)}</text></svg>\n')


def context(t):
    nodes = [box(35, 85, 190, t["visitor"], t["person"]), box(35, 220, 190, t["agent"], t["person"]),
             box(305, 90, 190, t["edge"], t["edge_kind"]), box(590, 90, 190, t["pages"], t["static_kind"]),
             box(305, 280, 190, t["backend"], t["system"]),
             box(590, 280, 190, t["data"], t["managed"]),
             box(795, 280, 190, t["push"], t["external"])]
    edges = [line(225, 123, 305, 123), line(225, 258, 305, 150),
             line(495, 123, 590, 123), line(145, 161, 305, 318),
             line(495, 318, 590, 318),
             route([(400, 356), (400, 370), (890, 370), (890, 356)], True),
             route([(890, 356), (890, 395), (20, 395), (20, 161), (35, 161)], True)]
    return "".join(edges + nodes)


def containers(t):
    nodes = [box(20, 75, 170, t["browser"], t["browser_kind"]),
             box(245, 75, 170, t["edge"], t["dns_kind"]),
             box(470, 75, 170, t["pages"], "HTML / CSS / JS"),
             box(245, 250, 170, t["function"], t["api_kind"]),
             box(470, 250, 170, t["cosmos"], t["data_kind"]),
             box(695, 250, 170, t["queue"], t["queue_kind"]),
             box(470, 410, 170, t["worker"], t["worker_kind"]),
             box(245, 410, 170, t["vault"], t["secret_kind"]),
             box(695, 410, 170, t["push"], t["external"]),
             box(20, 410, 170, t["release"], t["release_kind"])]
    edges = [line(190, 113, 245, 113), line(415, 113, 470, 113),
             line(105, 151, 245, 288), line(415, 288, 470, 288),
             line(780, 326, 640, 448, "", True),
             line(550, 410, 550, 326),
             line(640, 448, 695, 448, "", True),
             line(470, 448, 415, 448),
             route([(190, 448), (205, 448), (205, 360), (780, 360), (780, 326)], True),
             route([(865, 448), (875, 485), (5, 485), (5, 113), (20, 113)], True)]
    return "".join(edges + nodes)


def main():
    for lang, t in LANGUAGES.items():
        for name, body, height in (("context", context(t), 450), ("containers", containers(t), 520)):
            (ROOT / f"{name}.{lang}.svg").write_text(
                svg(lang, t[name], t["legend"], body, height), encoding="utf-8")


if __name__ == "__main__":
    main()

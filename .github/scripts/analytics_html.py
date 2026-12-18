"""Shared HTML for the analytics preference and its edge CSP contract."""

import json
from pathlib import Path

POLICY = json.loads((Path(__file__).resolve().parents[1] / "security-edge-policy.json").read_text(encoding="utf-8"))
ASSETS = (
    '  <link rel="stylesheet" href="/assets/css/analytics.css">\n'
    '  <script type="module" src="/assets/js/analytics.mjs"></script>'
)
COPY = {
    "pt-BR": ("/", "Preferências de estatísticas", "A coleta de estatísticas está desativada.",
              "Aceitar estatísticas", "Recusar estatísticas", "Revogar consentimento", "Privacidade das estatísticas"),
    "en": ("/en/", "Analytics preferences", "Analytics is currently off.",
           "Allow analytics", "Decline analytics", "Withdraw consent", "Analytics privacy"),
    "es-419": ("/es/", "Preferencias de estadísticas", "La recopilación de estadísticas está desactivada.",
               "Aceptar estadísticas", "Rechazar estadísticas", "Revocar el consentimiento", "Privacidad de las estadísticas"),
}


def meta_csp(group="institutional"):
    policy = POLICY["htmlClasses"][group]["enforcementCsp"].replace("; frame-ancestors 'none'", "")
    return f'<meta http-equiv="Content-Security-Policy" content="{policy}">'


def preferences(language, page_kind=""):
    home, title, disabled, accept, decline, revoke, privacy = COPY[language]
    page = f' data-analytics-page="{page_kind}"' if page_kind else ""
    return f'''  <details class="analytics-preferences" data-analytics{page}>
    <summary>{title}</summary>
    <p role="status" data-analytics-status>{disabled}</p>
    <div data-analytics-controls hidden>
      <button type="button" data-analytics-accept>{accept}</button>
      <button type="button" data-analytics-decline>{decline}</button>
      <button type="button" data-analytics-revoke>{revoke}</button>
    </div>
    <a href="{home}#analytics-privacy">{privacy}</a>
  </details>'''

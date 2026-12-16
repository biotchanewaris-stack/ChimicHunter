"""Veille emploi : offres ingénieur chimie / environnement des 7 derniers jours (API Adzuna)."""
import html, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

RECHERCHES = [
    "ingénieur formulation", "ingénieur qualité", "ingénieur chimie", "ingénieur chimiste",
    "ingénieur environnement", "ingénieur procédés", "ingénieur HSE", "ingénieur QHSE",
    "ingénieur déchets", "ingénieur traitement eau",
]
PAGES = 2  # 50 offres par page

def norme(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower().strip()

def chercher(mots, page):
    params = urllib.parse.urlencode({
        "app_id": os.environ["ADZUNA_APP_ID"], "app_key": os.environ["ADZUNA_APP_KEY"],
        "what": mots, "max_days_old": 7, "sort_by": "date", "results_per_page": 50,
    })
    url = f"https://api.adzuna.com/v1/api/jobs/fr/search/{page}?{params}"
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r).get("results", [])

def collecter():
    limite = datetime.now(timezone.utc) - timedelta(days=7)
    offres, echecs = {}, 0
    for mots in RECHERCHES:
        for page in range(1, PAGES + 1):
            try:
                resultats = chercher(mots, page)
            except KeyError:
                sys.exit("Clés Adzuna manquantes (ADZUNA_APP_ID, ADZUNA_APP_KEY).")
            except Exception as e:
                echecs += 1
                print(f"Échec « {mots} » : {type(e).__name__}", file=sys.stderr)
                break
            for o in resultats:
                titre = re.sub(r"<[^>]+>", "", o.get("title", ""))
                date = datetime.fromisoformat(o["created"].replace("Z", "+00:00"))
                if date < limite or "ingenieur" not in norme(titre):
                    continue
                ent = o.get("company", {}).get("display_name", "Entreprise non précisée")
                lieu = o.get("location", {}).get("display_name", "")
                offres[(norme(titre), norme(ent), norme(lieu))] = {
                    "titre": titre, "ent": ent, "lieu": lieu, "date": date, "url": o["redirect_url"]}
            time.sleep(3)  # reste sous la limite d'appels par minute
            if len(resultats) < 50:
                break
    if not offres and echecs:
        sys.exit("Aucune offre récupérée : l'ancienne page est conservée.")
    return sorted(offres.values(), key=lambda o: o["date"], reverse=True)

def page_html(offres):
    e = html.escape
    lignes = "".join(
        f'<li><a href="{e(o["url"])}" target="_blank" rel="noopener">{e(o["titre"])}</a>'
        f'<p>{e(o["ent"])}, {e(o["lieu"])} — publiée le {o["date"]:%d/%m}</p></li>'
        for o in offres)
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Offres chimie et environnement</title>
<style>:root{{color-scheme:light dark}}body{{font:16px/1.5 system-ui,sans-serif;max-width:46rem;margin:auto;padding:1rem}}
input{{width:100%;box-sizing:border-box;font:inherit;padding:.6rem}}ul{{padding:0;list-style:none}}
li{{border-left:4px solid #0f8a6d;padding-left:.8rem;margin:1.2rem 0}}li p{{margin:0;opacity:.75}}a{{color:inherit;font-weight:600}}</style>
<h1>Offres chimie et environnement</h1>
<p>{len(offres)} offres des 7 derniers jours. Mise à jour le {datetime.now(timezone.utc):%d/%m/%Y}. Source : <a href="https://www.adzuna.fr">Jobs by Adzuna</a></p>
<input id="q" placeholder="Filtrer : métier, ville, entreprise" aria-label="Filtrer les offres">
<ul>{lignes}</ul>
<script>const n=t=>t.normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").toLowerCase();
q.oninput=()=>document.querySelectorAll("li").forEach(l=>l.hidden=!n(l.textContent).includes(n(q.value)))</script></html>"""

if __name__ == "__main__":
    offres = collecter()
    os.makedirs("docs", exist_ok=True)
    with open("docs/index.html", "w", encoding="utf-8") as f:
        f.write(page_html(offres))
    print(len(offres), "offres")

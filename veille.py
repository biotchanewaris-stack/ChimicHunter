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

MODELE = """<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ChimicHunter</title>
<style>
:root{color-scheme:light dark;--fond:#eef4f3;--carte:#fff;--texte:#12302f;--doux:#4f6b69;--accent:#08705c;--sur:#fff}
@media(prefers-color-scheme:dark){:root{--fond:#0d1a1a;--carte:#152726;--texte:#e4f1ee;--doux:#9dbbb6;--accent:#5fd3b5;--sur:#06201a}}
body{margin:auto;max-width:46rem;padding:1rem;background:var(--fond);color:var(--texte);font:16px/1.5 system-ui,sans-serif}
h1{margin:.5rem 0 0}p{color:var(--doux);margin:.2rem 0}
.outils{position:sticky;top:0;background:var(--fond);padding:.6rem 0}
input,select,button{font:inherit;color:inherit;background:var(--carte);border:1px solid var(--doux);border-radius:.5rem;padding:.5rem .7rem}
input{width:100%;box-sizing:border-box;margin-bottom:.5rem}
.filtres{display:flex;flex-wrap:wrap;gap:.4rem}
button[aria-pressed=true]{background:var(--accent);color:var(--sur)}
article{background:var(--carte);border-radius:.8rem;padding:1rem;margin:.8rem 0}
article h2{font-size:1.05rem;margin:0}
.new{color:var(--accent);font-weight:700}
.voir{display:inline-block;margin-top:.6rem;background:var(--accent);color:var(--sur);padding:.45rem .9rem;border-radius:.5rem;text-decoration:none}
a{color:var(--accent)}
</style>
<h1>ChimicHunter</h1>
<p>Ingénieurs chimie et environnement. Mise à jour le __DATE__. <a href="https://www.adzuna.fr">Jobs by Adzuna</a></p>
<div class="outils"><input id="q" type="search" placeholder="Métier, entreprise, ville" aria-label="Rechercher">
<div class="filtres" id="f">__BOUTONS__<select id="v" aria-label="Ville"><option value="">Toutes les villes</option>__VILLES__</select></div></div>
<p id="n" aria-live="polite"></p>
__CARTES__
<p id="vide" hidden>Aucune offre ne correspond. Effacez la recherche ou choisissez « Tout ».</p>
<script>
const norme=t=>t.normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").toLowerCase();
let cat="";
function filtrer(){let total=0;document.querySelectorAll("article").forEach(a=>{
a.hidden=!(norme(a.textContent).includes(norme(q.value))&&(!cat||a.dataset.cat===cat)&&(!v.value||a.dataset.ville===v.value));
if(!a.hidden)total++});n.textContent=total+" offre(s)";vide.hidden=total>0}
f.querySelectorAll("button").forEach(b=>b.onclick=()=>{cat=b.value;
f.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",x===b));filtrer()});
q.oninput=v.onchange=filtrer;filtrer();
</script></html>"""

CATEGORIES = {"Formulation": ["formulation"], "Qualité et HSE": ["qualite", "hse", "qse"],
    "Environnement": ["environnement", "dechet", "eau"], "Procédés": ["procede"]}

def categorie(titre):
    t = norme(titre)
    for nom, mots in CATEGORIES.items():
        if any(re.search(rf"\b{m}", t) for m in mots):
            return nom
    return "Chimie et autres"

def page_html(offres):
    e = html.escape
    maintenant = datetime.now(timezone.utc)
    cartes, villes = [], set()
    for o in offres:
        ville = o["lieu"].split(",")[0].strip()
        villes.add(ville)
        nouveau = '<span class="new">Nouveau · </span>' if maintenant - o["date"] < timedelta(days=1) else ""
        cartes.append(
            f'<article data-cat="{e(categorie(o["titre"]))}" data-ville="{e(ville)}"><h2>{e(o["titre"])}</h2>'
            f'<p>{e(o["ent"])}<br>{e(o["lieu"])}</p><p>{nouveau}Publiée le {o["date"]:%d/%m}</p>'
            f'<a class="voir" href="{e(o["url"])}" target="_blank" rel="noopener">Voir l’offre</a></article>')
    boutons = '<button value="" aria-pressed="true">Tout</button>' + "".join(
        f'<button value="{e(c)}" aria-pressed="false">{e(c)}</button>' for c in [*CATEGORIES, "Chimie et autres"])
    options = "".join(f"<option>{e(v)}</option>" for v in sorted(villes) if v)
    return (MODELE.replace("__DATE__", f"{maintenant:%d/%m/%Y}").replace("__BOUTONS__", boutons)
            .replace("__VILLES__", options).replace("__CARTES__", "".join(cartes)))

if __name__ == "__main__":
    offres = collecter()
    os.makedirs("docs", exist_ok=True)
    with open("docs/index.html", "w", encoding="utf-8") as f:
        f.write(page_html(offres))
    print(len(offres), "offres")

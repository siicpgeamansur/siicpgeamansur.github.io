#!/usr/bin/env python3
"""Construit la page d'accueil et l'index de recherche du site siicpgeamansur.github.io.

Source unique : catalogue.json (à la racine du dépôt). Pour ajouter une page au site,
il suffit d'ajouter une entrée dans catalogue.json puis de relancer ce script.
Une entrée peut fournir son propre texte de recherche (clé « texte ») : la page n'est
alors pas téléchargée (utile pour les épisodes de podcast, qui partagent la même page).
La clé « horsGoogle » garde la carte sur l'accueil, mais retire la page de sitemap.xml.

    python3 outils/construire.py                 # télécharge les pages depuis GitHub
    python3 outils/construire.py --sources ..    # lit les pages dans des clones locaux
                                                 # (dossiers mecanique/, SLCI/, ITC/…)
    python3 outils/construire.py --sans-index    # régénère seulement index.html

Produit :
  index.html         page d'accueil (cartes statiques, filtrage instantané)
  search-index.json  texte de chaque page, pour la recherche plein texte
  sitemap.xml        liste des pages du catalogue, pour Google (signalée dans robots.txt)
Aucune dépendance hors bibliothèque standard Python 3.8+.
"""
import argparse, datetime, html, json, os, re, sys, unicodedata, urllib.request
from html.parser import HTMLParser

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
BASE = 'https://siicpgeamansur.github.io/'
ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M5 12h14M12 5l7 7-7 7"/></svg>'
ACTION = {'sii': 'Lancer la simulation', 'itc': 'Lancer l’atelier', 'podcasts': 'Écouter', 'gestion': 'Ouvrir'}
MAX_TEXTE = 9000          # caractères de texte conservés par page (pour les extraits)


# ---------------------------------------------------------------- extraction du texte
class Texte(HTMLParser):
    """Texte visible du balisage + chaînes de caractères « en français » des scripts
    (les pages construisent souvent leur cours, leurs activités et leurs quiz en JavaScript)."""
    SKIP = {'style', 'noscript', 'template'}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.stack, self.titre = [], [], ''
    def handle_starttag(self, tag, attrs):
        self.stack.append(tag)
        if tag in ('p', 'div', 'li', 'br', 'h1', 'h2', 'h3', 'h4', 'tr', 'section', 'article', 'summary', 'legend', 'label', 'button', 'option', 'td', 'th'):
            self.parts.append('\n')
        a = dict(attrs)
        for k in ('title', 'aria-label', 'placeholder', 'alt'):
            if a.get(k) and len(a[k]) > 3: self.parts.append(' ' + a[k] + ' ')
    def handle_endtag(self, tag):
        while self.stack and self.stack.pop() != tag: pass
    def handle_data(self, data):
        cur = self.stack[-1] if self.stack else ''
        if cur in self.SKIP: return
        if cur == 'title': self.titre += data; return
        if cur == 'script': self.parts.append('\n' + chaines_js(data) + '\n'); return
        self.parts.append(data)

def litteraux(js):
    """chaînes '…', "…" et `…` d'un script (commentaires et expressions régulières ignorés)"""
    i, n, prev = 0, len(js), ''
    while i < n:
        c = js[i]
        if c in '\'"`':
            j, buf = i + 1, []
            while j < n and js[j] != c:
                if js[j] == '\\': buf.append(js[j:j + 2]); j += 2; continue
                if c != '`' and js[j] == '\n': break
                buf.append(js[j]); j += 1
            yield ''.join(buf); i, prev = j + 1, c; continue
        if c == '/' and js[i + 1:i + 2] == '/':
            k = js.find('\n', i); i = n if k < 0 else k; continue
        if c == '/' and js[i + 1:i + 2] == '*':
            k = js.find('*/', i + 2); i = n if k < 0 else k + 2; continue
        if c == '/' and (prev == '' or prev in '(,=:[!&|?{};+-*%<>~^'):
            j, cls = i + 1, False
            while j < n and js[j] != '\n':
                if js[j] == '\\': j += 2; continue
                if js[j] == '[': cls = True
                elif js[j] == ']': cls = False
                elif js[j] == '/' and not cls: break
                j += 1
            i, prev = j + 1, '/'; continue
        if not c.isspace(): prev = c
        i += 1

def chaines_js(js):
    out = []
    for s in litteraux(js):
        if len(s) < 6: continue
        s = re.sub(r'\$\{[^}]*\}', ' ', s)
        s = s.replace('\\n', ' ').replace("\\'", "'").replace('\\"', '"')
        s = re.sub(r'\\u([0-9a-fA-F]{4})', lambda k: chr(int(k.group(1), 16)), s)
        s = re.sub(r'<[^>]+>', ' ', s)
        s = html.unescape(s)
        mots = re.findall(r"[A-Za-zÀ-ÿœŒ']{2,}", s)
        if len(mots) < 2: continue                                   # identifiants, sélecteurs…
        if re.search(r'=>|[{};=<>|&]|\bfunction\b|\bconst\b|\breturn\b|\buse strict\b|\w\.\w+\(|\b[a-z]+[A-Z]\w*\(|px\b|rgba?\(|#[0-9a-f]{3,6}\b|\s\+\s*$|^\s*\+|^[\s,:.)(]|[,(]\s*$', s): continue
        if re.fullmatch(r'[a-z0-9-]+(?:\s[a-z0-9-]+)?', s.strip()) and '-' in s: continue
        if sum(c.isalpha() for c in s) < 0.55 * len(s.replace(' ', '')): continue
        out.append(s)
    return '\n'.join(out)

def replie(s):
    s = unicodedata.normalize('NFD', s.replace('œ', 'oe').replace('Œ', 'oe').replace('æ', 'ae'))
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn').lower()

def texte_page(source):
    source = re.sub(r'<script type="application/ld\+json">.*?</script>', '', source, flags=re.S)      # données pour Google, pas du texte de cours
    p = Texte(); p.feed(source)
    brut = html.unescape(''.join(p.parts))
    vus, lignes = set(), []
    for l in re.split(r'\n+', brut):
        l = re.sub(r'\s+', ' ', l).strip()
        if len(l) < 3 or l in vus: continue
        vus.add(l); lignes.append(l)
    return p.titre.strip(), lignes

def finaliser(lignes, communes):
    texte = ' · '.join(l for l in lignes if l not in communes)
    mots = sorted(set(re.findall(r"[a-z0-9]{2,}", replie(texte))))
    return texte, mots


# ---------------------------------------------------------------- lecture des pages
def lire(url, sources):
    url = url.split('#')[0]
    chemin = url[len(BASE):] if url.startswith(BASE) else None
    if sources and chemin:
        depot, _, fichier = chemin.partition('/')
        for nom in os.listdir(sources):
            if nom.lower() == depot.lower():
                f = os.path.join(sources, nom, fichier or 'index.html')
                if os.path.exists(f):
                    return open(f, encoding='utf-8', errors='replace').read()
    req = urllib.request.Request(url, headers={'User-Agent': 'siicpgeamansur-index'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', errors='replace')


# ---------------------------------------------------------------- page d'accueil
def e(s): return html.escape(s or '', quote=True)

def cle(u): return u[len(BASE):] if u.startswith(BASE) else u

STATUT = '<button class="st" type="button" data-s="" aria-label="Marquer comme faite"></button>'
COEUR = ('<button class="fav" type="button" aria-pressed="false" aria-label="Ajouter aux favoris"><svg viewBox="0 0 24 24" aria-hidden="true">'
          '<path d="M12 20.3C6.2 16 3 12.700 3 8.900A4.900 4.900 0 0 1 12 6.200 4.900 4.900 0 0 1 21 8.900c0 3.800-3.200 7.100-9 11.400z"/></svg></button>')
LECTURE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z"/></svg>'

def verifier(cat, pages, motifs):
    """Arrête la construction si le catalogue renvoie à une page, un type ou un motif inexistant."""
    pb = []
    for k, (p, d, _) in pages.items():
        if p.get('type', d.get('type')) not in cat['types']: pb.append(f'{k} : type inconnu')
        if p.get('motif') and p['motif'] not in motifs: pb.append(f'{k} : motif inconnu « {p["motif"]} »')
        pb += [f'{k} : podcast introuvable {x}' for x in p.get('podcasts', []) if x not in pages]
    for q in cat.get('parcours', []):
        if q.get('motif') and q['motif'] not in motifs: pb.append(f'parcours {q["id"]} : motif inconnu « {q["motif"]} »')
        pb += [f'parcours {q["id"]} : page introuvable {x}' for x in q['etapes'] if x not in pages]
    if pb: sys.exit('catalogue.json à corriger :\n  ' + '\n  '.join(pb))

def carte(cat, d, g, p, pages):
    ty = cat['types'][p.get('type', d['type'])]
    motif = f'<svg class="mo" viewBox="0 0 64 64" aria-hidden="true"><use href="#m-{p["motif"]}"/></svg>' if p.get('motif') else ''
    pods = ''.join(f'<a class="pod" href="{e(BASE + x)}" title="Podcast associé"><span aria-hidden="true">🎧</span><span class="vh">Podcast associé : </span>{e(pages[x][0]["t"])}</a>'
                   for x in p.get('podcasts', []))
    return (f'<article class="card" data-k="{e(cle(p["u"]))}" data-d="{d["id"]}" data-g="{e(g.get("id") or "")}" data-disc="{d["discipline"]}" data-n="{e(p.get("lvl") or "")}" data-b="{e(p.get("badge") or "")}">'
            f'{motif}<div class="meta"><span class="tag d"><span aria-hidden="true">{ty["icone"]}</span> {e(ty["nom"])}</span><span class="tag">{e(p.get("lvlLabel", ""))}</span></div>'
            f'<h4><a class="lk" href="{e(p["u"])}">{e(p["t"])}</a></h4>'
            f'<p>{e(p["d"])}</p><div class="hit"></div>' + (f'<div class="pods">{pods}</div>' if pods else '') +
            f'<div class="go"><span class="act">{ACTION.get(d["discipline"], "Ouvrir")}{ARROW}</span>{COEUR}{STATUT}</div></article>')

def ligne(d, g, p):
    """épisode de podcast : une ligne de liste de lecture"""
    m = re.match(r'(\d+)\. (.*)', p['t'])
    num, titre = (m.group(1), m.group(2)) if m else ('', p['t'])
    desc = '' if re.match(r'(Épisode de culture|Culture (SII|ITC))', p['d']) else re.sub(r'[ .,]+$', '', p['d'])
    return (f'<div class="card row" data-k="{e(cle(p["u"]))}" data-d="{d["id"]}" data-g="{e(g.get("id") or "")}" data-disc="{d["discipline"]}" data-n="{e(p.get("lvl") or "")}" data-b="{e(p.get("badge") or "")} {e(p.get("lvlLabel") or "")} podcast">'
            f'<span class="play">{LECTURE}</span><span class="num">{num}</span>'
            f'<div class="rt"><h4><a class="lk" href="{e(p["u"])}" title="{e(p["d"])}">{e(titre)}</a></h4>' + (f'<p>{e(desc)}</p>' if desc else '') + '<div class="hit"></div></div>'
            f'<span class="tag d">{e(p.get("badge", ""))}</span><span class="dur">{e(p.get("duree", ""))}</span>{COEUR}{STATUT}</div>')

def rendu_parcours(cat, pages):
    if not cat.get('parcours'): return ''
    niv = {'1': '1re année', '2': '2e année'}
    h = ['<section class="dom" id="parcours" style="--c:#0F766E"><details class="grp" data-id="parcours" open><summary><h2>Parcours guidés</h2>'
         '<span class="sd">Podcasts et simulateurs d’un même chapitre, dans l’ordre pour réviser.</span></summary><div class="packs">']
    for q in cat['parcours']:
        et = [pages[x] for x in q['etapes']]
        li = ''.join(f'<li data-k="{e(x)}"><a href="{e(BASE + x)}"><span aria-hidden="true">{cat["types"][p.get("type", d["type"])]["icone"]}</span>'
                     f'<span>{e(re.sub(r"^[0-9]+[.] ", "", p["t"]))}</span><i aria-hidden="true"></i></a></li>' for x, (p, d, g) in zip(q['etapes'], et))
        themes = ' '.join(dict.fromkeys(y for p, d, g in et for y in (d['id'], g.get('id')) if y and d['id'] != 'podcasts'))
        dp = next((d for p, d, g in et if d['id'] != 'podcasts'), et[0][1])      # domaine du premier simulateur : couleur et pastille
        motif = f'<svg class="mo" viewBox="0 0 64 64" aria-hidden="true"><use href="#m-{q["motif"]}"/></svg>' if q.get('motif') else ''
        h.append(f'<details class="pack" id="p-{q["id"]}" data-p="{q["id"]}" data-disc="{q["discipline"]}" data-n="{q["lvl"]}" data-t="{themes}" style="--c:{dp["color"]}">'
                 f'<summary>{motif}<span class="pk"><span aria-hidden="true">{cat["types"][dp["type"]]["icone"]}</span> {e(dp["court"])}</span><span class="pt"><b>{e(q["t"])}</b><small>{niv.get(q["lvl"], "")} · <span class="pn">{len(et)} étapes</span></small></span><span class="pb" aria-hidden="true"><i></i></span></summary>'
                 f'<p>{e(q["d"])}</p><ol>{li}</ol><button class="link plink" type="button">Copier le lien du parcours</button></details>')
    h.append('</div></details></section>')
    return '\n'.join(h)

def rendu(cat):
    D, nav, cartes, depots = cat['domains'], [], [], []
    modele = open(os.path.join(ICI, 'modele.html'), encoding='utf-8').read()
    pages = {cle(p['u']): (p, d, g) for d in D for g in d['groups'] for p in g['pages']}
    verifier(cat, pages, set(re.findall(r'<symbol id="m-([^"]+)"', modele)))
    par_disc = {}
    for d in D: par_disc.setdefault(d['discipline'], []).append(d)
    nb = lambda d: sum(len(g['pages']) for g in d['groups'])
    nav.append('<button class="nl" type="button" data-disc="all" aria-pressed="true">Tout</button>')
    libelles = {'sii': 'SII', 'itc': 'ITC', 'podcasts': 'Podcasts', 'gestion': 'Gestion CPGE'}
    for disc, doms in par_disc.items():
        items = []
        for d in doms:
            if d['id'] in cat['themes']:
                items.append((d['id'], cat['themes'][d['id']]['title'], d['color'], nb(d)))
            for g in d['groups']:
                if g.get('id') and g['id'] in cat['themes']:
                    items.append((g['id'], cat['themes'][g['id']]['title'], g['color'], len(g['pages'])))
        lab = libelles.get(disc, disc.upper())
        if items:
            menu = ''.join(f'<button type="button" data-t="{i}"><i style="background:{c}"></i>{e(t)}<span class="n">{n}</span></button>' for i, t, c, n in items)
            nav.append(f'<div class="dd"><button class="nl" type="button" data-disc="{disc}" aria-pressed="false" aria-haspopup="true">{lab} ▾</button><div class="dd-menu">{menu}</div></div>')
        else:
            nav.append(f'<button class="nl" type="button" data-disc="{disc}" aria-pressed="false">{lab}</button>')
    for l in cat.get('liens', []):                                         # sites voisins, hors catalogue (SNT)
        nav.append(f'<a class="nl" href="{e(l["u"])}" title="{e(l["d"])}">{e(l["t"])} →</a>')
    sauts = ['<a href="#parcours" style="--c:#0F766E">Parcours</a>'] if cat.get('parcours') else []
    for d in D:
        c = d['color']
        sauts.append(f'<a href="#{d["id"]}" style="--c:{c}">{e(d.get("court") or d["title"])}</a>')
        onde = '<svg viewBox="0 0 64 64" aria-hidden="true"><use href="#m-onde"/></svg>' if d['id'] == 'podcasts' else ''
        h = [f'<section class="dom" id="{d["id"]}" data-disc="{d["discipline"]}" style="--c:{c}">',
             f'<div class="dom-h"><div><small>{e(d["kicker"])}</small><h2>{onde}{e(d["title"])}</h2><p>{e(d["desc"])}</p></div>']
        if d.get('repo'):
            h.append(f'<a class="repo" href="{e(d["repo"])}" target="_blank" rel="noopener">Code source ↗</a>')
            depots.append(f'<li><a href="{e(d["repo"])}" target="_blank" rel="noopener">{e(d["title"].split(" — ")[0])}</a></li>')
        h.append(f'<div class="prog"><span class="pbar" aria-hidden="true"><i class="v"></i><i class="f"></i></span><span class="ptxt">0 / {nb(d)} explorés</span></div></div>')
        liste = d['id'] == 'podcasts'
        for i, g in enumerate(d['groups']):
            gc = g.get('color') or c
            h.append(f'<details class="grp" data-id="{d["id"]}-{e(g.get("id") or g.get("title") or str(i))}" style="--c:{gc}" open><summary><h3>{e(g.get("title") or "Toutes les pages")}</h3><span class="gn">{len(g["pages"])}</span></summary>')
            h.append(f'<div class="{"list" if liste else "grid"}">')
            h += [ligne(d, g, p) if liste else carte(cat, d, g, p, pages) for p in g['pages']]
            h.append('</div></details>')
        h.append('</section>')
        cartes.append('\n'.join(h))
    total = sum(nb(d) for d in D)
    out = (modele.replace('<!--NAV-->', ''.join(nav)).replace('<!--SAUTS-->', ''.join(sauts))
           .replace('<!--CARDS-->', rendu_parcours(cat, pages) + '\n' + '\n'.join(cartes))
           .replace('<!--REPOS-->', ''.join(dict.fromkeys(depots)))
           .replace('<!--THEMES-->', json.dumps(cat['themes'], ensure_ascii=False).replace('</', '<\\/'))
           .replace('<!--STAMP-->', f'{total} pages · mis à jour le {datetime.date.today().strftime("%d/%m/%Y")}'))
    open(os.path.join(RACINE, 'index.html'), 'w', encoding='utf-8').write(out)
    return total


def plan_du_site(cat):
    """sitemap.xml : l'accueil et les pages du catalogue, sauf les podcasts et les pages « horsGoogle » (pages en « noindex »)"""
    urls = dict.fromkeys([BASE] + [p['u'].split('#')[0] for d in cat['domains'] if d['id'] != 'podcasts' for g in d['groups'] for p in g['pages'] if not p.get('horsGoogle')])
    with open(os.path.join(RACINE, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + ''.join(f'  <url><loc>{e(u)}</loc></url>\n' for u in urls) + '</urlset>\n')
    return len(urls)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--sources', help='dossier contenant les clones des dépôts (mecanique, SLCI, ITC…)')
    ap.add_argument('--sans-index', action='store_true', help='ne pas régénérer search-index.json')
    a = ap.parse_args()
    cat = json.load(open(os.path.join(RACINE, 'catalogue.json'), encoding='utf-8'))
    n = rendu(cat)
    print(f'index.html : {n} cartes')
    print(f'sitemap.xml : {plan_du_site(cat)} adresses')
    if a.sans_index: return
    brutes, erreurs = [], []
    for d in cat['domains']:
        for g in d['groups']:
            for p in g['pages']:
                if p.get('texte'):                                       # texte fourni (ex. épisode de podcast)
                    brutes.append((p['u'], [p['texte']])); continue
                try:
                    brutes.append((p['u'], texte_page(lire(p['u'], a.sources))[1]))
                except Exception as x:                                   # page inaccessible : on garde la carte
                    erreurs.append(f"{p['u']} ({x})")
    freq = {}
    for _, lignes in brutes:
        for l in set(lignes): freq[l] = freq.get(l, 0) + 1
    communes = {l for l, n in freq.items() if n >= max(4, len(brutes) // 5)}   # libellés d'interface répétés partout
    pages = []
    for u, lignes in brutes:
        texte, mots = finaliser(lignes, communes)
        pages.append({'u': u, 'x': texte[:MAX_TEXTE], 'w': ' '.join(mots)})
    json.dump({'date': datetime.date.today().isoformat(), 'pages': pages}, open(os.path.join(RACINE, 'search-index.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    taille = os.path.getsize(os.path.join(RACINE, 'search-index.json')) // 1024
    print(f'search-index.json : {len(pages)} pages, {taille} Ko')
    for x in erreurs: print('  inaccessible :', x, file=sys.stderr)


if __name__ == '__main__':
    main()

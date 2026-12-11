#!/usr/bin/env python3
"""Construit la page d'accueil et l'index de recherche du site siicpgeamansur.github.io.

Source unique : catalogue.json (à la racine du dépôt). Pour ajouter une page au site,
il suffit d'ajouter une entrée dans catalogue.json puis de relancer ce script.
Une entrée peut fournir son propre texte de recherche (clé « texte ») : la page n'est
alors pas téléchargée (utile pour les épisodes de podcast, qui partagent la même page).

    python3 outils/construire.py                 # télécharge les pages depuis GitHub
    python3 outils/construire.py --sources ..    # lit les pages dans des clones locaux
                                                 # (dossiers mecanique/, SLCI/, ITC/…)
    python3 outils/construire.py --sans-index    # régénère seulement index.html

Produit :
  index.html         page d'accueil (cartes statiques, filtrage instantané)
  search-index.json  texte de chaque page, pour la recherche plein texte
Aucune dépendance hors bibliothèque standard Python 3.8+.
"""
import argparse, datetime, html, json, os, re, sys, unicodedata, urllib.request
from html.parser import HTMLParser

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
BASE = 'https://siicpgeamansur.github.io/'
ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M5 12h14M12 5l7 7-7 7"/></svg>'
ACTION = {'sii': 'Lancer la simulation', 'itc': 'Lancer l’atelier', 'podcasts': 'Écouter', 'gestion': 'Ouvrir', 'snt': 'Ouvrir l’activité'}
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

def rendu(cat):
    D, nav, cartes, depots = cat['domains'], [], [], []
    par_disc = {}
    for d in D: par_disc.setdefault(d['discipline'], []).append(d)
    nb = lambda d: sum(len(g['pages']) for g in d['groups'])
    nav.append('<button class="nl" type="button" data-disc="all" aria-pressed="true">Tout</button>')
    libelles = {'sii': 'SII', 'itc': 'ITC', 'podcasts': 'Podcasts', 'gestion': 'Gestion CPGE', 'snt': 'SNT (2de)'}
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
    for d in D:
        c = d['color']
        h = [f'<section class="dom" data-disc="{d["discipline"]}" style="--c:{c}">',
             f'<div class="dom-h"><div><small>{e(d["kicker"])}</small><h2>{e(d["title"])}</h2><p>{e(d["desc"])}</p></div>']
        if d.get('repo'):
            h.append(f'<a class="repo" href="{e(d["repo"])}" target="_blank" rel="noopener">Code source ↗</a>')
            depots.append(f'<li><a href="{e(d["repo"])}" target="_blank" rel="noopener">{e(d["title"].split(" — ")[0])}</a></li>')
        h.append('</div>')
        for g in d['groups']:
            gc = g.get('color') or c
            h.append(f'<div class="grp" style="--c:{gc}">' + (f'<h3><i></i>{e(g["title"])}</h3>' if g.get('title') else ''))
            h.append('<div class="grid">')
            for p in g['pages']:
                h.append(
                    f'<a class="card" href="{e(p["u"])}" data-d="{d["id"]}" data-g="{e(g.get("id") or "")}" data-disc="{d["discipline"]}" data-n="{e(p.get("lvl") or "")}">'
                    f'<div class="card-h"><b>{e(p["t"])}</b><span class="meta"><span class="tag d">{e(p.get("badge", ""))}</span><span class="tag">{e(p.get("lvlLabel", ""))}</span></span></div>'
                    f'<p>{e(p["d"])}</p><div class="hit"></div><span class="sp"></span>'
                    f'<span class="go"><span>{ACTION.get(d["discipline"], "Ouvrir")}</span>{ARROW}</span></a>')
            h.append('</div></div>')
        h.append('</section>')
        cartes.append('\n'.join(h))
    modele = open(os.path.join(ICI, 'modele.html'), encoding='utf-8').read()
    total = sum(nb(d) for d in D)
    out = (modele.replace('<!--NAV-->', ''.join(nav)).replace('<!--CARDS-->', '\n'.join(cartes))
           .replace('<!--REPOS-->', ''.join(dict.fromkeys(depots)))
           .replace('<!--THEMES-->', json.dumps(cat['themes'], ensure_ascii=False).replace('</', '<\\/'))
           .replace('<!--STAMP-->', f'{total} pages · mis à jour le {datetime.date.today().strftime("%d/%m/%Y")}'))
    open(os.path.join(RACINE, 'index.html'), 'w', encoding='utf-8').write(out)
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--sources', help='dossier contenant les clones des dépôts (mecanique, SLCI, ITC…)')
    ap.add_argument('--sans-index', action='store_true', help='ne pas régénérer search-index.json')
    a = ap.parse_args()
    cat = json.load(open(os.path.join(RACINE, 'catalogue.json'), encoding='utf-8'))
    n = rendu(cat)
    print(f'index.html : {n} cartes')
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

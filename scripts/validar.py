#!/usr/bin/env python3
"""Validação determinística do site (sem rede, sem IA). Uso: python3 scripts/validar.py"""
import re, sys, pathlib
from html.parser import HTMLParser

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PAGINAS = ["index.html", "piloto-ia/index.html"]
VOID = {"meta", "link", "br", "img", "input", "hr", "path", "rect", "circle", "line", "use", "stop", "polyline", "ellipse"}
erros = []


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pilha, self.ids, self.hrefs, self.srcs, self.spans = [], [], [], [], []
        self.h = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a: self.ids.append(a["id"])
        if tag == "a" and a.get("href"): self.hrefs.append(a["href"])
        if tag in ("img", "script", "link") and (a.get("src") or a.get("href")): self.srcs.append(a.get("src") or a.get("href"))
        if tag == "img" and "alt" not in a: erros.append(f"img sem alt: {a.get('src')}")
        if tag == "a" and a.get("target") == "_blank" and "noopener" not in a.get("rel", ""): erros.append(f"_blank sem noopener: {a['href']}")
        if tag in ("h1", "h2", "h3", "h4"): self.h.append(tag)
        if tag not in VOID: self.pilha.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID: return
        if self.pilha and self.pilha[-1] == tag: self.pilha.pop()
        else: erros.append(f"tag desbalanceada </{tag}> perto da linha {self.getpos()[0]}")


for pg in PAGINAS:
    arq = RAIZ / pg
    txt = arq.read_text(encoding="utf-8")
    s = Scan(); s.feed(txt)
    if s.pilha: erros.append(f"{pg}: tags abertas {s.pilha[:5]}")
    dup = {i for i in s.ids if s.ids.count(i) > 1}
    if dup: erros.append(f"{pg}: ids duplicados {sorted(dup)}")
    if s.h.count("h1") != 1: erros.append(f"{pg}: deve ter 1 h1 (tem {s.h.count('h1')})")
    for m in ("<title>", 'name="description"', 'rel="canonical"', 'property="og:title"', 'property="og:image"', 'name="viewport"'):
        if m not in txt: erros.append(f"{pg}: falta {m}")
    # i18n: todo .pt é seguido imediatamente por um .en (span ou tspan)
    pt = len(re.findall(r'<(span|tspan) class="pt">', txt))
    pares = len(re.findall(r'<(span|tspan) class="pt">(?:(?!<(?:span|tspan) class="pt">).)*?</(?:span|tspan)><(?:span|tspan) class="en"', txt, re.S))
    if pt != pares: erros.append(f"{pg}: {pt - pares} span(s) .pt sem .en imediato")
    en_orfaos = len(re.findall(r'class="en"', txt)) - len(re.findall(r'<(?:span|tspan) class="pt">.*?</(?:span|tspan)><(?:span|tspan) class="en"', txt, re.S))
    if en_orfaos: erros.append(f"{pg}: {en_orfaos} span(s) .en sem .pt imediato")
    if re.search(r"github\.com[/:][\w.-]+/piloto-ia|/home/|~/workspace", txt, re.I): erros.append(f"{pg}: link para repo privado ou caminho local")
    for ctl in ('class="lang"', 'class="nav__toggle"', 'function setLang'):
        if ctl not in txt: erros.append(f"{pg}: falta {ctl} (idioma/menu)")
    # links e recursos internos
    for ref in s.hrefs + s.srcs:
        if re.match(r"(https?:|mailto:|data:|#$)", ref): continue
        base, _, frag = ref.partition("#")
        alvo = (RAIZ / base.lstrip("/") if base.startswith("/") else arq.parent / base) if base else arq
        if base.endswith("/") or alvo.is_dir(): alvo = alvo / "index.html"
        if not alvo.exists(): erros.append(f"{pg}: recurso/link inexistente {ref}")
        elif frag and alvo.suffix == ".html":
            ids = re.findall(r'id="([^"]+)"', alvo.read_text(encoding="utf-8"))
            if frag not in ids: erros.append(f"{pg}: âncora inexistente {ref}")
    for ref in s.hrefs:
        if ref.startswith("#") and len(ref) > 1 and ref[1:] not in s.ids: erros.append(f"{pg}: âncora local inexistente {ref}")
    # url de ícone/og e sem credenciais em URL
    if re.search(r"https?://[^/\s\"]*:[^@/\s\"]*@", txt): erros.append(f"{pg}: URL com credencial")

for f in ("sitemap.xml", "robots.txt", "assets/site.css"):
    if not (RAIZ / f).exists(): erros.append(f"falta {f}")
sitemap = RAIZ / "sitemap.xml"
for u in re.findall(r"<loc>https://jean8791.github.io/([^<]*)</loc>", sitemap.read_text(encoding="utf-8") if sitemap.exists() else ""):
    alvo = RAIZ / u / "index.html" if u.endswith("/") or u == "" else RAIZ / u
    if not alvo.exists(): erros.append(f"sitemap aponta para inexistente: {u}")

if erros:
    print("\n".join("✘ " + e for e in erros)); sys.exit(1)
print("✔ validação do site ok:", ", ".join(PAGINAS))

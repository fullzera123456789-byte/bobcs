#!/usr/bin/env python3
"""Converte uma imagem baixada em assets/teams/<slug>.webp (96x96, fundo transparente).
Uso: python3 -I tools/logo.py <imagem> "<Nome do time como no Liquipedia>" [...pares]"""
import sys, os, re
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def slug(n): return re.sub(r'[^a-z0-9]+', '-', n.lower()).strip('-')
args = sys.argv[1:]
for src, name in zip(args[::2], args[1::2]):
    im = Image.open(src).convert('RGBA')
    bb = im.getbbox()
    if bb: im = im.crop(bb)
    w, h = im.size; s = max(w, h)
    sq = Image.new('RGBA', (s, s), (0, 0, 0, 0)); sq.paste(im, ((s - w) // 2, (s - h) // 2))
    sq = sq.resize((96, 96), Image.LANCZOS)
    out = os.path.join(ROOT, 'assets', 'teams', slug(name) + '.webp')
    sq.save(out, 'WEBP', quality=90)
    print('ok', out)

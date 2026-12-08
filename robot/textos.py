"""Descripción técnica del MEF en texto legible: separa palabras pegadas, quita las MAYÚSCULAS, pone tildes y
abre un párrafo por componente o acción. El CUI sigue enlazado a la ficha original del MEF."""
import json, os, re

ACENTOS = json.load(open(os.path.join(os.path.dirname(__file__), 'acentos.json'), encoding='utf-8'))
MAY, MIN = 'A-ZÁÉÍÓÚÑÜ', 'a-záéíóúñü'
SIGLAS = [(r'\bi\.?\s?e\.?(?=\s)', 'I.E.'), (r'\bee\.?\s?ss\.?\b', 'establecimiento de salud'), (r'\bss\.?\s?hh\.?\b', 'servicios higiénicos'),
          (r'\bcc\.?\s?pp\.?\b', 'centro poblado'), (r'\bc\.\s?p\.', 'centro poblado'), (r'\bn\s?[°º]\s?', 'N.° ')]
SIGLA = set('I II III IV V VI VII VIII IX X XI XII PNP UGEL MINSA MINEDU SUNASS EPS JASS PTAR PVC HDPE CCTV IP SUM AIP CRE APAFA GPS TV SIS MT BT UBS IOARR MEF PIP SNIP'.split())
PARRAFO = r'(componente|acci[oó]n|actividad|alternativa|meta|obras provisionales|infraestructura|equipamiento|mobiliario|capacitaci[oó]n)'


def _acento(w):
    m = w.group(0)
    if re.search('[áéíóúü]', m): return m
    r = ACENTOS.get(m)
    if r: return r
    if len(m) > 4 and re.search(r'(c|s)ion(es)?$', m): return re.sub(r'ion(es)?$', lambda q: 'iones' if q.group(1) else 'ión', m)
    return m


def limpiar(t):
    if not t: return t
    t = re.sub(r'\s+', ' ', str(t)).strip()
    # palabras pegadas: "PROVISIONALESSe considera" → "PROVISIONALES. Se considera"
    t = re.sub(rf'([{MAY}]{{3,}})([{MAY}][{MIN}])', r'\1. \2', t)
    t = re.sub(r'(?<=\S)(COMPONENTE|Componente)\b', r'. \1', t)
    t = re.sub(rf'(\d\s?(M2|M3|ML|KM|m2|m3|ml|km))(?=[{MAY}{MIN}]{{3}})', r'\1. ', t)
    t = re.sub(rf'([{MIN}]{{2,}})([{MAY}][{MIN}]{{2,}})', r'\1. \2', t)
    letras = re.findall(rf'[{MAY}{MIN}]', t)
    if letras and sum(c.isupper() for c in letras) > 0.6 * len(letras):
        t = t.lower()
    else:
        t = re.sub(rf'\b[{MAY}]{{2,}}\b', lambda m: m.group(0) if m.group(0) in SIGLA else m.group(0).lower(), t)  # títulos en mayúsculas dentro del texto
    t = re.sub(r'[a-zñáéíóúü]+', _acento, t)
    t = re.sub(r' Y ', ' y ', t)
    for a, b in SIGLAS: t = re.sub(a, b, t)
    # un párrafo por componente / acción
    t = re.sub(rf'(?<!^)\s*\b{PARRAFO}\s+(\d+(\.\d+)?|[ivx]+)\b', lambda m: '\n' + m.group(0).strip(), t, flags=re.I)
    t = re.sub(r'\s*\n\s*', '\n', t)
    t = re.sub(r'\b(componente|acción)\s+(i{1,3}|iv|v|vi{0,3}|ix|x)\b', lambda m: m.group(1) + ' ' + m.group(2).upper(), t, flags=re.I)
    t = re.sub(r'(\.\s*){2,}', '. ', t).lstrip('. ')
    # mayúscula al inicio de cada oración y párrafo
    t = re.sub(r'(^|[.:]\s+|\n)([a-zñáéíóú])', lambda m: m.group(1) + m.group(2).upper(), t)
    t = re.sub(r'\s+([,.;:])', r'\1', t)
    return t.strip()


if __name__ == '__main__':
    import sys
    for x in sys.argv[1:]: print(limpiar(x), '\n---')

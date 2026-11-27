"""Apariencia: el CSS que se genera desde la sección «Apariencia» del CMS, su enlace en las páginas y sus defensas."""
import copy
import re
from pathlib import Path

import pytest

import sitio

RAIZ = Path(__file__).resolve().parents[2]
PLANTILLAS = RAIZ / "plantillas"
PAGINAS_HTML = ("index.html", "about.html", "proyectos/lawpocket.html", "proyectos/math-english-quest.html", "proyectos/series-de-taylor.html")

# El diseño original del blog: lo mismo que el estilo «segope» del CMS (la prueba equivalente del CMS tiene otra copia de estos valores).
ORIGINAL = {
    "--bg": "#0c0404", "--bg-elevated": "#160808", "--ink": "#ffffff", "--ink-soft": "#a39898", "--line": "#301010",
    "--line-strong": "#4a1c1c", "--accent": "#ef4444", "--accent-warm": "#dc2626",
}
AZUL = {
    "--bg": "#060b18", "--bg-elevated": "#0d1426", "--ink": "#ffffff", "--ink-soft": "#94a3b8", "--line": "#1b2744",
    "--line-strong": "#2a3a63", "--accent": "#3b82f6", "--accent-warm": "#2563eb",
    "--font-body": "Georgia, 'Times New Roman', Times, serif", "--font-mono": "'Courier New', Courier, monospace", "--radius": "10px",
}


def tema(vars_=None, tamano="110%", es_original=False):
    return {"preset": "azul-noche", "accent": None, "resolved": {"vars": dict(vars_ or AZUL), "root_font_size": tamano, "is_default": es_original}}


def con_tema(contenido, ajustes, datos):
    contenido = copy.deepcopy(contenido)
    contenido["tema"] = datos
    return sitio.renderizar(contenido, ajustes, PLANTILLAS)


# ------------------------------------------------------------------ sin personalizar, nada cambia
@pytest.mark.parametrize("datos", [None, {}, tema(es_original=True)])
def test_sin_apariencia_personalizada_el_blog_queda_igual(contenido, ajustes, paginas, datos):
    resultado, avisos = con_tema(contenido, ajustes, datos)
    assert resultado == paginas and avisos == []
    assert all("tema.css" not in html for html in resultado.values())


def test_un_contenido_viejo_sin_la_clave_tema_sigue_funcionando(contenido, ajustes, paginas):
    contenido.pop("tema", None)
    assert sitio.renderizar(contenido, ajustes, PLANTILLAS)[0] == paginas


# ------------------------------------------------------------------ con apariencia
def test_se_genera_el_css_con_las_variables_elegidas(contenido, ajustes):
    resultado, avisos = con_tema(contenido, ajustes, tema())
    css = resultado[sitio.ARCHIVO_TEMA]
    assert avisos == [] and css.startswith("/* Apariencia generada")
    for nombre, valor in AZUL.items():
        assert f"  {nombre}: {valor};" in css, nombre
    assert "html { font-size: 110%; }" in css
    assert ".cert-modal::backdrop { background: rgba(6, 11, 24, 0.9); }" in css            # el fondo del tema, no el rojo viejo
    assert ".skill-card:hover { box-shadow: 0 10px 24px rgba(59, 130, 246, 0.18); }" in css  # el acento del tema
    assert css.count("{") == css.count("}") and css.endswith("}\n")


def test_con_tamano_normal_no_se_escribe_la_regla_de_tamano(contenido, ajustes):
    css = con_tema(contenido, ajustes, tema(tamano="100%"))[0][sitio.ARCHIVO_TEMA]
    assert "font-size" not in css


def test_cada_pagina_enlaza_el_tema_justo_despues_de_su_css(contenido, ajustes):
    resultado, _ = con_tema(contenido, ajustes, tema())
    for ruta in PAGINAS_HTML:
        html = resultado[ruta]
        prefijo = "../" if ruta.startswith("proyectos/") else ""
        propio = re.search(r'<link rel="stylesheet" href="%sCSS/(?!tema)[a-z]+\.css">' % re.escape(prefijo), html)
        enlace = f'<link rel="stylesheet" href="{prefijo}CSS/tema.css">'
        assert html.count(enlace) == 1 and propio and propio.end() < html.index(enlace) < html.index("</head>"), ruta


def test_la_apariencia_solo_agrega_ese_enlace_a_las_paginas(contenido, ajustes, paginas):
    resultado, _ = con_tema(contenido, ajustes, tema())
    for ruta in PAGINAS_HTML:
        prefijo = "../" if ruta.startswith("proyectos/") else ""
        assert resultado[ruta].replace(f'  <link rel="stylesheet" href="{prefijo}CSS/tema.css">\n', "") == paginas[ruta], ruta


def test_se_ignoran_variables_desconocidas_de_una_api_mas_nueva(contenido, ajustes):
    datos = tema()
    datos["resolved"]["vars"]["--algo-nuevo"] = "123"
    css = con_tema(contenido, ajustes, datos)[0][sitio.ARCHIVO_TEMA]
    assert "--algo-nuevo" not in css


# ------------------------------------------------------------------ defensa: lo que viene de la API se revisa otra vez
MALOS = [
    ("--accent", "red"), ("--accent", "#fff"), ("--bg", "url(http://malo.com/x.png)"), ("--ink", "#ffffff; } body { display: none"),
    ("--font-body", "Arial; } body { display: none; } a {"), ("--font-body", "Arial, url(x)"), ("--font-mono", "x" * 300),
    ("--radius", "3px; color: red"), ("--radius", "javascript:1"), ("--radius", "calc(1px + 1px)"),
]


@pytest.mark.parametrize("nombre,valor", MALOS)
def test_un_valor_peligroso_no_llega_al_css(contenido, ajustes, paginas, nombre, valor):
    datos = tema()
    datos["resolved"]["vars"][nombre] = valor
    resultado, avisos = con_tema(contenido, ajustes, datos)
    assert resultado == paginas                                                 # no se aplica nada: el blog queda como estaba
    assert len(avisos) == 1 and "conserva su diseño original" in avisos[0] and nombre in avisos[0]


@pytest.mark.parametrize("tamano", ["1e9%", "100", "200%; x", "calc(1%)", "9999%"])
def test_un_tamano_de_letra_peligroso_no_llega_al_css(contenido, ajustes, paginas, tamano):
    resultado, avisos = con_tema(contenido, ajustes, tema(tamano=tamano))
    assert resultado == paginas and "root_font_size" in avisos[0]


def test_si_falta_una_variable_no_se_aplica_nada(contenido, ajustes, paginas):
    datos = tema()
    del datos["resolved"]["vars"]["--accent-warm"]
    resultado, avisos = con_tema(contenido, ajustes, datos)
    assert resultado == paginas and "--accent-warm" in avisos[0]


# ------------------------------------------------------------------ contrato con los CSS reales del blog
def _raiz_de(css: str) -> dict:
    bloque = re.search(r":root\s*{([^}]*)}", css).group(1)
    return dict(re.findall(r"(--[a-z-]+)\s*:\s*([^;]+);", bloque))


@pytest.mark.parametrize("archivo", ["index.css", "about.css", "proyecto.css"])
def test_el_tema_original_es_exactamente_lo_que_ya_tiene_cada_css_del_blog(archivo):
    declaradas = _raiz_de((RAIZ / "CSS" / archivo).read_text(encoding="utf-8"))
    for nombre, valor in ORIGINAL.items():
        assert declaradas[nombre].strip() == valor, f"{archivo}: {nombre}"
    assert declaradas["--radius"].strip() == "3px"
    assert declaradas["--font-body"].strip().startswith("'Segoe UI'") and declaradas["--font-mono"].strip().startswith("'Courier New'")


def test_las_dos_reglas_con_colores_a_mano_siguen_siendo_las_que_se_corrigen():
    """Si agregas otro color escrito a mano a los CSS (rgba de rojo/negro), el tema no lo seguiría: esta prueba avisa."""
    rojo_negro = re.compile(r"rgba\((12, ?4, ?4|239, ?68, ?68)[^)]*\)")
    for archivo in ["index.css", "about.css", "proyecto.css"]:
        for linea in (RAIZ / "CSS" / archivo).read_text(encoding="utf-8").splitlines():
            if rojo_negro.search(linea):
                assert ".cert-modal::backdrop" in linea or ".skill-card:hover" in linea, f"{archivo}: {linea.strip()[:90]}"

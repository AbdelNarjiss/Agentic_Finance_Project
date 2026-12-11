"""Habillage « salle de marché » : couleurs, CSS et composants HTML.

Les fonctions de composants ne dépendent pas de Streamlit (testables) ; elles
reçoivent des valeurs déjà calculées et ne font aucun calcul métier.
"""

from html import escape

from src.agents.faits import RATIOS, formater, noms

FOND, CARTE, BORD = "#0a0e14", "#111823", "#1b2531"
TEXTE, MUET = "#d6e1ea", "#7e92a4"
AMBRE, VERT, ROUGE, VIOLET = "#f5a524", "#3ddc97", "#ff6b6b", "#a78bfa"

# une hausse est-elle favorable ? None = on ne juge pas (ambre) : un gearing ou un BFR
# plus haut n'est pas « bon » ou « mauvais » en soi
HAUSSE_FAVORABLE = {
    "croissance_pnb": True, "croissance_ca": True, "roe": True, "roa": True,
    "marge_ebitda": True, "marge_nette": True,
    "credits_sur_depots": None, "cout_du_risque_sur_creances": None,
    "gearing": None, "bfr_jours_ca": None,
}

CSS = f"""
html, body, [data-testid="stAppViewContainer"], .stApp {{ background: {FOND}; color: {TEXTE}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"] {{ background: {CARTE}; border-right: 1px solid {BORD}; }}
h1, h2, h3 {{ letter-spacing: .02em; color: {TEXTE}; }}
div[data-testid="stHeading"] h1, h1 {{ font-size: 1.9rem !important; line-height: 1.2; }}
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}
.mono {{ font-family: "Cascadia Mono", Consolas, "Courier New", monospace; }}
.bandeau {{ overflow: hidden; white-space: nowrap; border-bottom: 1px solid {BORD};
  padding: 6px 0 8px; margin-bottom: 14px; color: {MUET}; font-size: .8rem; }}
.bandeau .piste {{ display: inline-block; padding-left: 100%; animation: defile 38s linear infinite; }}
.bandeau .piste span {{ margin-right: 2.2rem; }}
@keyframes defile {{ to {{ transform: translateX(-100%); }} }}
.direct {{ color: {AMBRE}; margin-right: 2.2rem; }}
.carte {{ background: {CARTE}; border: 1px solid {BORD}; border-radius: 10px; padding: 12px 14px;
  margin-bottom: 10px; }}
.carte .libelle {{ color: {MUET}; font-size: .78rem; }}
.carte .valeur {{ font-size: 1.55rem; line-height: 1.25; color: {AMBRE}; }}
.carte .variation {{ font-size: .8rem; }}
.carte .pied {{ color: {MUET}; font-size: .72rem; margin-top: 2px; }}
.barre {{ display: flex; align-items: center; gap: 8px; margin: 5px 0; font-size: .82rem; }}
.barre .nom {{ width: 92px; flex: none; overflow: hidden; text-overflow: ellipsis; }}
.barre .rail {{ flex: 1; height: 9px; background: {BORD}; border-radius: 3px; }}
.barre .rail span {{ display: block; height: 9px; border-radius: 3px; }}
.marque {{ color: {AMBRE}; letter-spacing: .12em; font-size: .95rem; margin-bottom: 10px; }}
div.st-key-panneau_note {{ background: #f6f5f1; color: #1a1a1a; border-radius: 10px; padding: 18px 22px; }}
div.st-key-panneau_note * {{ color: #1a1a1a; }}
div.st-key-panneau_note a {{ color: #7a4a00; }}
"""


def injecter() -> None:
    import streamlit as st

    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def sens(ratio: str, avant: float, apres: float) -> tuple[str, str]:
    """(flèche, couleur) d'une variation ; ambre quand une hausse n'a pas de sens favorable."""
    if formater(avant, ratio) == formater(apres, ratio):
        return "■", MUET
    fleche = "▲" if apres > avant else "▼"
    favorable = HAUSSE_FAVORABLE.get(ratio)
    if favorable is None:
        return fleche, AMBRE
    return fleche, VERT if (apres > avant) == favorable else ROUGE


def _valeurs(lignes: list[dict], ratio: str) -> dict[tuple[str, int], float]:
    return {(l["societe"], int(l["exercice"])): float(l["valeur"]) for l in lignes
            if l["ratio"] == ratio and l["valeur"] not in ("", None)}


def bandeau(lignes: list[dict], societes: list[str], exercice: int,
            avec_precedent: bool = True, ratio: str = "roe") -> str:
    """Bandeau défilant : une valeur de ratio par société, avec sa flèche."""
    valeurs = _valeurs(lignes, ratio)
    elements = ['<span class="direct">● ANALYSE</span>']
    for societe in societes:
        if (societe, exercice) not in valeurs:
            continue
        actuel = valeurs[societe, exercice]
        fleche, couleur = "", MUET
        if avec_precedent and (societe, exercice - 1) in valeurs:
            symbole, couleur = sens(ratio, valeurs[societe, exercice - 1], actuel)
            fleche = f' <span style="color:{couleur}">{symbole}</span>'
        elements.append(f'<span class="mono">{escape(noms(societe)[0])} '
                        f'{escape(RATIOS[ratio][0])} <b style="color:{TEXTE};font-weight:500">'
                        f'{formater(actuel, ratio)}</b>{fleche}</span>')
    piste = "".join(elements)
    return f'<div class="bandeau"><div class="piste">{piste}{piste}</div></div>'


def carte(libelle: str, valeur: str, variation: str = "", couleur: str = MUET,
          pied: str = "", couleur_valeur: str = AMBRE) -> str:
    """Carte de chiffre : libellé, grande valeur, variation colorée, pied de source."""
    return (f'<div class="carte"><div class="libelle">{escape(libelle)}</div>'
            f'<div class="valeur mono" style="color:{couleur_valeur}">{escape(valeur)}</div>'
            + (f'<div class="variation mono" style="color:{couleur}">{variation}</div>'
               if variation else "")
            + (f'<div class="pied">{pied}</div>' if pied else "") + "</div>")


def classement(lignes: list[dict], societes: list[str], exercice: int, ratio: str) -> str:
    """Barres horizontales d'un ratio, de la valeur la plus haute à la plus basse."""
    valeurs = {s: v for (s, a), v in _valeurs(lignes, ratio).items()
               if a == exercice and s in societes}
    if not valeurs:
        return ""
    plus_grand = max(abs(v) for v in valeurs.values()) or 1
    teintes = ["#f5a524", "#8a6a2a", "#5c4a24"]
    barres = []
    for rang, societe in enumerate(sorted(valeurs, key=valeurs.get, reverse=True)):
        largeur = max(2.0, abs(valeurs[societe]) / plus_grand * 100)
        barres.append(
            f'<div class="barre"><span class="nom">{escape(noms(societe)[0])}</span>'
            f'<span class="rail"><span style="width:{largeur:.0f}%;'
            f'background:{teintes[min(rang, 2)]}"></span></span>'
            f'<span class="mono">{formater(valeurs[societe], ratio)}</span></div>')
    return (f'<div class="carte"><div class="libelle">{escape(RATIOS[ratio][0])} · {exercice}'
            f'</div>{"".join(barres)}</div>')

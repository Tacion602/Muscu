"""Tests de l'application v2 (v2/), dans un vrai Chromium pilote par
Playwright, servie par un serveur local sur le vrai v2/data/programme.json.

Memes regles que tests/test_app.py : un test par decision arretee avec
l'utilisateur ou par defaut rencontre, des saisies reelles (fill, press,
click), echec sur toute exception JavaScript non rattrapee. Les tests ne
supposent aucun nom d'exercice.

Lancement : pytest tests/test_v2.py
Prealable : python -m playwright install chromium (ou PLAYWRIGHT_BROWSERS_PATH
vers un Chromium deja installe).
"""

import functools
import http.server
import json
import threading
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent


class ServeurMuet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def adresse():
    gestionnaire = functools.partial(ServeurMuet, directory=str(RACINE))
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), gestionnaire)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:" + str(serveur.server_address[1]) + "/v2/index.html"
    serveur.shutdown()


@pytest.fixture
def page(navigateur, adresse):
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    # Page d'envoi animee : cadence reduite, sauf dans son propre test.
    onglet.evaluate("Object.assign(DUREES_ENVOI, { minimum: 0, rebond: 0, tenue: 0 })")
    # Attente du RIR avant l'ecran de repos : immediate dans les tests,
    # sauf dans son propre test.
    onglet.evaluate("ATTENTE_RIR.ms = 0")
    ouvrir_sport(onglet)
    # Temoin structurel : six jours dans l'ordre de la semaine plus le bonus.
    codes = onglet.eval_on_selector_all("#ecran-sport .carte-jour .code", "c => c.map(x => x.textContent.trim())")
    assert codes == ["J1", "J2", "J3", "J4", "J5", "J6", "Bonus"], "accueil incomplet : " + str(codes)
    yield onglet
    contexte.close()
    assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


def passer_intro(page):
    """Intro neon a chaque lancement depuis le 5 novembre 2026."""
    page.locator("#intro-entrer").click()
    page.wait_for_selector("#intro", state="hidden")


def ouvrir_sport(page):
    """L'accueil est la racine depuis le 4 novembre 2026 : Sport par l'onglet."""
    page.wait_for_selector("#accueil-programme")
    if page.locator("#intro").is_visible():
        passer_intro(page)
    page.locator('.onglet[data-onglet="sport"]').click()
    page.wait_for_selector("#ecran-sport .carte-jour")


def ouvrir_jour(page, code, forme=None):
    """`code` est le code du classeur (J1 = Push, J5 = Haut max)."""
    page.locator('#ecran-sport .carte-jour[data-jour="%s"]' % code).click()
    bouton = page.locator("#demarrage-commencer")
    if bouton.is_visible():
        if forme:
            page.locator('[data-forme="%d"]' % forme).click()
        bouton.click()
    page.wait_for_selector("#ecran-seance.actif")


def saisir_serie_courante(page, charge, reps):
    courante = page.locator("#series .serie.courante")
    courante.locator("input.charge").fill(str(charge))
    courante.locator("input.reps").fill(str(reps))
    courante.locator("input.reps").press("Enter")


def fermer_repos(page):
    page.evaluate("arreterMinuterie()")


def terminer_seance(page, charge=40, reps=8):
    """Valide toutes les series de tous les exercices puis enregistre."""
    for _ in range(40):
        if page.locator("#series .serie.courante").count() == 0:
            break
        saisir_serie_courante(page, charge, reps)
        fermer_repos(page)
    page.locator("#exo-terminer").click()
    page.wait_for_selector("#ecran-fin.actif")
    page.locator("#fin-enregistrer").click()
    page.wait_for_selector("#ecran-historique.actif")


# ------------------------------------------------------------ navigation


def test_les_repetitions_valident_la_serie_et_lancent_le_repos(page):
    """Regle de la v1 conservee : ce sont les repetitions confirmees qui
    valident, et le repos part aussitot."""
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    assert page.locator("#series .serie.faite").count() == 1
    assert page.evaluate("minuterie !== null")


def test_le_chrono_de_la_fiche_lance_un_repos_sans_valider(page):
    """Remarque du 5 novembre 2026 : un repos doit pouvoir partir de
    n'importe quel exercice (unilateral, echauffement), sans serie validee."""
    ouvrir_jour(page, "J3")
    page.locator("#exo-suivant").click()
    page.locator("#chrono-exo").click()
    assert page.evaluate("minuterie !== null")
    assert page.locator("#series .serie.faite").count() == 0
    page.wait_for_selector("#minuterie-plein:not([hidden])")


def test_l_intro_s_ouvre_au_lancement_et_mene_a_l_accueil(navigateur, adresse):
    """Demande du 5 novembre 2026 : intro avant l'Accueil, un cadran central
    pour entrer, qui annonce la prochaine seance."""
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme", state="attached")
    assert onglet.locator("#intro").is_visible()
    assert onglet.locator("#intro-jour").inner_text().strip().startswith("J")
    passer_intro(onglet)
    onglet.locator("#accueil-programme").click()
    onglet.wait_for_selector("#ecran-sport .carte-jour")
    contexte.close()
    assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


def test_reglages_signalent_que_firefox_ne_vibre_pas(navigateur, adresse):
    """Constat du 6 novembre 2026 : sous Firefox la vibration ne part jamais,
    Reglages le dit ; sous Chrome, rien."""
    for agent, attendu in (("Mozilla/5.0 (Android 15; Mobile; rv:144.0) Gecko/144.0 Firefox/144.0", 1), (None, 0)):
        options = {"viewport": {"width": 390, "height": 844}}
        if agent:
            options["user_agent"] = agent
        contexte = navigateur.new_context(**options)
        onglet = contexte.new_page()
        erreurs = []
        onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
        onglet.goto(adresse)
        passer_intro(onglet)
        onglet.locator('.onglet[data-onglet="reglages"]').click()
        onglet.wait_for_selector("#reglages-corps .bascule")
        assert onglet.locator("#r-sans-vibration").count() == attendu, agent
        contexte.close()
        assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


def test_l_envoi_passe_par_une_page_dediee_animee(page):
    """Demande du 5 novembre 2026 : page d'envoi a part, animation de la v1
    (rond pendant l'envoi, puis pilule avec son etat), avant la fiche."""
    page.evaluate("Object.assign(DUREES_ENVOI, { minimum: 600, rebond: 200, tenue: 600 })")
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    fermer_repos(page)
    page.locator("#exo-suivant").click()
    while page.locator("#exo-terminer").count() == 0:
        page.locator("#exo-suivant").click()
    page.locator("#exo-terminer").click()
    page.wait_for_selector("#ecran-fin.actif")
    page.locator("#fin-enregistrer").click()
    page.wait_for_selector("#envoi-plein:not([hidden]) #envoi-bouton.envoi")
    page.wait_for_selector("#envoi-bouton.envoye")
    assert page.locator("#envoi-texte").inner_text() in ("Envoyé", "En attente", "Enregistré")
    page.wait_for_selector("#ecran-historique.actif")
    assert page.locator("#envoi-plein").is_hidden()


def test_le_repos_persiste_hors_de_la_fiche_et_au_relancement(page):
    """Remarque du 5 novembre 2026 : chrono persistant, et plein ecran
    garde jusqu'a la fin (plus de masquage a 10 s)."""
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    page.wait_for_selector("#minuterie-plein:not([hidden])")
    page.evaluate("minuterie.fin = Date.now() + 5000; battre()")
    assert page.locator("#minuterie-plein").is_visible()
    page.locator("#minuterie-fermer").click()
    page.locator("#ecran-seance .barre [data-retour]").click()
    page.wait_for_selector("#repos-flottant:not([hidden])")
    page.evaluate("minuterie.fin = Date.now() + 60000; sauverRepos()")
    page.reload()
    passer_intro(page)
    page.wait_for_selector("#repos-flottant:not([hidden])")
    page.locator("#repos-flottant").click()
    page.wait_for_selector("#ecran-seance.actif")
    assert page.evaluate("minuterie !== null")
    assert page.locator("#repos-flottant").is_hidden()


def test_la_derniere_serie_passe_a_l_exercice_suivant(page):
    ouvrir_jour(page, "J1")
    n = page.locator("#series .serie").count()
    for _ in range(n):
        saisir_serie_courante(page, 40, 8)
        fermer_repos(page)
    assert page.evaluate("indexExo") == 1


def test_quitter_une_seance_la_garde_en_cours(page):
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    fermer_repos(page)
    page.locator("#ecran-seance [data-retour]").click()
    page.wait_for_selector("#ecran-sport.actif")
    assert page.locator(".carte-jour.encours").count() == 1
    page.locator('.carte-jour[data-jour="J1"]').click()
    page.wait_for_selector("#ecran-seance.actif")
    assert page.locator("#series .serie.faite").count() == 1


def test_l_abandon_depuis_la_fiche_ramene_a_sport(page):
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    page.wait_for_timeout(300)
    page.locator("#minuterie-fermer").click()
    page.wait_for_timeout(300)
    page.locator("#seance-abandonner").click()
    page.locator("[data-ok]").click()
    page.wait_for_selector("#ecran-sport.actif")
    assert not page.locator("#ecran-seance").evaluate("e => e.classList.contains('actif')")
    assert page.locator("#onglets").is_visible()
    assert page.evaluate("Object.values(lireSeancesEnCours()).filter((s) => s && !s.fin).length") == 0


def test_le_retour_android_remonte_d_un_ecran(page):
    page.locator('.onglet[data-onglet="suivi"]').click()
    page.locator('.tuile[data-ecran="calendrier"]').click()
    page.wait_for_selector("#ecran-calendrier.actif")
    page.go_back()
    page.wait_for_selector("#ecran-suivi.actif")
    assert page.evaluate("ecranActif()") == "suivi"


# ------------------------------------------------------------ progression


def test_l_objectif_monte_la_charge_apres_une_seance_en_haut_de_fourchette(page):
    """Double progression : toutes les series a reps_max au RIR cible, la
    charge suggere un pas de plus a la seance suivante."""
    reps_max = page.evaluate("programme.jours.find(j => j.code === 'J1').exercices[0].reps_max")
    ouvrir_jour(page, "J1")
    terminer_seance(page, 40, reps_max)
    page.locator("#ecran-historique [data-retour]").click()
    ouvrir_jour(page, "J1")
    texte = page.locator(".objectif .val").inner_text()
    assert texte.startswith("42,5"), texte
    assert page.locator(".objectif").get_attribute("class").find("monte") >= 0


def test_l_objectif_garde_la_charge_quand_la_fourchette_n_est_pas_atteinte(page):
    reps_max = page.evaluate("programme.jours.find(j => j.code === 'J1').exercices[0].reps_max")
    ouvrir_jour(page, "J1")
    terminer_seance(page, 40, reps_max - 1)
    page.locator("#ecran-historique [data-retour]").click()
    ouvrir_jour(page, "J1")
    assert page.locator(".objectif .val").inner_text().startswith("40")


def test_l_objectif_se_calcule_serie_par_serie_sur_les_deux_dernieres(page):
    """Regle du 6 novembre 2026 : montee jugee sur les deux dernieres
    series, charge proposee serie par serie (pyramide 45, 55, 55)."""
    fiche = "{nom: 'Extension jambes unilatéral', series: 3, reps_min: 10, reps_max: 12, rir: [2, 1, 1]}"
    monte = page.evaluate("objectifExercice(" + fiche + ", {series: [{charge: 45, reps: 11, rir: 2}, {charge: 55, reps: 12, rir: 1}, {charge: 55, reps: 12, rir: 1}]})")
    # Pas de 5 kg au-dela de 7,5 % de 55 kg : 2,5 kg (8 novembre 2026).
    assert monte["monte"] and monte["charges"] == [47.5, 57.5, 57.5], monte
    reste = page.evaluate("objectifExercice(" + fiche + ", {series: [{charge: 45, reps: 12, rir: 2}, {charge: 55, reps: 12, rir: 1}, {charge: 55, reps: 11, rir: 1}]})")
    assert not reste["monte"] and reste["charges"] == [45, 55, 55], reste


def test_la_progression_suit_le_pas_relatif_et_le_rir_saisi(page):
    """8 novembre 2026 : pas reduit a 2,5 kg puis montee stricte sur les
    charges legeres ; un RIR pose d'office ne bloque pas la montee ; le 1RM
    estime compte le RIR saisi."""
    leger = "{nom: 'LEG CURL ALLONGE', series: 3, reps_min: 8, reps_max: 12, rir: [2, 1, 1]}"
    # 25 kg : 2,5 kg = 10 % > 7,5 % -> toutes les series au max exigees.
    pas_toutes = page.evaluate("objectifExercice(" + leger + ", {series: [{charge: 25, reps: 11}, {charge: 25, reps: 12}, {charge: 25, reps: 12}]})")
    assert not pas_toutes["monte"], pas_toutes
    toutes = page.evaluate("objectifExercice(" + leger + ", {series: [{charge: 25, reps: 12}, {charge: 25, reps: 12}, {charge: 25, reps: 12}]})")
    assert toutes["monte"] and toutes["charges"] == [27.5, 27.5, 27.5], toutes
    # RIR 3 pose d'office (rirAuto) : ignore ; saisi a 3 au-dessus de la cible : bloque.
    fiche = "{nom: 'Developpe incline banc', series: 2, reps_min: 6, reps_max: 8, rir: [1, 1]}"
    auto = page.evaluate("objectifExercice(" + fiche + ", {series: [{charge: 50, reps: 8, rir: 3, rirAuto: true}, {charge: 50, reps: 8, rir: 3, rirAuto: true}]})")
    saisi = page.evaluate("objectifExercice(" + fiche + ", {series: [{charge: 50, reps: 8, rir: 3}, {charge: 50, reps: 8, rir: 3}]})")
    assert auto["monte"] and not saisi["monte"], (auto, saisi)
    assert page.evaluate("e1rmEffort({charge: 60, reps: 8, rir: 2}) > e1rmEffort({charge: 60, reps: 8, rir: 0})")
    assert page.evaluate("e1rmEffort({charge: 60, reps: 8, rir: 2, rirAuto: true}) === e1rm(60, 8)")


def test_la_reference_de_progression_reste_sur_le_meme_jour(page):
    """8 novembre 2026 : un exercice de plusieurs jours se compare a sa
    derniere fois sur le meme jour."""
    nom = page.evaluate("""(() => { const c = {}; programme.jours.forEach(j => (j.exercices || []).forEach(e => { c[e.nom] = (c[e.nom] || []).concat(j.code); }));
        return Object.keys(c).find(n => c[n].length > 1); })()""")
    jours = page.evaluate("(n) => programme.jours.filter(j => (j.exercices || []).some(e => e.nom === n)).map(j => j.code)", nom)
    page.evaluate("""([n, a, b]) => { const s = (id, jour, date, charge) => ({ id, jour, type: 'muscu', debut: date + 'T10:00:00', fin: date + 'T11:00:00',
          exercices: [{ nom: n, series: [{ charge, reps: 8, faite: true }] }] });
        localStorage.setItem('muscu2.bloc', JSON.stringify({ programme: 'A', debut: '2026-10-01T00:00:00' }));
        localStorage.setItem('muscu2.historique', JSON.stringify([s('A', a, '2026-11-01', 50), s('B', b, '2026-11-03', 60)])); }""", [nom, jours[0], jours[1]])
    page.reload()
    page.wait_for_selector("#accueil-programme", state="attached")
    assert page.evaluate("([n, j]) => referenceProgression(n, { id: 'X', jour: j }).series[0].charge", [nom, jours[0]]) == 50
    assert page.evaluate("([n, j]) => referenceProgression(n, { id: 'X', jour: j }).series[0].charge", [nom, jours[1]]) == 60


def test_le_e1rm_ne_compte_pas_une_hausse_de_charge_comme_un_recul(page):
    """40 x 8 puis 42,5 x 6 : le tonnage baisse (320 -> 255) mais le 1RM
    estime est stable. Demande de l'utilisateur le 4 novembre 2026."""
    resultat = page.evaluate("""() => comparerSeries({charge: 42.5, reps: 6, rir: 1}, {charge: 40, reps: 8, rir: 1}, {reps_min: 6, reps_max: 8})""")
    assert resultat["sens"] == "stable", resultat


def test_une_serie_longue_se_juge_par_la_fourchette(page):
    resultat = page.evaluate("""() => comparerSeries({charge: 12, reps: 15}, {charge: 10, reps: 18}, {reps_min: 15, reps_max: 20})""")
    assert resultat["sens"] == "hausse", resultat


def test_une_charge_aberrante_demande_confirmation(page):
    ouvrir_jour(page, "J1")
    terminer_seance(page, 25, 8)
    page.locator("#ecran-historique [data-retour]").click()
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 55, 8)
    assert page.locator(".voile .feuille").is_visible()
    assert page.locator("#series .serie.faite").count() == 0
    page.locator("[data-ok]").click()
    page.wait_for_timeout(300)
    assert page.locator("#series .serie.faite").count() == 1


def test_l_alerte_de_charge_part_de_la_serie_la_plus_lourde(page):
    # Remarque du 6 novembre 2026 : 45 puis 55, 55 la derniere fois, 60 kg
    # suggeres, 65 kg signales « contre 45 kg ».
    derniere = "{series: [{charge: 45, reps: 12}, {charge: 55, reps: 12}, {charge: 55, reps: 12}]}"
    assert page.evaluate("chargeAberrante(65, " + derniere + ")") is False
    assert page.evaluate("chargeAberrante(80, " + derniere + ")") is True
    assert page.evaluate("chargeAberrante(30, " + derniere + ")") is True


def test_une_charge_inhabituelle_confirmee_sans_repetitions_n_est_pas_validee(page):
    """6 novembre 2026 : extension jambes, serie 1 arrivee au classeur a
    65 kg sans repetitions apres une confirmation de charge inhabituelle.
    Les repetitions sont reverifiees au moment de confirmer."""
    ouvrir_jour(page, "J1")
    terminer_seance(page, 25, 8)
    page.locator("#ecran-historique [data-retour]").click()
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 55, 8)
    assert page.locator(".voile .feuille").is_visible()
    page.locator("#series .serie.courante input.reps").fill("")
    page.locator("[data-ok]").click()
    page.wait_for_timeout(300)
    assert page.locator("#series .serie.faite").count() == 0
    assert page.evaluate("seance.exercices[0].series.every(s => !s.faite || s.reps != null)")


def test_une_douleur_trop_courte_est_refusee(page):
    ouvrir_jour(page, "J1")
    page.locator("#douleur-exo").click()
    page.locator(".feuille [data-champ]").fill("#")
    page.locator(".feuille [data-ok]").click()
    page.wait_for_timeout(300)
    assert page.evaluate("(seance.douleurs || []).length") == 0
    page.locator("#douleur-exo").click()
    page.locator(".feuille [data-champ]").fill("avant de l'epaule en haut")
    page.locator(".feuille [data-ok]").click()
    page.wait_for_timeout(300)
    assert page.evaluate("(seance.douleurs || []).length") == 1
    # Confirmation en vert (8 novembre 2026).
    assert "Note enregistr" in page.locator("#toast").inner_text()
    assert "succes" in page.locator("#toast").get_attribute("class")


def test_une_douleur_de_seance_ne_part_pas_deux_fois(page):
    """8 novembre 2026 : la douleur partait avec la seance et une seconde fois
    par l'action douleurs de la synchronisation."""
    page.evaluate("""() => {
        localStorage.setItem('muscu2.douleurs', JSON.stringify([
          { exercice: 'Developpe machine', texte: 'manque de force', date: '2026-11-08T12:00:00Z', seance: 'S1', jour: 'J1', envoyee: false },
          { exercice: 'Dips buste penche', texte: 'coude gauche', date: '2026-11-08T12:00:00Z', seance: null, jour: 'J1', envoyee: false }]));
        reglages.pont = 'https://exemple.invalid/exec';
        window.envois = [];
        envoyer = async (corps) => { window.envois.push(corps); return { ok: true }; };
    }""")
    page.evaluate("synchroniser().catch(() => {})")
    page.wait_for_timeout(300)
    envois = page.evaluate("window.envois.filter(e => e.action === 'douleurs')")
    assert len(envois) == 1 and [d["exercice"] for d in envois[0]["douleurs"]] == ["Dips buste penche"], envois
    assert page.evaluate("JSON.parse(localStorage.getItem('muscu2.douleurs')).every(d => d.envoyee)")


def test_la_navigation_d_exercice_reste_sous_le_pouce(page):
    """6 novembre 2026 : Suivant colle au bas de l'ecran sur une longue fiche."""
    ouvrir_jour(page, "J1")
    suivant = page.locator("#exo-suivant")
    hauteur = page.evaluate("window.innerHeight")
    boite = suivant.bounding_box()
    assert boite["height"] >= 48
    assert boite["y"] + boite["height"] <= hauteur
    assert boite["y"] > hauteur - 140, boite


def test_le_developpe_epaules_machine_garde_l_historique_halteres(page):
    """8 novembre 2026 : simple changement de nom, l'historique suit."""
    page.evaluate("""() => { const h = JSON.parse(localStorage.getItem('muscu2.historique') || '[]');
        h.push({ id: 'EP', jour: 'J1', type: 'muscu', debut: '2026-11-08T10:00:00', fin: '2026-11-08T11:00:00',
          exercices: [{ nom: 'Developpe epaules halteres', series: [{ charge: 40, reps: 12, rir: 1, faite: true }] }] });
        localStorage.setItem('muscu2.historique', JSON.stringify(h)); }""")
    page.reload()
    page.wait_for_selector("#accueil-programme", state="attached")
    assert page.evaluate("derniereFois('Developpe epaules machine').series[0].charge") == 40


def test_rappel_date_et_etat_du_pont(page):
    """9 novembre 2026 : rappel de l'elevation laterale a partir du
    4 decembre jusqu'a « C'est note » ; Reglages signale un pont ancien et
    une sauvegarde hebdomadaire absente."""
    assert page.evaluate("rappelDuJour(new Date('2026-12-03T12:00:00Z'))") is None
    assert page.evaluate("rappelDuJour(new Date('2026-12-05T12:00:00Z')).cle") == "elevation-laterale-2026-12"
    page.evaluate("marquerRappelVu('elevation-laterale-2026-12')")
    assert page.evaluate("rappelDuJour(new Date('2026-12-05T12:00:00Z'))") is None
    ancien = page.evaluate("etatPont({ classeur: 'Muscu v2', version: 'v2-2026-11-04', sauvegarde: false })")
    assert "redéployer" in ancien and "non installée" in ancien, ancien
    neuf = page.evaluate("etatPont({ classeur: 'Muscu v2', version: 'v2-2026-11-09b', sauvegarde: true })")
    assert "redéployer" not in neuf and "active" in neuf, neuf


def test_une_seance_de_deload_n_entre_pas_dans_les_comparaisons(page):
    ouvrir_jour(page, "J1")
    terminer_seance(page, 40, 8)
    page.locator("#ecran-historique [data-retour]").click()
    page.locator('.carte-jour[data-jour="J1"]').click()
    page.locator("#demarrage-deload").check()
    page.locator("#demarrage-commencer").click()
    page.wait_for_selector("#ecran-seance.actif")
    terminer_seance(page, 28, 8)
    nom = page.evaluate("programme.jours.find(j => j.code === 'J1').exercices[0].nom")
    derniere = page.evaluate("(nom) => derniereFois(nom).series[0].charge", nom)
    assert derniere == 40


def test_le_recul_double_est_signale(page):
    nom = page.evaluate("programme.jours.find(j => j.code === 'J1').exercices[0].nom")
    for charge in (40, 37.5, 35):
        ouvrir_jour(page, "J1")
        terminer_seance(page, charge, 8)
        page.locator("#ecran-historique [data-retour]").click()
    assert page.evaluate("(nom) => reculDouble(nom, ficheDuProgramme(nom)) !== null", nom)
    page.locator('.carte-jour[data-jour="J1"]').click()
    assert page.locator("#demarrage-corps .alerte.baisse").count() >= 1


# ------------------------------------------------------------ exercice


def test_le_rir_cible_est_propose_et_un_appui_le_corrige(page):
    ouvrir_jour(page, "J1")
    courante = page.locator("#series .serie.courante")
    assert courante.locator(".rir button.cible").count() == 1
    courante.locator(".rir button").nth(0).click()
    assert courante.locator(".rir button.choisi").inner_text() == "0"


def test_le_repos_attend_le_rir_avant_le_plein_ecran(page):
    """19 novembre 2026 : l'ecran de repos attend le RIR, mais le temps
    de repos compte depuis la fin de la serie."""
    page.evaluate("ATTENTE_RIR.ms = 60000")
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    assert page.locator("#series .serie.faite").count() == 1
    assert page.evaluate("minuterie === null")
    assert page.locator("#series .serie.rir-attendu").count() == 1
    page.locator("#series .serie.rir-attendu .rir button").nth(1).click()
    assert page.evaluate("minuterie !== null")
    assert page.evaluate("Date.now() - minuterie.debut < 5000")


def test_toucher_le_rir_cible_apres_la_serie_le_confirme(page):
    """22 decembre 2026 : le RIR pose d'office a la cible etait efface par
    l'appui qui le confirmait, 18 series sans RIR du 26 novembre au
    9 decembre."""
    page.evaluate("ATTENTE_RIR.ms = 60000")
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    cible = page.evaluate("seance.exercices[0].series[0].rir")
    bouton = page.locator("#series .serie").first.locator(".rir button").nth(cible)
    bouton.click()
    assert page.evaluate("rirSaisi(seance.exercices[0].series[0])") == cible
    assert page.evaluate("minuterie !== null")
    fermer_repos(page)
    # Un RIR choisi a la main se retire toujours en le retouchant.
    page.locator("#series .serie").first.locator(".rir button").nth(cible).click()
    assert page.evaluate("seance.exercices[0].series[0].rir") is None


def test_l_echauffement_indicatif_et_les_courbes_du_jour(page):
    for charge in (40, 42.5):
        ouvrir_jour(page, "J1")
        terminer_seance(page, charge, 8)
        page.locator("#ecran-historique [data-retour]").click()
    ouvrir_jour(page, "J1")
    ligne = page.locator("#exo-echauffement")
    assert ligne.count() == 1
    assert "10 ×" in ligne.inner_text() and "5 ×" in ligne.inner_text()
    ligne.click()
    assert page.evaluate("minuterie && minuterie.duree === REPOS_ECHAUFFEMENT")
    fermer_repos(page)
    for _ in range(40):
        if page.locator("#series .serie.courante").count() == 0:
            break
        saisir_serie_courante(page, 45, 8)
        fermer_repos(page)
    page.locator("#exo-terminer").click()
    page.wait_for_selector("#ecran-fin.actif")
    assert page.locator("#ecran-fin .courbe-du-jour svg.courbe").count() >= 1


def poser_historique(page, seances):
    """`seances` : (jour, il y a n jours, exercice, [(charge, reps), ...])."""
    page.evaluate("""l => { ecrire(CLES.historique, l.map(([jour, n, nom, series], i) => {
        const quand = new Date(Date.now() - n * 86400000 - 3600000).toISOString();
        return { id: 'T' + i, jour, type: 'muscu', debut: quand, fin: quand, envoye: true,
          exercices: [{ nom, series: series.map(([charge, reps]) => ({ charge, reps, rir: 1, faite: true })) }] }; })); }""",
        seances)


def objectif_reprise(page, seances):
    poser_historique(page, seances)
    return page.evaluate("""() => objectifExercice({ nom: 'Essai presse', series: 3, reps_min: 8, reps_max: 12, rir: [2, 1, 1] },
        derniereFois('Essai presse'))""")


def test_la_reprise_apres_une_pause_ne_monte_jamais(page):
    """22 decembre 2026 : +5 kg proposes apres 46 jours sans jambes."""
    haut = [(100, 12), (100, 12), (100, 12)]
    # Un jour de retard dans une semaine d'entrainement n'est pas une pause.
    assert objectif_reprise(page, [("J1", 9, "Essai presse", haut), ("J3", 4, "Autre", haut)])["monte"] is True
    assert objectif_reprise(page, [("J1", 7, "Essai presse", haut)])["monte"] is True
    # 29 decembre 2026 : baisse des 8 jours d'interruption, plus marquee ensuite.
    huit = objectif_reprise(page, [("J1", 8, "Essai presse", haut)])
    assert huit["charges"] == [95, 95, 95] and huit["allege"] is True and huit["rirPlus"] is False
    court = objectif_reprise(page, [("J1", 14, "Essai presse", haut)])
    assert court["charges"] == [92.5, 92.5, 92.5] and court["monte"] is False and court["rirPlus"] is False
    long = objectif_reprise(page, [("J1", 28, "Essai presse", haut)])
    assert long["charges"] == [90, 90, 90] and long["allege"] is True
    # Seance suivante : retour aux charges d'avant la pause si elle est tenue.
    retour = objectif_reprise(page, [("J1", 40, "Essai presse", haut), ("J1", 4, "Essai presse", [(90, 12), (90, 12), (90, 12)])])
    assert retour["charges"] == [100, 100, 100] and retour["reps"] == 8 and retour["monte"] is False
    rate = objectif_reprise(page, [("J1", 40, "Essai presse", haut), ("J1", 4, "Essai presse", [(90, 9), (90, 7), (90, 6)])])
    assert rate["charges"] == [90, 90, 90]
    # Et la double progression reprend ensuite normalement.
    apres = objectif_reprise(page, [("J1", 40, "Essai presse", haut), ("J1", 11, "Essai presse", [(90, 12)] * 3), ("J1", 4, "Essai presse", haut)])
    assert apres["monte"] is True


def test_la_seance_de_reprise_previent_et_vise_un_rir_de_plus(page):
    nom, cible = page.evaluate("(() => { const e = jourDe('J1').exercices[0]; return [e.nom, e.rir[0]]; })()")
    poser_historique(page, [("J1", 40, nom, [(50, 8)] * 4)])
    page.locator('#ecran-sport .carte-jour[data-jour="J1"]').click()
    assert page.locator("#demarrage-reprise").count() == 1
    page.locator("#demarrage-commencer").click()
    page.wait_for_selector("#ecran-seance.actif")
    courante = page.locator("#series .serie.courante")
    assert courante.locator("input.charge").get_attribute("placeholder") == "45"
    assert courante.locator(".rir button.cible").inner_text() == str(min(3, cible + 1))
    saisir_serie_courante(page, 45, 8)
    # Plus leger expres : la serie n'est pas affichee en recul.
    assert page.locator("#series .serie.faite.baisse").count() == 0
    fermer_repos(page)


def test_la_prochaine_seance_tient_compte_du_retard(page):
    """Ordre de la semaine : J5 Haut max, J2 Cardio, J3 Pull, J4 Jambes,
    J1 Push, J6 Cardio."""
    s = [(50, 8)]
    def prochain(*jours):
        poser_historique(page, [(j, n, "Essai", s) for j, n in jours])
        return page.evaluate("prochainJour()")
    # Pause de huit jours ou plus : la semaine recommence a Haut max.
    assert prochain(("J5", 19), ("J3", 26), ("J4", 46), ("J1", 13)) == "J5"
    # Reprise en cours : l'ordre normal, meme si le reste est en retard.
    assert prochain(("J5", 1), ("J3", 26), ("J4", 46), ("J1", 13)) == "J2"
    # Jambes sautees : elles passent avant le cardio qui suit Push.
    assert prochain(("J5", 6), ("J3", 4), ("J4", 33), ("J1", 0)) == "J4"
    # Semaine reguliere : le jour suivant.
    assert prochain(("J5", 6), ("J3", 4), ("J4", 3), ("J1", 0)) == "J6"


def test_la_note_personnelle_s_ajoute_a_la_consigne(page):
    """22 decembre 2026 : dix consignes etaient cachees par d'anciennes notes."""
    nom, consigne = page.evaluate("(() => { const e = jourDe('J1').exercices[0]; return [e.nom, e.consigne]; })()")
    ouvrir_jour(page, "J1")
    page.locator("#exo-note").click()
    page.locator(".feuille [data-champ]").fill("bras gauche plus faible")
    page.locator(".feuille [data-ok]").click()
    page.wait_for_timeout(300)
    assert page.locator("#exo-consigne .val").text_content() == consigne
    assert "bras gauche plus faible" in page.locator("#exo-note").inner_text()


def test_la_consigne_longue_se_deplie(page):
    ouvrir_jour(page, "J1")
    ligne = page.locator("#exo-consigne")
    assert "repliable" in ligne.get_attribute("class")
    ligne.click()
    assert "deplie" in ligne.get_attribute("class")
    ligne.click()
    assert "deplie" not in ligne.get_attribute("class")


def test_le_remplacement_garde_l_identite_par_nom(page):
    ouvrir_jour(page, "J1")
    page.locator("#exo-menu").click()
    page.locator('[data-action="remplacer"]').click()
    remplacant = page.locator('.liste-choix [data-i="0"]').inner_text().split("\n")[0].strip()
    page.locator('.liste-choix [data-i="0"]').click()
    page.wait_for_timeout(200)
    assert page.locator(".exo-entete h3").inner_text() == remplacant
    assert page.evaluate("seance.exercices[0].remplace") is not None


def test_une_douleur_notee_est_rappelee_la_fois_suivante(page):
    ouvrir_jour(page, "J1")
    page.locator("#douleur-exo").click()
    page.locator(".feuille [data-champ]").fill("epaule droite")
    page.locator(".feuille [data-ok]").click()
    page.wait_for_timeout(200)
    assert page.locator("#seance-corps .alerte.baisse").count() == 1
    terminer_seance(page)
    page.locator("#ecran-historique [data-retour]").click()
    page.locator('.carte-jour[data-jour="J1"]').click()
    assert page.locator("#demarrage-corps .alerte.info").count() == 1


# ------------------------------------------------------------ reprise de la v1


def test_l_historique_v1_est_repris_une_fois(adresse, navigateur):
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme")
    seance_v1 = {
        "id": "S1", "jour": "J2", "titre": "J2 & J6 FOOTING", "type": "footing",
        "debut": "2026-10-01T10:00:00.000Z", "fin": "2026-10-01T10:40:00.000Z", "envoye": True,
        "footing": {"ef": {"duree_min": 30, "distance_km": 5}},
    }
    onglet.evaluate("(s) => { localStorage.clear(); localStorage.setItem('muscu.historique', JSON.stringify([s])); }", seance_v1)
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme")
    repris = onglet.evaluate("historique()")
    assert len(repris) == 1 and repris[0]["type"] == "cardio"
    assert repris[0]["cardio"]["ef"][0]["distance_km"] == 5
    # Une seconde ouverture ne reprend rien de plus, meme si la v1 change.
    onglet.evaluate("() => localStorage.setItem('muscu.historique', JSON.stringify([]))")
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme")
    assert len(onglet.evaluate("historique()")) == 1
    contexte.close()


def test_les_essais_du_26_aout_sont_supprimes_et_ne_reviennent_pas(adresse, navigateur):
    """Demande du 19 novembre 2026 : les trois seances d'essai du 26 aout
    quittent le telephone, et la reprise v1 ne les ramene pas."""
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme", state="attached")
    essai = {"id": "S1787772644326", "jour": "J1", "debut": "2026-08-26T10:00:00.000Z", "fin": "2026-08-26T10:30:00.000Z", "exercices": []}
    garde = {"id": "S1", "jour": "J1", "type": "muscu", "debut": "2026-10-01T10:00:00.000Z", "fin": "2026-10-01T11:00:00.000Z", "exercices": []}
    onglet.evaluate("""([e, g]) => { localStorage.clear();
        localStorage.setItem('muscu2.migration', JSON.stringify({ quand: '2026-11-04', seances: 2, source: 'v1' }));
        localStorage.setItem('muscu2.historique', JSON.stringify([e, g]));
        localStorage.setItem('muscu.historique', JSON.stringify([e, g])); }""", [essai, garde])
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    assert [s["id"] for s in onglet.evaluate("historique()")] == ["S1"]
    assert onglet.evaluate("() => { const connues = new Set(historique().map((s) => s.id)); return lireTableau(CLES_V1.historique).filter((s) => !connues.has(s.id) && !seanceSupprimee(s)).length; }") == 0
    assert onglet.evaluate("seanceSupprimee({ id: 'S1787777623874' })")
    contexte.close()
    assert not erreurs, erreurs


def test_l_historique_de_sommeil_est_efface_une_seule_fois(adresse, navigateur):
    """Demande du 6 novembre 2026 : effacer tout l'historique de sommeil,
    une fois ; une nuit saisie ensuite reste."""
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme", state="attached")
    onglet.evaluate("""() => { localStorage.clear();
        localStorage.setItem('muscu2.migration', JSON.stringify({ quand: '2026-11-04', seances: 0, source: 'v1' }));
        localStorage.setItem('muscu2.sommeil', JSON.stringify([{ cle: '2026-10-01', insomnies: ['2h'] }, { cle: '2026-10-02', insomnies: [] }])); }""")
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    assert onglet.evaluate("JSON.parse(localStorage.getItem('muscu2.sommeil'))") == []
    assert onglet.evaluate("JSON.parse(localStorage.getItem('muscu2.sommeilEfface')).nuits") == 2
    onglet.evaluate("localStorage.setItem('muscu2.sommeil', JSON.stringify([{ cle: '2026-11-06', insomnies: [] }]))")
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    assert len(onglet.evaluate("JSON.parse(localStorage.getItem('muscu2.sommeil'))")) == 1
    contexte.close()
    assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


def test_l_extension_jambes_du_6_novembre_est_corrigee_une_fois(adresse, navigateur):
    """Series donnees par l'utilisateur : 65 x 13 @2, 70 x 12 @1, 75 x 12 @0."""
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme", state="attached")
    seance = {"id": "S1793958424096", "jour": "J4", "type": "muscu", "debut": "2026-11-06T10:00:00", "fin": "2026-11-06T11:30:00",
              "exercices": [{"nom": "Extension jambes unilatéral", "series": [
                  {"charge": 65, "reps": None, "rir": 2, "faite": True},
                  {"charge": 65, "reps": 13, "rir": 1, "faite": True},
                  {"charge": 70, "reps": 12, "rir": 0, "faite": True}]}]}
    onglet.evaluate("""(s) => { localStorage.clear();
        localStorage.setItem('muscu2.migration', JSON.stringify({ quand: '2026-11-04', seances: 0, source: 'v1' }));
        localStorage.setItem('muscu2.essaisRestaures', JSON.stringify({ quand: '2026-11-06', seances: 0 }));
        localStorage.setItem('muscu2.historique', JSON.stringify([s])); }""", seance)
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    series = onglet.evaluate("historique()[0].exercices[0].series.map(s => [s.charge, s.reps, s.rir, s.faite])")
    assert series == [[65, 13, 2, True], [70, 12, 1, True], [75, 12, 0, True]], series
    contexte.close()
    assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


def test_le_rear_kick_du_6_novembre_repart_de_zero(adresse, navigateur):
    """6 novembre 2026 : rear kick fait ce jour-la, saisi sous l'extension de
    hanche ; seule cette seance change de nom, une seule fois."""
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme", state="attached")
    def seance(ident, date):
        return {"id": ident, "jour": "J4", "type": "muscu", "debut": date + "T10:00:00", "fin": date + "T11:00:00",
                "exercices": [{"nom": "Extension de hanche machine", "series": [{"charge": 80, "reps": 12, "rir": 2, "faite": True}]}]}
    seances = [seance("ANCIENNE", "2026-10-30"), seance("S1793958424096", "2026-11-06")]
    onglet.evaluate("""(h) => { localStorage.clear();
        localStorage.setItem('muscu2.migration', JSON.stringify({ quand: '2026-11-04', seances: 0, source: 'v1' }));
        localStorage.setItem('muscu2.essaisRestaures', JSON.stringify({ quand: '2026-11-06', seances: 0 }));
        localStorage.setItem('muscu2.historique', JSON.stringify(h)); }""", seances)
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    noms = {s["id"]: s["exercices"][0]["nom"] for s in onglet.evaluate("historique()")}
    assert noms == {"ANCIENNE": "Extension de hanche machine", "S1793958424096": "Rear kick machine"}, noms
    assert onglet.evaluate("derniereFois('Rear kick machine').series[0].charge") == 80
    assert "Rear kick machine" in onglet.evaluate("programme.jours.find(j => j.code === 'J4').exercices.map(e => e.nom)")
    contexte.close()
    assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


def test_les_seances_d_aout_reviennent_et_un_point_se_retire_seul(adresse, navigateur):
    """6 novembre 2026 : les seances des 27 et 28 aout, supprimees entieres
    la veille, sont reprises de la v1 ; seul l'exercice aberrant se retire,
    depuis la fiche du point, le reste de la seance reste."""
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    onglet = contexte.new_page()
    erreurs = []
    onglet.on("pageerror", lambda erreur: erreurs.append(str(erreur)))
    onglet.goto(adresse)
    onglet.wait_for_selector("#accueil-programme", state="attached")
    exo = onglet.evaluate("programme.jours.find((j) => j.type === 'muscu').exercices[0].nom")
    autre = onglet.evaluate("programme.jours.find((j) => j.type === 'muscu').exercices[1].nom")
    def seance(ident, date, charge):
        return {"id": ident, "jour": "J1", "type": "muscu", "debut": date + "T10:00:00", "fin": date + "T11:00:00",
                "exercices": [{"nom": exo, "series": [{"charge": charge, "reps": 8, "rir": 2, "faite": True}]},
                              {"nom": autre, "series": [{"charge": 20, "reps": 10, "rir": 2, "faite": True}]}]}
    v1 = [seance("A", "2026-08-28", 400), seance("B", "2026-09-04", 40)]
    # Etat du telephone apres la version qui supprimait : migration faite,
    # seance du 28 aout absente de la v2.
    onglet.evaluate("""(v1) => { localStorage.clear();
        localStorage.setItem('muscu.historique', JSON.stringify(v1));
        localStorage.setItem('muscu2.migration', JSON.stringify({ quand: '2026-11-04', seances: 2, source: 'v1' }));
        localStorage.setItem('muscu2.historique', JSON.stringify([v1[1]])); }""", v1)
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    assert sorted(s["id"] for s in onglet.evaluate("historique()")) == ["A", "B"]
    passer_intro(onglet)
    onglet.evaluate("(n) => afficher('exercice', { parametres: n })", exo)
    onglet.wait_for_selector("#ecran-exercice.actif")
    onglet.locator(".zone[data-index='0']").click()
    onglet.locator("#point-retirer").click()
    onglet.locator(".voile [data-ok]").click()
    seance_a = next(s for s in onglet.evaluate("historique()") if s["id"] == "A")
    assert [e["nom"] for e in seance_a["exercices"]] == [autre]
    # Une seule restauration : le point retire ne revient pas au relancement.
    onglet.reload()
    onglet.wait_for_selector("#accueil-programme", state="attached")
    seance_a = next(s for s in onglet.evaluate("historique()") if s["id"] == "A")
    assert [e["nom"] for e in seance_a["exercices"]] == [autre]
    contexte.close()
    assert not erreurs, "exception JavaScript : " + " ; ".join(erreurs)


# ------------------------------------------------------------ cardio, gainage, suivi


def test_une_sortie_de_cardio_s_enregistre(page):
    ouvrir_jour(page, "J2")
    page.locator('input[data-cle="duree_min"]').fill("30")
    page.locator('input[data-cle="distance_km"]').fill("5")
    assert "6:00" in page.locator(".allure").first.inner_text()
    page.locator("#cardio-terminer").click()
    page.locator("#fin-enregistrer").click()
    page.wait_for_selector("#ecran-historique.actif")
    assert page.evaluate("historique()[0].cardio.ef[0].distance_km") == 5


def test_une_serie_de_gainage_lance_le_repos(page):
    ouvrir_jour(page, "G")
    champ = page.locator(".gainage-serie input").first
    champ.fill("8")
    champ.press("Tab")
    assert page.locator("#gainage-chrono").is_visible()


def test_pas_de_champ_poids_sur_les_mouvements_au_poids_du_corps(page):
    # Remarque du 5 novembre 2026 : ni planche, ni bird dog, ni dead bug,
    # ni marche de l'ours ne prennent de charge ; le Pallof press, si.
    ouvrir_jour(page, "G")
    for mouvement in ("Dead bug", "Planche", "Bird dog", "Marche de l'ours"):
        bouton = page.locator(".segment", has_text=mouvement)
        if bouton.count():
            bouton.first.click()
        assert page.get_by_label(mouvement + ", série 1, poids en kg").count() == 0, mouvement
    page.locator(".segment", has_text="Pallof press").first.click()
    assert page.get_by_label("Pallof press, série 1, poids en kg").count() == 1


def test_le_bird_dog_bipe_une_seule_fois_a_mi_tenue(page):
    # Remarque du 5 novembre 2026 : un côté par moitié, bip au milieu.
    ouvrir_jour(page, "G")
    page.locator('[data-m="bird_dog"]').click()
    page.evaluate("window.bipsCote = 0; signalerChangementDeCote = () => { window.bipsCote++; }; null")
    page.locator('[data-m="bird_dog"].choisi').locator("xpath=ancestor::div[contains(@class,'gainage-exo')]").locator(".demarrer").first.click()
    assert "1er côté" in page.locator("#gainage-chrono-l").inner_text()
    page.evaluate("minuteurGainage.debut -= 600000; minuteurGainage.fin = Date.now() + 5000")
    page.wait_for_function("document.getElementById('gainage-chrono-l').textContent.includes('2e côté')")
    assert page.evaluate("window.bipsCote") == 1
    page.wait_for_timeout(600)
    assert page.evaluate("window.bipsCote") == 1


def test_la_courbe_porte_des_axes_lisibles_et_une_fiche_au_point(page):
    for charge in (40, 42.5):
        ouvrir_jour(page, "J1")
        terminer_seance(page, charge, 8)
        page.locator("#ecran-historique [data-retour]").click()
    page.locator('.onglet[data-onglet="suivi"]').click()
    page.locator('.tuile[data-ecran="surcharge"]').click()
    page.locator("[data-exo]").first.click()
    page.wait_for_selector("#ecran-exercice.actif")
    textes = page.eval_on_selector_all("#ecran-exercice svg.courbe text", "t => t.map(x => x.textContent)")
    assert any("kg" in t for t in textes) and any("/" in t for t in textes), textes
    page.locator("#ecran-exercice .zone[data-index='0']").click()
    assert "40" in page.locator(".fiche-point b").inner_text()


def test_un_jour_malade_ou_absent_se_note_et_suspend_le_retard(page):
    """Demandes du 19 novembre 2026 : dire les jours malade, puis absent,
    dans l'agenda."""
    page.locator('.onglet[data-onglet="suivi"]').click()
    page.locator('.tuile[data-ecran="calendrier"]').click()
    page.wait_for_selector("#ecran-calendrier.actif")
    page.locator("#calendrier-corps .calendrier-case.aujourdhui").click()
    page.locator('#cal-etat [data-etat="malade"]').click()
    page.wait_for_timeout(200)
    assert page.locator("#calendrier-corps .calendrier-case.aujourdhui.malade").count() == 1
    page.locator('#cal-etat [data-etat="absent"]').click()
    page.wait_for_timeout(200)
    assert page.locator("#calendrier-corps .calendrier-case.aujourdhui.absent").count() == 1
    assert page.evaluate("Object.values(etatsDesJours())") == ["absent"]
    page.locator('#cal-etat [data-etat=""]').click()
    page.wait_for_timeout(200)
    assert page.evaluate("Object.keys(etatsDesJours()).length") == 0
    # Dix jours malades apres une seance ancienne de douze jours : pas en retard.
    page.evaluate("""() => {
        const fin = new Date(Date.now() - 12 * 86400000).toISOString();
        ecrire(CLES.historique, [{ id: 'S9', jour: 'J1', type: 'muscu', debut: fin, fin, exercices: [] }]);
        const jours = [];
        for (let i = 0; i < 10; i++) jours.push({ cle: cleDate(new Date(Date.now() - i * 86400000)), etat: i % 2 ? 'absent' : 'malade' });
        ecrire(CLES.indispo, jours);
    }""")
    r = page.evaluate("retardDuJour('J1')")
    assert r["indispo"] == 10 and r["enRetard"] is False


def test_le_service_worker_liste_tous_les_fichiers_servis(page):
    sw = (RACINE / "v2" / "sw.js").read_text(encoding="utf-8")
    for script in ["tables", "donnees", "calculs", "ui", "sport", "seance", "cardio", "gainage", "suivi", "sommeil", "mensurations", "reglages", "app"]:
        assert "./js/%s.js" % script in sw, script
    assert "VERSION = 'muscu2-" in sw


def test_les_schemas_precaches_existent(page):
    sw = (RACINE / "v2" / "sw.js").read_text(encoding="utf-8")
    tables = (RACINE / "v2" / "js" / "tables.js").read_text(encoding="utf-8")
    import re
    for schema in re.findall(r"schema: '([^']+)'", tables):
        assert schema in sw, "schema absent du precache : " + schema
        for pose in ("relaxation", "tension"):
            assert (RACINE / "images-exercices" / "schemas" / (schema + "-" + pose + ".svg")).exists()


# ---------- Programmes A et B (23 decembre 2026) ----------

def noms_du_programme(page):
    return page.evaluate("programme.jours.flatMap(j => (j.exercices || []).map(e => j.code + ' ' + e.nom))")


def passer_au(page, lettre):
    page.locator('[data-programme="' + lettre + '"]').click()
    page.locator("[data-ok]").click()
    page.wait_for_selector('[data-programme="' + lettre + '"].choisi')


def poser_bloc(page, lettre, semaines, seances_par_semaine):
    """Bloc commence il y a `semaines` semaines, autant de seances par semaine."""
    page.evaluate("""([p, n, k]) => {
        const lundi = new Date(); lundi.setHours(12, 0, 0, 0); lundi.setDate(lundi.getDate() - (lundi.getDay() + 6) % 7);
        const jour = (d) => { const x = new Date(lundi); x.setDate(x.getDate() + d); return x.toISOString(); };
        ecrire(CLES.bloc, { programme: p, debut: jour(-7 * n - 1), prolongation: 0 });
        const l = [];
        for (let s = 1; s <= n; s++) for (let i = 0; i < k; i++)
          l.push({ id: 'B' + s + i, jour: 'J5', type: 'muscu', programme: p, debut: jour(-7 * s + i), fin: jour(-7 * s + i), envoye: true, exercices: [] });
        ecrire(CLES.historique, l); }""", [lettre, semaines, seances_par_semaine])


def test_changer_de_programme_change_les_exercices_et_garde_l_historique(page):
    poser_historique(page, [("J5", 5, "Essai", [(50, 8)])])
    avant = noms_du_programme(page)
    passer_au(page, "B")
    assert noms_du_programme(page) != avant
    assert page.evaluate("historique().length") == 1
    page.reload()
    ouvrir_sport(page)
    assert page.locator('[data-programme="B"].choisi').count() == 1, "choix perdu au lancement"
    passer_au(page, "A")
    assert noms_du_programme(page) == avant


def test_annuler_le_changement_garde_le_programme(page):
    avant = noms_du_programme(page)
    page.locator('[data-programme="B"]').click()
    page.locator("[data-annuler]").click()
    assert noms_du_programme(page) == avant


def test_pas_de_changement_pendant_une_seance(page):
    page.evaluate("""() => { const s = { id: 'EC', jour: 'J5', type: 'muscu', debut: new Date().toISOString(), exercices: [] };
        const c = lireSeancesEnCours(); c.J5 = s; ecrireSeancesEnCours(c); }""")
    page.locator('[data-programme="B"]').click()
    assert page.locator("[data-ok]").count() == 0
    assert page.evaluate("blocEnCours().programme") == "A"


def test_une_charge_faite_en_a_sert_de_reference_en_b_puis_au_retour(page):
    """Le retour en A ne reprend jamais la charge d'il y a huit semaines."""
    nom = page.evaluate("""() => { const n = (l) => programmesParLettre[l].flatMap(j => (j.exercices || []).map(e => e.nom));
        return n('A').find((x, i, t) => t.indexOf(x) !== i && n('B').includes(x)); }""")
    code = page.evaluate("(n) => programme.jours.find(j => (j.exercices || []).some(e => e.nom === n)).code", nom)
    autre = page.evaluate("([n, c]) => programme.jours.find(j => j.code !== c && (j.exercices || []).some(e => e.nom === n)).code", [nom, code])
    ref = "([n, j]) => referenceProgression(n, { id: 'X', jour: j }).series[0].charge"
    poser_historique(page, [(code, 60, nom, [(50, 8)])])
    passer_au(page, "B")
    assert page.evaluate(ref, [nom, code]) == 50
    poser_historique(page, [(code, 60, nom, [(50, 8)]), (autre, 3, nom, [(65, 8)])])
    passer_au(page, "A")
    assert page.evaluate(ref, [nom, code]) == 65


def test_une_semaine_a_une_seule_seance_n_avance_pas_le_bloc(page):
    poser_bloc(page, "A", 3, 1)
    assert page.evaluate("etatBloc().faites") == 0
    poser_bloc(page, "A", 3, 2)
    assert page.evaluate("etatBloc().semaine") == 4


def test_la_fin_de_bloc_propose_sans_changer_seule(page):
    poser_bloc(page, "A", 8, 2)
    page.locator('.onglet[data-onglet="accueil"]').click()
    page.evaluate("rendreAccueil()")
    assert page.evaluate("blocEnCours().programme") == "A"
    page.locator("#bloc-prolonger").click()
    assert page.locator("#accueil-bloc").count() == 0
    assert page.evaluate("etatBloc().total") == 10
    poser_bloc(page, "A", 8, 2)
    page.evaluate("rendreAccueil()")
    page.locator("#bloc-changer").click()
    page.locator("[data-ok]").click()
    page.wait_for_selector("#accueil-bloc", state="detached")
    assert page.evaluate("blocEnCours().programme") == "B"


def test_la_seance_garde_la_lettre_de_son_programme(page):
    passer_au(page, "B")
    assert page.evaluate("nouvelleSeance(jourDe('J5')).programme") == "B"


def test_les_anciennes_seances_gardent_leur_etiquette_au_calendrier(page):
    """Noms reels de l'historique, releves dans le classeur."""
    lire = "([jour, nom]) => { const r = iconeSeance({ jour, nom, type: 'muscu' }); return [r.icone, r.libelle]; }"
    assert page.evaluate(lire, ["J1", "Push"]) == ["push", "Push"]
    assert page.evaluate(lire, ["J1", "Haut pecs"]) == ["push", "Pecs"]
    assert page.evaluate(lire, ["J4", "Bas du corps"]) == ["jambes", "Jambes"]
    assert page.evaluate(lire, ["J5", "Haut max"]) == ["hautmax", "Max"]


def test_la_reprise_traverse_les_jours_du_nouveau_bloc(page):
    """Traction, 48 jours d'arret : allegee une fois, puis retour aux charges
    d'avant sur l'autre jour et la semaine suivante, sans second allegement
    ni hausse calculee depuis la seance allegee."""
    nom = page.evaluate("""() => { const c = {}; programme.jours.forEach(j => (j.exercices || []).forEach(e => { (c[e.nom] = c[e.nom] || []).push(j.code); }));
        return Object.keys(c).find(n => c[n].join() === 'J5,J3'); }""")
    objectif = """([n, j]) => { const o = objectifExercice(ficheDuProgramme(n, j), referenceProgression(n, { id: 'X', jour: j }));
        return [o.charge, !!o.allege, !!o.monte]; }"""
    ancien = [("J5", 50, nom, [(80, 9)] * 4), ("J3", 48, nom, [(80, 8)] * 4)]
    page.evaluate("ecrire(CLES.bloc, { programme: 'A', debut: new Date(Date.now() - 10 * 86400000).toISOString() })")
    poser_historique(page, ancien)
    assert page.evaluate(objectif, [nom, "J5"]) == [72.5, True, False]
    poser_historique(page, ancien + [("J5", 2, nom, [(72.5, 9)] * 4)])
    assert page.evaluate(objectif, [nom, "J3"]) == [80, False, False]
    poser_historique(page, ancien + [("J5", 7, nom, [(72.5, 9)] * 4), ("J3", 5, nom, [(80, 7)] * 4)])
    assert page.evaluate(objectif, [nom, "J5"]) == [80, False, False]


def test_la_fiche_suit_le_jour_de_la_seance(page):
    """La traction est prescrite en 8-10 a Haut max, en 6-8 a Pull."""
    ecarts = page.evaluate("""() => programme.jours.flatMap(j => (j.exercices || [])
        .filter(e => ficheDuProgramme(e.nom, j.code) !== e).map(e => j.code + ' ' + e.nom))""")
    assert ecarts == []


def test_l_import_refuse_deux_fois_le_meme_muscle_d_affilee():
    import sys
    sys.path.insert(0, str(RACINE / "outils"))
    import importer_programme_v2 as imp
    lignes = imp.lire_csv((RACINE / "classeur" / "Programme.csv").read_text(encoding="utf-8"))
    programme = imp.convertir(lignes, "test")
    assert set(programme["variantes"]) == {"B"}
    jour = [r for r in lignes if r["programme"] == "B" and r["jour"] == "J5"]
    jour[1]["muscle"] = jour[0]["muscle"]
    with pytest.raises(SystemExit, match="deux fois le meme muscle"):
        imp.convertir(lignes, "test")


# ---------- Relecture du 23 decembre 2026 ----------

def exercice_a_fourchettes_differentes(page, seuil=0):
    """Meme exercice, meme jour, fourchette plus haute en B qu'en A ;
    avec `seuil`, courte en A et longue en B."""
    return page.evaluate("""(seuil) => { for (const a of programmesParLettre.A) for (const e of a.exercices || []) {
        const b = programmesParLettre.B.find(j => j.code === a.code); const f = (b.exercices || []).find(x => x.nom === e.nom);
        if (f && f.reps_max > e.reps_max && (!seuil || (e.reps_max <= seuil && f.reps_max > seuil)))
          return { code: a.code, nom: e.nom, a: e.reps_max, b: f.reps_max }; } }""", seuil)


def test_la_reprise_revient_a_la_derniere_charge_et_non_a_un_vieux_jour(page):
    poser_historique(page, [("J5", 150, "Essai", [(14, 10)]), ("J1", 40, "Essai", [(16, 10)]), ("J5", 2, "Essai", [(14.5, 10)])])
    charge = page.evaluate("""() => objectifExercice({ nom: 'Essai', series: 1, reps_min: 8, reps_max: 12, rir: [2] },
        derniereFois('Essai')).charge""")
    assert charge == 16


def test_le_retour_en_a_ne_monte_pas_sur_une_fourchette_de_b_non_atteinte(page):
    x = exercice_a_fourchettes_differentes(page)
    seance = """([x, reps]) => { const q = new Date(Date.now() - 86400000).toISOString();
        ecrire(CLES.historique, [{ id: 'B1', jour: x.code, programme: 'B', type: 'muscu', debut: q, fin: q, envoye: true,
          exercices: [{ nom: x.nom, series: [1, 2, 3].map(() => ({ charge: 50, reps, rir: 1, faite: true })) }] }]);
        return objectifExercice(ficheDuProgramme(x.nom, x.code), referenceProgression(x.nom, { id: 'X', jour: x.code })).monte; }"""
    assert page.evaluate(seance, [x, x["a"]]) is False
    assert page.evaluate(seance, [x, x["b"]]) is True


def test_la_mesure_d_un_exercice_ne_change_pas_avec_le_programme(page):
    x = exercice_a_fourchettes_differentes(page, 12)
    mesure = "(x) => indicateur({ charge: 50, reps: 10, rir: 1 }, ficheDuProgramme(x.nom, x.code))"
    avant = page.evaluate(mesure, x)
    passer_au(page, "B")
    assert page.evaluate(mesure, x) == avant


def test_un_substitut_sans_fiche_garde_la_prescription_remplacee(page):
    f = page.evaluate("""() => { seance = nouvelleSeance(jourDe('J3')); indexExo = 0;
        const e = seance.exercices[0]; e.remplace = e.nom; e.nom = 'Exercice sans fiche';
        return [ficheExercice(), ficheDuProgramme(e.remplace, 'J3')]; }""")
    assert f[0]["nom"] == "Exercice sans fiche"
    assert [f[0][k] for k in ("reps_min", "reps_max", "rir")] == [f[1][k] for k in ("reps_min", "reps_max", "rir")]


def test_une_restauration_ne_rend_pas_automatique_un_bloc_choisi(page):
    passer_au(page, "B")
    page.locator('.onglet[data-onglet="reglages"]').click()
    export = {"muscu2.bloc": {"programme": "A", "debut": "2026-01-01T00:00:00Z", "prolongation": 0, "auto": True}}
    page.set_input_files("#reglages-fichier", files=[{"name": "e.json", "mimeType": "application/json", "buffer": json.dumps(export).encode()}])
    page.wait_for_selector(".toast:has-text('Restauré')")
    bloc = page.evaluate("blocEnCours()")
    assert bloc["programme"] == "B" and not bloc.get("auto")


def importeur():
    import sys
    sys.path.insert(0, str(RACINE / "outils"))
    import importer_programme_v2
    return importer_programme_v2


def test_la_conversion_depuis_la_v1_passe_toujours():
    imp = importeur()
    v1 = json.loads((RACINE / "data" / "programme.json").read_text(encoding="utf-8"))
    assert imp.convertir(imp.rangs_depuis_v1(v1), "test", voisins=False)["jours"]


def test_le_refus_de_l_import_nomme_le_programme():
    imp = importeur()
    lignes = imp.lire_csv((RACINE / "classeur" / "Programme.csv").read_text(encoding="utf-8"))
    jour = [r for r in lignes if r["programme"] == "B" and r["jour"] == "J3"]
    jour[1]["muscle"] = jour[0]["muscle"]
    with pytest.raises(SystemExit, match="Programme B"):
        imp.convertir(lignes, "test")


def test_les_priorites_du_bilan_suivent_le_programme(page):
    """23 decembre 2026 : A met les epaules avant le dos, B apres le biceps.
    Le volume prescrit suit cet ordre."""
    lire = """() => { const v = volumeParMuscle(); const z = (r) => v.filter(x => r.test(x.muscle));
        const rang = (r) => v.findIndex(x => r.test(x.muscle)); const s = (r) => z(r).reduce((t, x) => t + x.prescrit, 0);
        const m = { pecs: /pector/, epaules: /delto/, dos: /dorsal/, biceps: /biceps/ };
        const o = {}; Object.keys(m).forEach(k => { o[k] = [rang(m[k]), s(m[k])]; }); return o; }"""
    for lettre, ordre in (("A", ["pecs", "epaules", "dos", "biceps"]), ("B", ["pecs", "dos", "biceps", "epaules"])):
        if lettre == "B":
            passer_au(page, "B")
        v = page.evaluate(lire)
        assert sorted(v, key=lambda k: v[k][0]) == ordre
        assert sorted(v, key=lambda k: -v[k][1]) == ordre


# ---------- Pause expliquee avant l'envoi (29 decembre 2026) ----------

def finir_une_seance_apres(page, jours, avant=None):
    """Une serie saisie, puis « Enregistrer et envoyer », apres `jours` d'arret."""
    poser_historique(page, [("J3", jours, "Essai", [(50, 8)])])
    if avant:
        page.evaluate(avant)
    ouvrir_jour(page, "J1")
    saisir_serie_courante(page, 40, 8)
    fermer_repos(page)
    page.evaluate("terminer()")
    page.wait_for_selector("#ecran-fin.actif")
    page.locator("#fin-remarque").fill("bonne reprise")
    page.locator("#fin-enregistrer").click()


def test_la_pause_s_explique_obligatoirement_avant_l_envoi(page):
    finir_une_seance_apres(page, 12)
    page.wait_for_selector("#periode-motif")
    assert "11 jours" in page.locator(".feuille h3").inner_text()
    assert page.locator(".feuille [data-ok]").is_disabled()
    # La fermer ramene a la fin de seance, rien n'est parti.
    page.locator(".feuille [data-annuler]").click()
    page.wait_for_selector("#periode-motif", state="detached")
    assert page.locator("#ecran-fin.actif").count() == 1 and page.evaluate("historique().length") == 1
    page.locator("#fin-enregistrer").click()
    page.locator('[data-motif="travail"]').click()
    page.locator("#periode-note").fill("chantier")
    page.locator(".feuille [data-ok]").click()
    page.wait_for_selector("#ecran-historique.actif")
    notes = page.evaluate("lireTableau(CLES.indispo)")
    assert len(notes) == 11 and all(j["etat"] == "travail" and j["note"] == "chantier" for j in notes)
    assert page.evaluate("historique().find(s => s.id !== 'T0').remarque") == "bonne reprise"


def test_pas_d_etape_pause_avant_huit_jours_ni_si_tout_est_note(page):
    finir_une_seance_apres(page, 7)
    page.wait_for_selector("#ecran-historique.actif")
    assert page.evaluate("lireTableau(CLES.indispo).length") == 0
    page.reload()
    page.evaluate("Object.assign(DUREES_ENVOI, { minimum: 0, rebond: 0, tenue: 0 })")
    ouvrir_sport(page)
    finir_une_seance_apres(page, 12, "poserPeriode(new Date(Date.now() - 12 * 86400000), new Date(), 'vacances', '')")
    page.wait_for_selector("#ecran-historique.actif")


def test_l_etape_pause_garde_les_jours_deja_notes(page):
    finir_une_seance_apres(page, 12, "poserEtatJour(cleDate(new Date(Date.now() - 5 * 86400000)), 'malade')")
    page.locator('[data-motif="vacances"]').click()
    page.locator(".feuille [data-ok]").click()
    page.wait_for_selector("#ecran-historique.actif")
    etats = page.evaluate("Object.values(etatsDesJours())")
    assert etats.count("malade") == 1 and etats.count("vacances") == 10


def test_une_periode_se_note_et_s_efface_depuis_le_calendrier(page):
    page.locator('.onglet[data-onglet="suivi"]').click()
    page.locator('.tuile[data-ecran="calendrier"]').click()
    dates = page.evaluate("""() => [3, 9].map(n => { const d = new Date(); d.setDate(d.getDate() + n);
        return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); })""")
    for motif, attendu in (("vacances", 7), ("", 0)):
        page.locator("#cal-periode").click()
        page.locator("#periode-du").fill(dates[1])
        page.locator("#periode-au").fill(dates[0])
        page.locator('[data-motif="%s"]' % motif).click()
        assert page.locator(".feuille [data-ok]").is_disabled(), "dates inversees acceptees"
        page.locator("#periode-du").fill(dates[0])
        page.locator("#periode-au").fill(dates[1])
        page.locator(".feuille [data-ok]").click()
        page.wait_for_selector("#periode-motif", state="detached")
        assert page.evaluate("lireTableau(CLES.indispo).length") == attendu


def test_la_courbe_passe_en_pointille_pendant_une_pause(page):
    nom = page.evaluate("jourDe('J1').exercices[0].nom")
    serie = [(50, 8)] * 3
    poser_historique(page, [("J1", 40, nom, serie), ("J1", 33, nom, serie), ("J1", 10, nom, serie), ("J3", 6, "Autre", serie), ("J1", 1, nom, serie)])
    page.evaluate("n => afficher('exercice', { parametres: n })", nom)
    page.wait_for_selector("#ecran-exercice svg.courbe")
    # 40 a 33 : semaine normale ; 33 a 10 : pause ; 10 a 1 : une autre seance entre les deux.
    assert page.locator("#ecran-exercice .trace.pause").count() == 1
    assert page.locator("#ecran-exercice .trace:not(.pause)").count() == 2
    assert page.locator("#ecran-exercice .trait-pause").count() == 1

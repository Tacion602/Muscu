/* Écran Sport (racine) : les jours de la semaine, les séances en cours, et
   l'écran de démarrage (bilan d'entrée, phrase, échauffement). */

function lireSeancesEnCours() {
  const carte = lire(CLES.seances, {});
  return carte && typeof carte === 'object' ? carte : {};
}

function ecrireSeancesEnCours(carte) {
  ecrire(CLES.seances, carte);
}

let seance = null;   // la séance ouverte à l'écran

function enregistrerSeance() {
  if (!seance || !seance.jour) return;
  const carte = lireSeancesEnCours();
  carte[seance.jour] = seance;
  ecrireSeancesEnCours(carte);
}

function oublierSeance(code) {
  const carte = lireSeancesEnCours();
  delete carte[code];
  ecrireSeancesEnCours(carte);
}

function rendreSport() {
  const corps = $('sport-corps');
  const enCours = lireSeancesEnCours();
  const maintenant = new Date();
  $('sport-sous').textContent = 'Semaine ' + semaineIso(maintenant) + ' · ' +
    maintenant.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });

  let html = choixProgrammeHtml();
  const ouvertes = Object.values(enCours).filter((s) => s && !s.fin);
  if (ouvertes.length) {
    html += '<p class="titre-section">Séances en cours</p><div class="carte">' + ouvertes.map((s) => {
      const jour = jourDe(s.jour);
      return '<div class="rangee"><div class="tx"><b>' + echapper(libelleJour(jour) + ' ' + (jour ? jour.nom : s.jour)) + '</b>' +
        '<span>Commencée ' + ilYA(s.debut) + '</span></div>' +
        '<button class="bouton petit" data-reprendre="' + s.jour + '">Reprendre</button>' +
        '<button class="icone" data-abandonner="' + s.jour + '" aria-label="Abandonner" data-icone="fermer"></button></div>';
    }).join('') + '</div>';
  }

  html += '<p class="titre-section">Cette semaine</p><div class="liste-cartes">';
  const prochain = prochainJour();
  programme.jours.forEach((jour) => {
    const code = codeCanonique(jour.code);
    const commencee = enCours[code] && !enCours[code].fin;
    const retard = retardDuJour(code);
    const frequence = frequenceDuJour(code);
    let detail;
    if (jour.type === 'cardio') detail = 'Course et HIIT';
    else if (jour.type === 'gainage') detail = 'Bonus';
    else detail = (jour.exercices || []).length + ' exercices · ' + musclesDuJour(jour);
    let ligne2 = '';
    if (commencee) ligne2 = '<span class="encours">En cours, commencée ' + ilYA(enCours[code].debut) + '</span>';
    else if (!retard) ligne2 = '<span>Pas encore faite</span>';
    else if (retard.enRetard) ligne2 = '<span class="retard">Dernière fois ' + ilYA(retard.derniere.fin) + ' · en retard</span>';
    else ligne2 = '<span>Dernière fois ' + ilYA(retard.derniere.fin) + (jour.type === 'muscu' && frequence.faites < frequence.sur - 2 && frequence.faites > 0 ? ' · ' + frequence.faites + ' des ' + frequence.sur + ' dernières semaines' : '') + '</span>';
    const estProchain = !ouvertes.length && prochain === jour.code;
    html += '<button class="carte-jour ' + jour.type + (commencee ? ' encours' : '') + (estProchain ? ' prochaine' : '') + '" data-jour="' + jour.code + '">' +
      '<span class="code">' + echapper(libelleJour(jour)) + '</span>' +
      '<span class="tx"><b>' + echapper(jour.nom) + (estProchain ? '<span class="puce accent">Prochaine</span>' : '') + '</b><span>' + echapper(detail) + '</span>' + ligne2 + '</span>' +
      '<span class="chev">' + svgIcone('chevron') + '</span></button>';
  });
  html += '</div>';
  html += '<p style="margin-top:16px;text-align:center"><button class="bouton discret" data-historique>Séances enregistrées</button></p>';
  corps.innerHTML = html;
  poserIcones(corps);

  corps.querySelectorAll('[data-jour]').forEach((b) => b.addEventListener('click', () => commencer(b.dataset.jour)));
  corps.querySelectorAll('[data-programme]').forEach((b) => b.addEventListener('click', () => demanderProgramme(b.dataset.programme)));
  corps.querySelectorAll('[data-reprendre]').forEach((b) => b.addEventListener('click', () => commencer(b.dataset.reprendre)));
  corps.querySelectorAll('[data-abandonner]').forEach((b) => b.addEventListener('click', () => {
    confirmer('Abandonner cette séance ?', 'Les séries saisies seront perdues.', 'Abandonner', () => {
      oublierSeance(b.dataset.abandonner);
      rendreSport();
    }, true, null, b.parentElement);
  }));
  const h = corps.querySelector('[data-historique]');
  if (h) h.addEventListener('click', () => afficher('historique'));
}
rendus.sport = rendreSport;

/* ---------- Programme A ou B ---------- */

function choixProgrammeHtml() {
  const lettres = Object.keys(programmesParLettre).sort();
  if (lettres.length < 2) return '';
  const e = etatBloc();
  return '<div class="carte choix-programme"><div class="segments">' + lettres.map((l) =>
    '<button class="segment' + (l === e.programme ? ' choisi' : '') + '" data-programme="' + l + '" aria-pressed="' + (l === e.programme) + '">Programme ' + l + '</button>').join('') + '</div>' +
    '<p class="petit texte-2" id="bloc-etat">' + (e.fini ? 'Bloc terminé : ' + e.total + ' semaines faites' : 'Semaine ' + e.semaine + ' sur ' + e.total) +
    ' · une semaine compte à partir de ' + SEANCES_SEMAINE_ACTIVE + ' séances de musculation</p></div>';
}

/* Jamais de changement automatique, ni pendant une séance en cours : ses
   exercices viennent de l'autre programme. */
function demanderProgramme(lettre) {
  if (!programmesParLettre[lettre] || lettre === blocEnCours().programme) return;
  if (Object.values(lireSeancesEnCours()).some((s) => s && !s.fin)) {
    toast('Termine ou abandonne la séance en cours avant de changer de programme.', 4000);
    return;
  }
  confirmer('Passer au programme ' + lettre + ' ?', 'Un nouveau bloc de ' + BLOC_SEMAINES + ' semaines commence. Ton historique et tes charges sont gardés.', 'Passer au ' + lettre, () => {
    demarrerBloc(lettre);
    appliquerBloc();
    rendreSport();
    rendreAccueil();
    toast('Programme ' + lettre + ' en cours.', 2500, 'succes');
  });
}

/* Prochain jour, un seul porte la mise en avant. Règle du 22 décembre 2026 :
   - sans musculation depuis JOURS_INTERRUPTION jours, la semaine recommence à son
     premier jour (Haut max : pectoraux, priorité 1, et l'espacement des
     séances est construit à partir de lui) ;
   - un jour de musculation sauté dans la semaine en cours (placé avant le
     dernier jour fait, et en retard) passe d'abord, le plus ancien en
     premier, sauf s'il tombe trop près d'une autre séance de pectoraux ;
   - sinon, le jour qui suit le dernier fait ; sans historique, le premier.
   `raisonProchain()` dit pourquoi, en quelques mots. */
function prochainJour() { return choixProchain().code; }
function raisonProchain() { return choixProchain().raison; }
function choixProchain() {
  const cycle = programme.jours.filter((j) => j.type !== 'gainage');
  if (!cycle.length) return { code: null, raison: '' };
  const derniere = seancesTerminees().find((s) => s.type !== 'gainage');
  if (!derniere) return { code: cycle[0].code, raison: '' };
  const muscu = cycle.filter((j) => j.type === 'muscu');
  const derniereMuscu = seancesTerminees().find((s) => muscu.some((j) => j.code === s.jour));
  if (muscu.length && derniereMuscu && joursEntre(derniereMuscu.fin, new Date()) >= JOURS_INTERRUPTION) {
    return { code: muscu[0].code, raison: 'Reprise : la semaine recommence ici' };
  }
  const i = cycle.findIndex((j) => j.code === derniere.jour || codeCanonique(j.code) === codeCanonique(derniere.jour));
  const saute = muscu.map((j) => ({ j, retard: retardDuJour(j.code) }))
    .filter((x) => cycle.indexOf(x.j) < i && x.retard && x.retard.enRetard && !avertissementEspacement(x.j.code))
    .sort((a, b) => b.retard.jours - a.retard.jours)[0];
  if (saute) return { code: saute.j.code, raison: 'Sautée, à rattraper' };
  return { code: cycle[(i + 1) % cycle.length].code, raison: '' };
}

function musclesDuJour(jour) {
  const vus = [];
  (jour.exercices || []).forEach((e) => {
    const m = (e.muscle || '').split(/ et |,/)[0].trim().toLowerCase();
    if (m && !vus.includes(m)) vus.push(m);
  });
  return vus.slice(0, 3).join(', ');
}

/* ---------- Démarrage ---------- */

function nouvelleSeance(jour) {
  const s = {
    id: 'S' + Date.now(),
    jour: codeCanonique(jour.code),
    nom: jour.nom,
    programme: blocEnCours().programme,
    type: jour.type,
    debut: new Date().toISOString(),
    fin: null,
    envoye: false,
    deload: false,
    douleurs: [],
    remarque: '',
    exercices: (jour.exercices || []).map((exo) => ({
      numero: exo.numero,
      nom: exo.nom,
      muscle: exo.muscle,
      repos_s: exo.repos_s,
      remplace: null,
      series: Array.from({ length: exo.series || 3 }, (_, i) => ({
        charge: null, reps: null, rir: null, faite: false, heure: null, restPause: false,
        cible: exo.rir && exo.rir.length ? exo.rir[Math.min(i, exo.rir.length - 1)] : null,
      })),
    })),
  };
  if (jour.type === 'cardio') s.cardio = {};
  if (jour.type === 'gainage') {
    s.choix = {};
    s.mouvements = {};
    s.poidsMouvements = {};
    CATEGORIES_GAINAGE.forEach((c) => { s.choix[c.cle] = mouvementParDefaut(c); });
  }
  return s;
}

function commencer(code) {
  const jour = jourDe(code);
  if (!jour) return;
  const enCours = lireSeancesEnCours()[codeCanonique(code)];
  if (enCours && !enCours.fin) {
    seance = enCours;
    ouvrirSeance();
    return;
  }
  seance = nouvelleSeance(jour);
  afficher('demarrage', { parametres: jour });
}

function rendreDemarrage(jour) {
  if (!jour) return;
  $('demarrage-titre').textContent = libelleJour(jour) + ' ' + jour.nom;
  const corps = $('demarrage-corps');
  let html = '<div class="carte"><p class="phrase">' + echapper(phraseOuverture(seance.id)) + '</p>' +
    '<div class="saviez-vous"><div class="titre">Le saviez-vous</div><p class="petit texte-2">' + echapper(faitEntrainement(seance.id)) + '</p></div></div>';

  // Avertissements du jour : espacement, exercices en recul, douleurs.
  const avert = [];
  const espacement = avertissementEspacement(jour.code);
  if (espacement) avert.push('<div class="alerte attention">' + svgIcone('alerte') + '<div>' + echapper(espacement.texte) + '</div></div>');
  const alleges = (jour.exercices || []).map((e) => objectifExercice(e, referenceProgression(e.nom, seance))).filter((o) => o && o.allege);
  const baisses = alleges.map((o) => o.baisse);
  const baisse = Math.min(...baisses) === Math.max(...baisses) ? baisses[0] + ' %' : Math.min(...baisses) + ' à ' + Math.max(...baisses) + ' %';
  if (alleges.length) avert.push('<div class="alerte info" id="demarrage-reprise">' + svgIcone('alerte') + '<div><b>Reprise</b> : ' + (alleges.length === (jour.exercices || []).length ? 'tous les exercices sont proposés' : alleges.length + ' exercice' + (alleges.length > 1 ? 's sont proposés' : ' est proposé')) + ' avec environ ' + baisse + ' de charge en moins' + (alleges.some((o) => o.rirPlus) ? ', et une répétition en réserve de plus après 28 jours sans l\'exercice' : '') + '. Retour aux charges normales à la séance suivante.</div></div>');
  (jour.exercices || []).forEach((e) => {
    const r = reculDouble(e.nom, e);
    if (r) avert.push('<div class="alerte baisse">' + svgIcone('alerte') + '<div><b>' + echapper(e.nom) + '</b> : première série en recul les ' + dateJM(r.dates[0]) + ' et ' + dateJM(r.dates[1]) + '. Vérifie le repos, la technique, le sommeil ; sinon allège la séance qui précède.</div></div>');
    const d = douleursDe(e.nom)[0];
    if (d && joursDepuis(d.date) <= 21) avert.push('<div class="alerte info">' + svgIcone('alerte') + '<div><b>' + echapper(e.nom) + '</b> : douleur notée ' + ilYA(d.date) + ' (' + echapper(d.texte) + ').</div></div>');
  });
  if (avert.length) html += '<div class="liste-cartes" style="margin-top:10px">' + avert.join('') + '</div>';

  // Bilan d'entrée : sommeil de la nuit (déjà saisi), fatigue sur 5.
  if (jour.type === 'muscu') {
    const nuit = (lireTableau(CLES.sommeil) || []).find((n) => n.cle === cleDate(new Date(Date.now() - 86400000)));
    const insomnies = nuit ? (nuit.insomnies || []).length : null;
    html += '<p class="titre-section">Avant de commencer</p><div class="carte">' +
      (insomnies != null ? '<p class="petit texte-2" style="margin-bottom:8px">Nuit dernière : ' + (insomnies ? insomnies + ' créneau' + (insomnies > 1 ? 'x' : '') + ' d\'insomnie' : 'sans insomnie notée') + '.</p>' : '') +
      '<div class="champ"><span>Forme du jour, de 1 (épuisé) à 5 (en pleine forme)</span><div class="echelle" id="demarrage-forme">' +
      [1, 2, 3, 4, 5].map((n) => '<button type="button" data-forme="' + n + '"' + (seance.forme === n ? ' class="choisi"' : '') + '>' + n + '</button>').join('') +
      '</div></div>' +
      '<div class="bascule" style="margin-top:6px"><span>Séance de deload (allégée, hors comparaisons)</span><input type="checkbox" id="demarrage-deload"' + (seance.deload ? ' checked' : '') + '></div>' +
      '<p class="petit texte-2" id="demarrage-conseil"></p></div>';
  }

  const liste = jour.type === 'muscu' ? (ECHAUFFEMENT_PAR_JOUR[jour.code] || []) : [];
  if (liste.length) {
    html += '<p class="titre-section">Échauffement</p><div class="carte"><ul class="echauffement">' +
      liste.map((l) => '<li>' + echapper(l) + '</li>').join('') + montéeEnCharge(jour) + '</ul></div>';
  }
  html += '<div class="pied-fixe"><button class="bouton primaire large" id="demarrage-commencer">Commencer</button></div>';
  corps.innerHTML = html;
  poserIcones(corps);

  const conseil = $('demarrage-conseil');
  const majConseil = () => {
    if (!conseil) return;
    const nuit = insomniesDeLaNuit();
    const mauvais = (seance.forme != null && seance.forme <= 2 ? 1 : 0) + (nuit != null && nuit >= 3 ? 1 : 0);
    conseil.textContent = mauvais >= 2 && !seance.deload
      ? 'Forme basse et mauvaise nuit : une séance de deload (charges à 70 %, séries à RIR 3) vaut mieux qu\'une séance ratée.'
      : (seance.forme != null && seance.forme <= 2 ? 'Forme basse : garde les charges de la dernière fois sans chercher à monter.' : '');
  };
  corps.querySelectorAll('[data-forme]').forEach((b) => b.addEventListener('click', () => {
    seance.forme = Number(b.dataset.forme);
    corps.querySelectorAll('[data-forme]').forEach((x) => x.classList.toggle('choisi', x === b));
    majConseil();
  }));
  const deload = $('demarrage-deload');
  if (deload) deload.addEventListener('change', () => { seance.deload = deload.checked; majConseil(); });
  majConseil();
  $('demarrage-commencer').addEventListener('click', () => {
    enregistrerSeance();
    ouvrirSeance({ remplacer: true });
  });
}
rendus.demarrage = rendreDemarrage;

function insomniesDeLaNuit() {
  const nuit = (lireTableau(CLES.sommeil) || []).find((n) => n.cle === cleDate(new Date(Date.now() - 86400000)));
  return nuit ? (nuit.insomnies || []).length : null;
}

/* Montée en charge chiffrée sur le premier exercice : 50 % puis 75 % de la
   charge proposée ce jour. */
function montéeEnCharge(jour) {
  const premier = (jour.exercices || [])[0];
  if (!premier) return '';
  const derniere = referenceProgression(premier.nom, seance);
  if (!derniere) return '';
  const objectif = objectifExercice(premier, derniere);
  const charge = objectif && objectif.charge != null ? objectif.charge : derniere.series[0].charge;
  const arrondi = (x) => Math.round(x / 2.5) * 2.5;
  return '<li>' + echapper(premier.nom) + ' : 8 répétitions à ' + formatNombre(arrondi(charge * 0.5)) + ' kg, puis 4 à ' + formatNombre(arrondi(charge * 0.75)) + ' kg</li>';
}

function ouvrirSeance(options) {
  if (seance.type === 'cardio') afficher('seance', Object.assign({ parametres: 'cardio' }, options || {}));
  else if (seance.type === 'gainage') afficher('seance', Object.assign({ parametres: 'gainage' }, options || {}));
  else afficher('seance', Object.assign({ parametres: 'muscu' }, options || {}));
}


/* ---------- Accueil ---------- */

/* Écran racine d'entrée (4 novembre 2026) : salutation, phrase de
   motivation du jour (change chaque jour, par hachage de la date), chiffres
   de la semaine, prochaine séance et accès au programme. */
/* Intro d'ouverture (5 novembre 2026) : affichée à chaque lancement,
   au-dessus de l'Accueil, refermée par le cadran central. Annonce la séance
   en cours, sinon la prochaine. */
function rendreIntro() {
  const maintenant = new Date();
  $('intro-date').textContent = maintenant.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' }) + ' · semaine ' + semaineIso(maintenant);
  const ouvertes = Object.values(lireSeancesEnCours()).filter((s) => s && !s.fin && jourDe(s.jour));
  const code = ouvertes.length ? ouvertes[0].jour : prochainJour();
  const jour = code ? jourDe(code) : null;
  $('intro-code').textContent = jour ? libelleJour(jour) : '';
  $('intro-nom').textContent = jour ? jour.nom : 'Muscu';
  $('intro-detail').textContent = ouvertes.length ? 'Séance en cours, on reprend.'
    : (jour ? (jour.type === 'cardio' ? 'Course et HIIT' : (jour.exercices || []).length + ' exercices · ' + musclesDuJour(jour)) : '');
  const terminees = seancesTerminees();
  const semaine = semaineIso(maintenant);
  const cetteSemaine = terminees.filter((s) => semaineIso(new Date(s.fin)) === semaine).length;
  const depuis = terminees[0] ? joursDepuis(terminees[0].fin) : null;
  $('intro-stats').innerHTML = '<div><span class="n">' + cetteSemaine + '</span><span class="l">cette semaine</span></div>' +
    '<div><span class="n">' + (depuis == null ? '–' : depuis) + '</span><span class="l">' + (depuis == null ? 'aucune séance' : (depuis > 1 ? 'jours depuis' : 'jour depuis')) + '</span></div>';
  // Graine décalée : pas la même phrase que la carte de l'Accueil le même jour.
  $('intro-phrase').textContent = phraseMotivation(cleDate(maintenant) + '-intro');
  $('intro-entrer').onclick = sortirIntro;
  ajusterTitreIntro();
}

/* Un mot ne se coupe jamais : la taille du nom descend jusqu'à ce que le
   plus long mot tienne dans la largeur (la police étroite d'Android n'est
   pas partout, et « Gainage » se cassait en deux ailleurs). */
function ajusterTitreIntro() {
  const nom = $('intro-nom');
  if (!nom || $('intro').hidden) return;
  nom.style.fontSize = '';
  const largeur = $('intro-entrer').clientWidth;
  let taille = parseFloat(getComputedStyle(nom).fontSize);
  while (nom.scrollWidth > largeur + 1 && taille > 36) {
    taille -= 4;
    nom.style.fontSize = taille + 'px';
  }
}

/* Sortie de l'intro (6 novembre 2026) : le nom de la séance glisse jusqu'au
   nom de la carte de l'Accueil, déjà rendue dessous, en changeant d'échelle
   et de couleur ; le fond noir remonte comme un rideau ; le reste s'efface.
   Environ 520 ms, rien sous prefers-reduced-motion. */
function sortirIntro() {
  const intro = $('intro');
  if (intro.classList.contains('sortie')) return;
  intro.classList.add('sortie');
  const finir = () => { intro.hidden = true; };
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || !intro.animate) { finir(); return; }
  const duree = 520; const courbe = 'cubic-bezier(.65, 0, .25, 1)';
  intro.style.pointerEvents = 'none';
  intro.querySelector('.intro-fond').animate([{ transform: 'none' }, { transform: 'translateY(-100%)' }], { duration: duree, easing: courbe, fill: 'forwards' });
  intro.querySelectorAll('.intro-kicker, .intro-code, .intro-detail, .intro-phrase, .intro-pied').forEach((e) =>
    e.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, easing: 'ease-out', fill: 'forwards' }));
  const nom = $('intro-nom');
  const cible = document.querySelector('#accueil-corps [data-accueil-jour] .tx b');
  // Boîtes du texte lui-même (pas des blocs), pour poser le mot sur le mot.
  const boiteTexte = (el) => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect(); };
  const a = boiteTexte(nom);
  const b = cible ? boiteTexte(cible) : null;
  const depart = nom.getBoundingClientRect();
  let images;
  if (b && b.height && a.height && a.width) {
    const k = Math.min(b.height / a.height, b.width / a.width);
    const dx = b.left - a.left + (a.left - depart.left) * (1 - k);
    const dy = (b.top + b.height / 2) - (depart.top + (a.top - depart.top + a.height / 2) * k);
    const arrivee = 'translate(' + dx + 'px,' + dy + 'px) scale(' + k + ')';
    const couleur = getComputedStyle(cible).color;
    images = [{ transform: 'none', color: getComputedStyle(nom).color, opacity: 1 },
      { transform: arrivee, color: couleur, opacity: 1, offset: 0.8 },
      { transform: arrivee, color: couleur, opacity: 0 }];
    // Le vrai nom de la carte reste caché pendant le vol et prend le relais.
    cible.animate([{ opacity: 0 }, { opacity: 0, offset: 0.8 }, { opacity: 1 }], { duration: duree, easing: 'linear' });
  } else {
    images = [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(-40px)' }];
  }
  nom.animate(images, { duration: duree, easing: courbe, fill: 'forwards' }).finished.then(finir, finir);
}

/* Rappels datés (9 novembre 2026), affichés sur l'Accueil à partir de leur
   date jusqu'à « C'est noté ». */
const RAPPELS = [
  { cle: 'elevation-laterale-2026-12', des: '2026-12-04', titre: "Retester l'élévation latérale",
    texte: "Quatre semaines depuis l'arrêt (douleur sur le dessus de l'épaule). Si l'épaule est calme : deux séries très légères en fin de séance, arrêt à la première gêne. Sans douleur : programme A. Si elle a encore mal : programme B sans élévation latérale, et voir un kiné ou un médecin." },
];
const CLE_RAPPELS_VUS = 'muscu2.rappelsVus';
function rappelDuJour(maintenant) {
  const vus = lire(CLE_RAPPELS_VUS, []) || [];
  const jour = maintenant.toISOString().slice(0, 10);
  return RAPPELS.find((r) => r.des <= jour && !vus.includes(r.cle)) || null;
}
function marquerRappelVu(cle) {
  const vus = lire(CLE_RAPPELS_VUS, []) || [];
  if (!vus.includes(cle)) vus.push(cle);
  ecrire(CLE_RAPPELS_VUS, vus);
}

function rendreAccueil() {
  const corps = $('accueil-corps');
  const maintenant = new Date();
  const h = maintenant.getHours();
  const salut = h < 5 ? 'Bonne nuit' : (h < 12 ? 'Bonjour' : (h < 18 ? 'Bon après-midi' : 'Bonsoir'));
  const terminees = seancesTerminees();
  const semaine = semaineIso(maintenant);
  const cetteSemaine = terminees.filter((s) => semaineIso(new Date(s.fin)) === semaine).length;
  const derniere = terminees[0];
  const ouvertes = Object.values(lireSeancesEnCours()).filter((s) => s && !s.fin && jourDe(s.jour));
  const prochain = prochainJour();
  const jour = prochain ? jourDe(prochain) : null;

  let html = '<div class="accueil-entete"><h1>' + salut + '</h1><p>' + echapper(maintenant.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })) + ' · semaine ' + semaine + '</p></div>';
  html += '<div class="accueil-phrase"><div class="texte">' + echapper(phraseMotivation(cleDate(maintenant))) + '</div></div>';
  const rappel = rappelDuJour(maintenant);
  if (rappel) html += '<div class="alerte info" style="margin-top:10px;text-align:left" id="accueil-rappel">' + svgIcone('alerte') + '<div><b>' + echapper(rappel.titre) + '</b><br>' + echapper(rappel.texte) + '<br><button class="bouton petit" id="accueil-rappel-vu" style="margin-top:8px">C&#39;est noté</button></div></div>';
  const bloc = etatBloc();
  const suite = autreProgramme();
  if (bloc.fini && suite) html += '<div class="alerte info" style="margin-top:10px;text-align:left" id="accueil-bloc">' + svgIcone('alerte') + '<div><b>Bloc ' + bloc.programme + ' terminé</b><br>' + bloc.faites + ' semaines actives. Change de programme, ou continue si tu progresses encore.<br><button class="bouton petit primaire" id="bloc-changer" style="margin-top:8px">Passer au programme ' + suite + '</button> <button class="bouton petit" id="bloc-prolonger" style="margin-top:8px">Continuer ' + BLOC_PROLONGATION + ' semaines</button></div></div>';
  const depuis = derniere ? joursDepuis(derniere.fin) : null;
  html += '<div class="carte accueil-stats">' +
    '<div><span class="n num">' + cetteSemaine + '</span><span class="l">cette semaine</span></div>' +
    '<div><span class="n num">' + terminees.length + '</span><span class="l">au total</span></div>' +
    '<div><span class="n num">' + (depuis == null ? '–' : depuis) + '</span><span class="l">' + (depuis == null ? 'dernière' : (depuis > 1 ? 'jours' : 'jour') + ' depuis') + '</span></div></div>';

  html += '<p class="titre-section">' + (ouvertes.length ? 'Séance en cours' : 'Prochaine séance') + '</p>';
  if (ouvertes.length) {
    const s = ouvertes[0]; const j = jourDe(s.jour);
    html += '<button class="carte-jour ' + (j ? j.type : 'muscu') + ' encours" data-accueil-jour="' + s.jour + '"><span class="code">' + echapper(libelleJour(j)) + '</span><span class="tx"><b>' + echapper(j ? j.nom : s.jour) + '</b><span class="encours">Commencée ' + ilYA(s.debut) + ' · reprendre</span></span><span class="chev">' + svgIcone('chevron') + '</span></button>';
  } else if (jour) {
    const detail = jour.type === 'cardio' ? 'Course et HIIT' : (jour.exercices || []).length + ' exercices · ' + musclesDuJour(jour);
    html += '<button class="carte-jour ' + jour.type + ' prochaine" data-accueil-jour="' + jour.code + '"><span class="code">' + echapper(libelleJour(jour)) + '</span><span class="tx"><b>' + echapper(jour.nom) + '</b><span>' + echapper(detail) + '</span>' + (raisonProchain() ? '<span class="raison">' + echapper(raisonProchain()) + '</span>' : '') + '</span><span class="chev">' + svgIcone('chevron') + '</span></button>';
  }
  html += '<div style="margin-top:12px"><button class="bouton large" id="accueil-programme">Entrer dans le programme</button></div>';
  corps.innerHTML = html;
  poserIcones(corps);
  corps.querySelectorAll('[data-accueil-jour]').forEach((b) => b.addEventListener('click', () => { afficher('sport'); commencer(b.dataset.accueilJour); }));
  $('accueil-programme').addEventListener('click', () => afficher('sport'));
  if ($('bloc-changer')) {
    $('bloc-changer').addEventListener('click', () => demanderProgramme(suite));
    $('bloc-prolonger').addEventListener('click', () => {
      const b = blocEnCours();
      b.prolongation = bloc.faites - BLOC_SEMAINES + BLOC_PROLONGATION;
      ecrire(CLES.bloc, b);
      rendreAccueil();
    });
  }
  const vu = $('accueil-rappel-vu');
  if (vu) vu.addEventListener('click', () => { marquerRappelVu(rappel.cle); rendreAccueil(); });
}
rendus.accueil = rendreAccueil;

/* Calculs d'entraînement de la v2 : indicateur de progression, charge
   suggérée, alertes. Fonctions pures, testables sans écran. Les règles
   sont celles validées avec l'utilisateur le 4 novembre 2026 (voir
   CLAUDE.md, « Version 2 »). */

/* 1RM estimé par la formule d'Epley. Fiable sous 10 à 12 répétitions, de
   moins en moins au-delà : c'est pourquoi la comparaison bascule sur une
   règle de fourchette pour les exercices prescrits en séries longues. */
function e1rm(charge, reps) {
  if (charge == null || reps == null || !reps) return null;
  return Math.round(charge * (1 + reps / 30) * 10) / 10;
}

/* Pas de charge selon le matériel : 2,5 kg à la barre, aux haltères et aux
   poulies ; 5 kg sur les grosses machines guidées. Lu dans le nom.
   Les tractions passent avant : faites au poids de corps puis lestées
   (charge saisie = poids réellement soulevé), elles montent par 2,5 kg
   de lest, même si leur nom contient encore « machine » (5 novembre 2026). */
function pasDeCharge(nomExo) {
  const f = formeDuNom(nomExo);
  if (/traction|bulgare/.test(f)) return 2.5;
  if (/presse|hack|squat|machine|tirage|rowing|extension jambes|leg curl|hanche|mollets/.test(f)) return 5;
  if (/halter|curl|elevation|poulie|face pull|ecarte|dips|banc|overhead|corde/.test(f)) return 2.5;
  return 2.5;
}

/* Un exercice en séries longues (haut de fourchette au-delà de 12) se
   compare par la règle de fourchette, pas par le 1RM estimé. Il l'est dès
   qu'une de ses prescriptions, en A ou en B, l'est : sinon la courbe d'un
   exercice en 10-12 en A et 12-15 en B changeait de mesure avec le
   programme. */
function enSeriesLongues(fiche) {
  if (!fiche) return false;
  const toutes = fiche.nom ? prescriptions(fiche.nom) : [];
  return (toutes.length ? toutes : [fiche]).some((f) => f.reps_max != null && f.reps_max > 12);
}

/* Indicateur de progression d'une série : e1RM pour les fourchettes
   courtes, charge pour les fourchettes longues (les répétitions y sont
   jugées par la règle de fourchette, voir comparerSeries). */
function indicateur(serie, fiche) {
  if (!serie || serie.charge == null || serie.reps == null) return null;
  return enSeriesLongues(fiche) ? serie.charge : e1rmEffort(serie);
}

/* RIR réellement saisi (8 novembre 2026) : un RIR posé d'office à la cible
   du programme, faute d'appui sur un bouton (`rirAuto`), ne dit rien de
   l'effort ; il ne compte ni dans le test de montée ni dans le 1RM. Les
   séances d'avant ce drapeau sont tenues pour saisies. */
function rirSaisi(serie) {
  return serie && serie.rir != null && !serie.rirAuto ? serie.rir : null;
}

/* 1RM estimé corrigé par l'effort (8 novembre 2026) : les répétitions en
   réserve comptent comme des répétitions possibles, 60 × 8 à RIR 2 vaut
   alors plus que 60 × 8 à RIR 0. Pratique courante de la programmation
   au RIR ; sans RIR saisi, Epley sur les répétitions faites seulement. */
function e1rmEffort(serie) {
  if (!serie) return null;
  return e1rm(serie.charge, serie.reps == null ? null : serie.reps + (rirSaisi(serie) || 0));
}

/* Pas effectif (8 novembre 2026) : le pas fixe en kilos montait trop vite
   les charges légères (leg curl 25 → 30 kg, +20 %, et 13 puis 8
   répétitions). Au-delà de 7,5 % de la charge, le pas de 5 kg descend au
   plus petit cran disponible, 2,5 kg (précision de l'utilisateur). Si même
   2,5 kg dépasse 7,5 %, la montée devient stricte : toutes les séries de
   travail au haut de la fourchette, plus seulement les deux dernières. Le
   seuil de 7,5 % est une règle pratique, pas un résultat d'étude. */
const CRAN_MINIMUM = 2.5;
const SEUIL_PAS_RELATIF = 0.075;
function pasEffectif(nomExo, charge) {
  let pas = pasDeCharge(nomExo);
  if (charge > 0 && pas / charge > SEUIL_PAS_RELATIF && pas > CRAN_MINIMUM) pas = CRAN_MINIMUM;
  return { pas, strict: charge > 0 && pas / charge > SEUIL_PAS_RELATIF };
}

/* Compare deux séries de même rang. Renvoie { sens: 'hausse'|'baisse'|'stable',
   texte, indicatif } ; `indicatif` quand le RIR diffère de plus d'un cran. */
function comparerSeries(maintenant, avant, fiche) {
  if (!maintenant || !avant || maintenant.charge == null || avant.charge == null ||
      maintenant.reps == null || avant.reps == null) return null;
  const indicatif = maintenant.rir != null && avant.rir != null && Math.abs(maintenant.rir - avant.rir) >= 2;
  if (enSeriesLongues(fiche)) {
    // Règle de fourchette : charge montée et répétitions restées dans la
    // fourchette prescrite = progrès ; charge égale, plus de répétitions =
    // progrès ; sinon recul si charge ou répétitions baissent.
    const dansFourchette = fiche.reps_min == null || maintenant.reps >= fiche.reps_min;
    if (maintenant.charge > avant.charge && dansFourchette) return { sens: 'hausse', texte: '+' + formatNombre(maintenant.charge - avant.charge) + ' kg', indicatif };
    if (maintenant.charge === avant.charge && maintenant.reps > avant.reps) return { sens: 'hausse', texte: '+' + (maintenant.reps - avant.reps) + ' rep', indicatif };
    if (maintenant.charge < avant.charge || (maintenant.charge === avant.charge && maintenant.reps < avant.reps)) {
      return { sens: 'baisse', texte: maintenant.charge < avant.charge ? formatNombre(maintenant.charge - avant.charge) + ' kg' : (maintenant.reps - avant.reps) + ' rep', indicatif };
    }
    return { sens: 'stable', texte: 'comme la dernière fois', indicatif };
  }
  const a = e1rmEffort(maintenant);
  const b = e1rmEffort(avant);
  const ecart = Math.round((a - b) * 10) / 10;
  if (Math.abs(ecart) < 0.5) return { sens: 'stable', texte: 'e1RM stable', indicatif };
  return { sens: ecart > 0 ? 'hausse' : 'baisse', texte: (ecart > 0 ? '+' : '') + formatNombre(ecart) + ' kg e1RM', indicatif };
}

/* Objectif de la séance pour un exercice (double progression), série par
   série (règle du 6 novembre 2026, l'utilisateur : « les premières séries
   sont toujours des vraies séries », et la montée se juge sur les deux
   dernières, pas sur toutes) :
   - si les deux dernières séries de travail ont atteint reps_max, avec un
     RIR réel inférieur ou égal à la cible (ou non saisi) : chaque série
     reprend sa charge de la dernière fois + un pas, viser reps_min ;
   - sinon : chaque série reprend sa charge de la dernière fois, viser une
     répétition de plus sur la première (plafonné à reps_max).
   `charges[i]` est la charge proposée pour la série i (une série en plus
   reprend la dernière charge connue) ; `charge` celle de la première.
   Sans historique : rien à suggérer, on renvoie null. */
function objectifExercice(fiche, derniere) {
  if (!fiche || !derniere || !derniere.series.length) return null;
  const reprise = objectifDeReprise(fiche, derniere);
  if (reprise) return reprise;
  const series = derniere.series;
  const { pas, strict } = pasEffectif(fiche.nom, chargeDeReference(derniere));
  const n = Math.max(series.length, fiche.series || 0);
  const debutJuge = strict ? 0 : Math.max(0, series.length - 2);
  const jugees = series.slice(debutJuge);
  // Référence faite dans l'autre programme, à une fourchette plus haute :
  // c'est ce haut-là qu'il fallait atteindre pour monter.
  const autre = prescriptionAilleurs(fiche.nom, derniere.seance);
  const haut = fiche.reps_max != null && autre && autre.reps_max > fiche.reps_max ? autre.reps_max : fiche.reps_max;
  const auMax = haut != null && jugees.every((s) => s.reps != null && s.reps >= haut);
  const rirOk = jugees.every((s, k) => {
    const i = debutJuge + k;
    const cible = fiche.rir && fiche.rir.length ? fiche.rir[Math.min(i, fiche.rir.length - 1)] : null;
    const rir = rirSaisi(s);
    return rir == null || cible == null || rir <= cible;
  });
  const monte = auMax && rirOk;
  const charges = [];
  for (let i = 0; i < n; i++) {
    const base = series[Math.min(i, series.length - 1)].charge;
    charges.push(base == null ? null : Math.round((base + (monte ? pas : 0)) * 100) / 100);
  }
  const deux = strict ? 'toutes les séries (pas lourd pour cette charge)' : (jugees.length > 1 ? 'deux dernières séries' : 'dernière série');
  if (monte) {
    return {
      charge: charges[0], charges,
      reps: fiche.reps_min != null ? fiche.reps_min : series[0].reps,
      raison: 'Dernière fois, ' + deux + ' à ' + haut + ' : +' + formatNombre(pas) + ' kg sur chaque série.',
      monte: true,
    };
  }
  const premiere = series[0];
  const repsCible = fiche.reps_max != null ? Math.min(fiche.reps_max, premiere.reps + 1) : premiere.reps + 1;
  return {
    charge: charges[0], charges,
    reps: repsCible,
    raison: 'Mêmes charges, viser ' + repsCible + ' sur la première série' +
      (fiche.reps_max != null ? ' (' + deux + ' à ' + fiche.reps_max + ' pour monter).' : '.'),
    monte: false,
  };
}

/* Reprise après une pause (22 décembre 2026 : l'appli proposait de monter
   la presse à 235 kg après 46 jours sans jambes). Règle pratique, pas un
   résultat d'étude. Révisée le 29 décembre 2026 (l'utilisateur : tout
   activer au 8e jour d'interruption, et baisser aussi avant 28 jours) :
   - interruption de 8 jours ou plus de toute musculation depuis la dernière
     fois : 95 % des charges. Un exercice fait avec un jour de retard dans une
     semaine normale n'est pas une interruption ;
   - PAUSE_COURTE jours sans l'exercice : 92 % ;
   - PAUSE_LONGUE jours sans l'exercice : 90 %, et une répétition en réserve
     de plus (`rirPlus`) ;
   - référence antérieure à la pause, mais exercice refait depuis un autre
     jour : mêmes charges, aucune montée ;
   - séance suivante : si la séance allégée a tenu le bas de la fourchette
     partout, retour aux charges d'avant la pause ; sinon on la refait.
   Renvoie null quand la double progression normale s'applique. */
const PAUSE_COURTE = 14;
const PAUSE_LONGUE = 28;
const JOURS_INTERRUPTION = 8;

/* Écart en jours de calendrier : le 8e jour d'arrêt commence à minuit. */
function joursEntre(a, b) {
  const jour = (x) => { const d = new Date(x); return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()); };
  return Math.round((jour(b) - jour(a)) / 86400000);
}

/* Plus long intervalle sans séance entre deux dates, celles-ci comprises.
   `type` restreint aux séances de ce type ('muscu'). */
function plusLongueInterruption(debut, fin, type) {
  const a = new Date(debut).getTime(), b = new Date(fin).getTime();
  const dates = seancesTerminees().filter((s) => !type || s.type === type)
    .map((s) => new Date(s.fin).getTime()).filter((t) => t > a && t < b).sort((x, y) => x - y);
  let max = 0, avant = a;
  dates.concat(b).forEach((t) => { max = Math.max(max, joursEntre(avant, t)); avant = t; });
  return max;
}

/* Part des charges à reprendre entre deux passages d'un exercice, null sans
   vraie coupure. */
function partDeReprise(debut, fin) {
  const jours = Math.floor((new Date(fin) - new Date(debut)) / 86400000);
  if (jours >= PAUSE_LONGUE) return 0.9;
  if (jours >= PAUSE_COURTE) return 0.92;
  return plusLongueInterruption(debut, fin, 'muscu') >= JOURS_INTERRUPTION ? 0.95 : null;
}
function objectifDeReprise(fiche, derniere) {
  if (!derniere.quand) return null;
  const n = Math.max(derniere.series.length, fiche.series || 0);
  const etendre = (series, part) => Array.from({ length: n }, (_, i) => {
    const c = series[Math.min(i, series.length - 1)].charge;
    if (c == null) return null;
    return part === 1 ? c : Math.min(c, Math.round((c * part) / CRAN_MINIMUM) * CRAN_MINIMUM);
  });
  const resultat = (charges, reps, raison, options) => Object.assign({ charge: charges[0], charges, reps, raison, monte: false }, options);
  const bas = fiche.reps_min != null ? fiche.reps_min : 0;
  const haut = fiche.reps_max != null ? fiche.reps_max : Infinity;
  const memesReps = Math.max(bas, Math.min(haut, derniere.series[0].reps));

  const occ = occurrences(fiche.nom);
  const maintenant = new Date().toISOString();
  const derniereFaite = (occ.length ? occ[occ.length - 1] : derniere).quand;
  const part = partDeReprise(derniereFaite, maintenant);
  if (part) {
    const depuis = joursEntre(derniereFaite, maintenant);
    const rirPlus = depuis >= PAUSE_LONGUE;
    const baisse = Math.round((1 - part) * 100);
    return resultat(etendre(derniere.series, part), memesReps,
      'Reprise après ' + depuis + ' jours : environ ' + baisse + ' % de moins' + (rirPlus ? ', une répétition en réserve de plus.' : '.'),
      { allege: true, rirPlus, baisse, pause: depuis });
  }

  // La référence était-elle la séance allégée d'une reprise ?
  const i = occ.findIndex((o) => o.quand === derniere.quand);
  if (i > 0 && partDeReprise(occ[i - 1].quand, derniere.quand)) {
    const jour = codeCanonique(derniere.seance && derniere.seance.jour);
    // Le même jour ne vaut que s'il date d'avant cette pause-là, pas d'un
    // programme quitté depuis des mois.
    const derniereAvant = occ[i - 1];
    const memeJour = occ.slice(0, i).reverse().find((o) => codeCanonique(o.seance.jour) === jour);
    const avant = memeJour && (new Date(derniereAvant.quand) - new Date(memeJour.quand)) / 86400000 < PAUSE_COURTE ? memeJour : derniereAvant;
    if (chargeDeReference(avant) > chargeDeReference(derniere)) {
      if (derniere.series.every((s) => s.reps >= bas)) {
        return resultat(etendre(avant.series, 1), bas || memesReps, "Reprise réussie : retour aux charges d'avant la pause.", { repsPartout: true });
      }
      return resultat(etendre(derniere.series, 1), memesReps, 'Reprise : mêmes charges, tenir ' + bas + ' répétitions partout avant de remonter.');
    }
  }

  const age = joursDepuis(derniere.quand);
  if (age >= PAUSE_COURTE || plusLongueInterruption(derniere.quand, maintenant, 'muscu') >= JOURS_INTERRUPTION) {
    return resultat(etendre(derniere.series, 1), memesReps, 'Il y a ' + age + ' jours : mêmes charges, retrouver ' + memesReps + ' répétitions avant de monter.', { pause: age });
  }
  return null;
}

/* Garde-fou de saisie : une charge hors de 0,6 à 1,4 fois la dernière est
   probablement une erreur de frappe ou une autre machine. La référence est
   la série la plus lourde de la dernière fois, comme pour la charge
   suggérée (objectifExercice) : comparée à la première série, une séance
   en pyramide (45 puis 55, 55) faisait suggérer 60 kg et signaler 65 kg
   « contre 45 kg » (remarque du 6 novembre 2026, extension jambes). */
/* Échauffement indicatif (19 novembre 2026, proposition de l'utilisateur :
   10 répétitions à 65 %, 5 à 85 % de la charge de travail, repos court).
   Pratique courante, pas un protocole établi par des essais. Calculé sur
   la charge de la 1re série prévue, arrondi au cran de 2,5 kg ; rien pour
   les tractions (poids du corps) ni sous 15 kg. */
const ECHAUFFEMENT = [{ reps: 10, part: 0.65 }, { reps: 5, part: 0.85 }];
const REPOS_ECHAUFFEMENT = 60;
function echauffementIndicatif(nomExo, chargeTravail) {
  if (!chargeTravail || chargeTravail < 15 || /traction/.test(formeDuNom(nomExo))) return null;
  return {
    series: ECHAUFFEMENT.map((e) => ({ reps: e.reps, charge: Math.max(2.5, Math.round((chargeTravail * e.part) / 2.5) * 2.5) })),
    repos: REPOS_ECHAUFFEMENT,
  };
}

function chargeDeReference(derniere) {
  if (!derniere || !derniere.series.length) return null;
  const charges = derniere.series.map((s) => s.charge).filter((c) => c != null);
  return charges.length ? Math.max(...charges) : null;
}

function chargeAberrante(charge, derniere) {
  if (charge == null || !derniere || !derniere.series.length) return false;
  const ref = chargeDeReference(derniere);
  if (!ref) return false;
  return charge < ref * 0.6 || charge > ref * 1.4;
}

/* Recul de la première série deux séances de suite : la règle écrite pour
   le tirage vertical (voir CLAUDE.md, priorités musculaires), appliquée à
   tous les exercices. */
function reculDouble(nomExo, fiche) {
  const occ = occurrences(nomExo);
  if (occ.length < 3) return null;
  const [a, b, c] = occ.slice(-3);
  const cb = comparerSeries(b.series[0], a.series[0], fiche);
  const cc = comparerSeries(c.series[0], b.series[0], fiche);
  if (cb && cc && cb.sens === 'baisse' && cc.sens === 'baisse') {
    return { dates: [b.quand, c.quand], derniere: c.series[0], avant: a.series[0] };
  }
  return null;
}

/* Jour en retard : plus de 9 jours depuis la dernière séance de ce jour,
   pour un programme hebdomadaire. Fréquence sur 7 semaines : nombre de
   semaines ISO distinctes où le jour a été fait. */
const RETARD_JOURS = 9;
const FENETRE_FREQUENCE_SEMAINES = 7;

function retardDuJour(code) {
  const derniere = derniereSeanceDuJour(code);
  if (!derniere) return null;
  const j = joursDepuis(derniere.fin);
  // Les jours malade ou absent ne comptent pas dans le retard (19 novembre 2026).
  const indispo = joursIndisposDepuis(derniere.fin);
  return { jours: j, indispo, enRetard: j - indispo > RETARD_JOURS, derniere };
}

function frequenceDuJour(code) {
  const limite = Date.now() - FENETRE_FREQUENCE_SEMAINES * 7 * 86400000;
  const semaines = new Set();
  seancesTerminees().forEach((s) => {
    if (codeCanonique(s.jour) !== codeCanonique(code)) return;
    if (new Date(s.fin).getTime() < limite) return;
    const d = new Date(s.fin);
    semaines.add(d.getFullYear() + '-' + semaineIso(d));
  });
  return { faites: semaines.size, sur: FENETRE_FREQUENCE_SEMAINES };
}

/* Espacement minimal entre deux jours qui chargent le même muscle
   prioritaire (Haut max puis Push : 3 jours au moins, décision du
   26 septembre 2026). Les couples sont lus dans le programme : deux jours
   de musculation qui partagent un muscle de priorité 1. */
const ESPACEMENT_MIN_JOURS = 3;
/* Un seul exercice d'écarté (Pull) n'est pas une séance de pectoraux : sans
   ce seuil, la semaine normale avertissait à chaque Pull. */
const ESPACEMENT_SERIES_MIN = 6;
/* Un ordre par programme (23 décembre 2026) : A pectoraux, épaules, dos,
   biceps ; B pectoraux, dos, biceps, épaules. */
const EPAULES = ['deltoide lateral', 'deltoïde latéral', 'deltoide anterieur', 'deltoide posterieur'];
const PRIORITES_MUSCLES = {
  A: ['pectoraux', ...EPAULES, 'grand dorsal', 'biceps', 'triceps', 'quadriceps', 'grand fessier', 'mollets'],
  B: ['pectoraux', 'grand dorsal', 'biceps', ...EPAULES, 'triceps', 'quadriceps', 'grand fessier', 'mollets'],
};
function prioritesMuscles() { return PRIORITES_MUSCLES[blocEnCours().programme] || PRIORITES_MUSCLES.A; }

function avertissementEspacement(code) {
  const jour = jourDe(code);
  if (!jour || jour.type !== 'muscu') return null;
  const prioritaire = prioritesMuscles()[0];
  const charge = (j) => (j.exercices || []).reduce((n, e) => n + (formeDuNom(e.muscle) === prioritaire ? e.series : 0), 0) >= ESPACEMENT_SERIES_MIN;
  if (!charge(jour)) return null;
  for (const autre of programme.jours) {
    if (autre.code === code || autre.type !== 'muscu') continue;
    if (!charge(autre)) continue;
    const derniere = derniereSeanceDuJour(autre.code);
    if (!derniere) continue;
    const ecart = joursDepuis(derniere.fin);
    if (ecart < ESPACEMENT_MIN_JOURS) {
      return { autre, jours: ecart, texte: autre.nom + ' il y a ' + ecart + ' j : garder ' + ESPACEMENT_MIN_JOURS + ' jours entre les deux séances de pectoraux.' };
    }
  }
  return null;
}

/* Volume hebdomadaire par muscle : prescrit (programme) et réalisé
   (séries faites sur les quatre dernières semaines, divisées par quatre). */
function volumeParMuscle() {
  const prescrit = {};
  programme.jours.forEach((j) => (j.exercices || []).forEach((e) => {
    const m = formeDuNom(e.muscle) || 'autre';
    prescrit[m] = (prescrit[m] || 0) + (e.series || 0);
  }));
  const realise = {};
  const limite = Date.now() - 28 * 86400000;
  historique().forEach((s) => {
    if (!s.fin || new Date(s.fin).getTime() < limite) return;
    (s.exercices || []).forEach((e) => {
      const m = formeDuNom(e.muscle) || 'autre';
      realise[m] = (realise[m] || 0) + seriesDeTravail(e).length;
    });
  });
  const muscles = new Set([...Object.keys(prescrit), ...Object.keys(realise)]);
  const priorites = prioritesMuscles();
  return [...muscles].map((m) => ({
    muscle: m, prescrit: prescrit[m] || 0, realise: Math.round(((realise[m] || 0) / 4) * 10) / 10,
    priorite: priorites.indexOf(m),
  })).sort((a, b) => (a.priorite === -1 ? 99 : a.priorite) - (b.priorite === -1 ? 99 : b.priorite));
}

/* Tonnage d'un exercice (somme charge × reps des séries de travail). */
function tonnageDesSeries(series) {
  return (series || []).filter((s) => s.faite && !s.echauffement)
    .reduce((t, s) => t + (s.charge || 0) * (s.reps || 0), 0);
}

/* Phrases d'ouverture de séance : ton de coach, sobre. Celle du jour change
   à chaque séance (index sur l'identifiant), jamais deux fois de suite la
   même. */
const PHRASES_OUVERTURE = [
  'Une série propre vaut mieux que deux bâclées.',
  "L'objectif du jour est écrit : tiens-t'en à la première série.",
  'Le repos fait partie de la séance. Respecte-le.',
  "Même charge que la dernière fois, c'est déjà une séance utile.",
  'Amplitude complète avant tout chiffre.',
  'Note le RIR réel, pas celui que tu voulais.',
  'La progression se juge sur des semaines, pas sur une série.',
  'Échauffe-toi comme si tu allais charger lourd. Tu vas charger lourd.',
  'Un recul noté honnêtement vaut plus qu\'un chiffre arrangé.',
  'Technique d\'abord, charge ensuite, ego nulle part.',
  // Ajouts du 5 novembre 2026, dont quelques-unes avec humour (demande de
  // l'utilisateur). Toutes écrites pour l'application, aucune attribuée.
  "L'ego veut 5 kg de plus. Le RIR veut la vérité.",
  "Si tu peux chanter pendant la série, ce n'était pas RIR 1.",
  'Respire, gaine, pousse. Dans cet ordre.',
  'Téléphone posé entre les séries. Sauf pour cette appli, évidemment.',
  'Le dernier rep moche ne compte pas. Le dernier rep propre, si.',
  'Range tes disques à la fin. Ta réputation en salle en dépend.',
  // Ajouts du 6 novembre 2026, même demande.
  'La première série donne le ton. Donne-lui un bon ton.',
  "Aujourd'hui, l'objectif est simple : battre le toi de la dernière fois, d'une répétition.",
  'Pose le téléphone, prends la barre. Dans cet ordre aussi.',
  "Si la charge te fait peur, c'est qu'elle est bien choisie. Si elle te fait rire, ajoute un disque.",
  "Le chrono de repos n'est pas une suggestion. C'est un contrat.",
  "Un échauffement raté, c'est une première série gâchée. Prends tes cinq minutes.",
  'Concentre-toi sur le muscle, pas sur le voisin de banc.',
  "Pas de héros sur la première série : c'est la dernière qui raconte l'histoire.",
  "Gaine comme si quelqu'un allait te pousser. Personne ne va te pousser. Gaine quand même.",
  "Le bruit de la barre qui retombe n'ajoute aucun kilo au carnet.",
];

/* Phrases de motivation de l'accueil et faits d'entraînement de l'écran de
   démarrage (demande du 4 novembre 2026 : « phrases motivantes et
   intéressantes »). Les faits sont restreints à ce qui est établi par des
   méta-analyses ou des essais contrôlés sur des pratiquants récréatifs ou
   intermédiaires ; aucun chiffre inventé. */
const PHRASES_MOTIVATION = [
  'Tu ne rates pas une séance. Tu la reportes, et le report a un coût.',
  'Le corps ne compte pas les excuses, il compte les séries.',
  'Chaque séance faite est un vote pour la personne que tu deviens.',
  'La charge ne monte pas toute seule : elle monte parce que tu reviens.',
  'Fais la séance moyenne. Les séances moyennes empilées font les progrès.',
  'Personne ne se souvient de la série facile. Fais la difficile proprement.',
  'La motivation est passagère ; la discipline est un rendez-vous tenu.',
  "Tu n'as pas besoin d'être prêt. Tu as besoin d'être là.",
  'Le programme est écrit. Il ne reste plus que toi.',
  'Le muscle se construit entre les séances. La séance, elle, se gagne maintenant.',
  'Une répétition de plus que la dernière fois, c\'est déjà le plan.',
  'Pas de hâte : la surcharge progressive se compte en mois.',
  'Ce que tu notes honnêtement aujourd\'hui, tu le dépasseras demain.',
  'Le repos est un outil, pas une récompense.',
  "L'échauffement est la première série. Ne la saute pas.",
  'La régularité bat l\'intensité ponctuelle, toutes les semaines.',
  // Ajouts du 5 novembre 2026, plusieurs avec humour.
  'Charger la barre prend dix secondes. Trouver une excuse, à peine moins. Charge la barre.',
  'Ta playlist est prête, tes excuses aussi. Choisis la playlist.',
  'Les haltères ne jugent pas. Le miroir, un peu.',
  'Aujourd\'hui on soulève. Demain on négocie avec les escaliers.',
  'Le RIR 0, c\'est comme le piment : un peu relève le plat, partout il le gâche.',
  'Les progrès, c\'est un livret d\'épargne : intérêts lents, mais composés.',
  'La machine à ischios t\'attend. Elle ne l\'avouera jamais, mais elle t\'attend.',
  'Personne n\'a jamais regretté une séance faite. Le canapé, lui, collectionne les regrets.',
  'Un bon carnet d\'entraînement ne ment pas. Il se tait quand tu sautes une séance, c\'est pire.',
  'Les courbatures passent. Le développé couché que tu as rajouté reste.',
  // Ajouts du 6 novembre 2026 (« plus de citations, de motivation et
  // d'humour »). Les citations attribuées sont limitées à des sources
  // vérifiables ; les autres phrases sont écrites pour l'application.
  "« Le fer ne ment jamais. » Henry Rollins, Iron and the Soul. Ton carnet non plus.",
  "« Ce qui ne me tue pas me rend plus fort. » Nietzsche. Il n'avait pas fait ta séance jambes.",
  "« Seuls les disciplinés sont libres. » Eliud Kipchoge, qui court le marathon en moins de deux heures.",
  "« Tout le monde veut être bodybuilder, mais personne ne veut soulever de lourd. » Ronnie Coleman, version polie.",
  "« Light weight, baby ! » Ronnie Coleman, à propos de charges qui ne l'étaient pas.",
  "« Nous sommes ce que nous faisons de manière répétée. » Will Durant, résumant Aristote, à qui on la prête souvent.",
  "Arnold disait que les trois ou quatre dernières répétitions font le muscle. Ton RIR 2 dit que tu n'en es pas loin.",
  'La salle est ouverte, la barre est libre, et ton futur toi prend des notes.',
  "Le meilleur programme est celui que tu suis. Le deuxième meilleur, c'est celui-ci.",
  'Personne ne devient fort en lisant son programme. Même bien imprimé.',
  'Tes muscles ne savent pas quel jour on est. Ils savent seulement si tu es venu.',
  "Les jambes, c'est comme les impôts : on y échappe rarement, et ça se paie en marches d'escalier.",
  'Tu as déjà survécu à cent pour cent de tes séances jambes. Statistique imbattable.',
  "Le canapé t'a fait une offre. Décline poliment.",
  "Il y a deux sortes de séances : celles qu'on fait, et celles qu'on regrette de ne pas avoir faites.",
  "Une bonne séance ne se voit pas dans le miroir ce soir. Elle se voit dans le carnet dans trois mois.",
  'Même les machines ont des jours sans. Toi, tu as un programme.',
  "La sueur, c'est le gras qui pleure. Scientifiquement faux, moralement juste.",
  "Ne compte pas les jours, fais que les séries comptent.",
  "Tu n'es pas fatigué, tu es en pleine adaptation. C'est plus flatteur et c'est vrai.",
];

const FAITS_ENTRAINEMENT = [
  'Le volume hebdomadaire par muscle (nombre de séries dures) est le principal levier de l\'hypertrophie dans les méta-analyses : plus de séries, plus de gains, avec des rendements décroissants.',
  'S\'arrêter à 1 à 3 répétitions de l\'échec donne des gains d\'hypertrophie comparables à l\'échec systématique, pour une fatigue moindre. C\'est ce que code le RIR.',
  'Des charges de 30 % à 85 % du 1RM produisent une hypertrophie similaire si les séries sont menées près de l\'échec. Les charges lourdes restent meilleures pour la force.',
  'Deux séances par muscle et par semaine font au moins aussi bien qu\'une seule à volume égal : la fréquence sert surtout à répartir le volume.',
  'Des repos de 2 à 3 minutes sur les exercices lourds permettent plus de répétitions aux séries suivantes qu\'un repos d\'une minute, et un peu plus d\'hypertrophie.',
  'Le 1RM estimé par la formule d\'Epley perd en fiabilité au-delà de 10 à 12 répétitions : d\'où la règle de fourchette sur les séries longues.',
  'La force progresse d\'abord par adaptation nerveuse : les premières semaines d\'un mouvement nouveau montent vite sans que le muscle ait beaucoup grossi.',
  'L\'amplitude complète, en particulier la position étirée, donne autant ou plus d\'hypertrophie que l\'amplitude partielle raccourcie.',
  'Dormir moins de 6 heures réduit la récupération et la performance en force dès le lendemain ; le sommeil est un paramètre d\'entraînement.',
  'Une semaine de deload planifiée ne fait pas perdre de muscle : la masse musculaire se maintient plusieurs semaines sans entraînement, la force encore plus longtemps.',
  'Les courbatures ne mesurent pas la qualité d\'une séance : elles signalent surtout un geste nouveau ou une phase excentrique inhabituelle.',
  'La protéine autour de 1,6 g par kilo de poids de corps et par jour couvre l\'essentiel du bénéfice pour l\'hypertrophie chez le pratiquant entraîné.',
  'Le tempo contrôlé n\'ajoute pas d\'hypertrophie en soi au-delà d\'une excentrique maîtrisée ; des répétitions de 2 à 8 secondes font aussi bien.',
  'L\'ordre des exercices compte : ce que tu fais en premier progresse le plus. Place en tête la priorité du cycle.',
];

/* Un élément d'une liste choisi par hachage d'une graine (identifiant de
   séance, date), stable d'un rendu à l'autre ; `sel` décorrèle deux listes
   tirées sur la même graine. */
function choixHache(liste, graine, sel) {
  let h = sel || 0;
  for (const c of String(graine)) h = (h * 31 + c.charCodeAt(0)) % 100003;
  return liste[h % liste.length];
}
function phraseOuverture(graine) { return choixHache(PHRASES_OUVERTURE, graine, 0); }
function phraseMotivation(graine) { return choixHache(PHRASES_MOTIVATION, graine, 0); }
function faitEntrainement(graine) { return choixHache(FAITS_ENTRAINEMENT, graine, 7); }

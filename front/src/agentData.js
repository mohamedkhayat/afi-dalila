// What the agent de l'AFI page says and decides, kept apart from its layout: the « à traiter » rules, the explanation of each tab,
// and the guide of what Dalila can do. French only: the page is for AFI's staff.

const unanalysed = (a) => !a.intention && !a.profil && !a.stade && !a.sentiment && !a.besoin

// The overview's « à traiter » list: only what waits for a person, the most urgent first (a broken source makes Dalila answer
// with less; a question she did not understand is a visitor left without an answer).
export function attention({ rappels, analyses, misunderstood, needs, sources, candidates } = {}) {
  const items = [
    rappels && { key: 'rappels', tab: 'rappels', count: rappels.filter((r) => r.statut === 'a_traiter').length, level: 'alerte',
      text: (n) => (n > 1 ? `${n} visiteurs attendent d’être rappelés par un conseiller` : 'Un visiteur attend d’être rappelé par un conseiller') },
    sources && (() => {
      const failed = sources.filter((s) => s.etat === 'échec')
      const kept = failed.length > 0 && failed.every((s) => s.texte_garde)  // Dalila still cites what she read last: less urgent
      return { key: 'sources', tab: 'sources', count: failed.length, level: kept ? 'info' : 'alerte',
        text: (n) => `${n > 1 ? `${n} sources partenaires n\u2019ont` : 'Une source partenaire n\u2019a'} pas pu être relue${n > 1 ? 's' : ''}${kept ? ` : Dalila cite leur dernier texte gardé` : ' : Dalila ne peut pas les citer'}` }
    })(),
    misunderstood && { key: 'mal', tab: 'mal', count: misunderstood.length,
      text: (n) => `${n > 1 ? `${n} questions que Dalila n'a` : 'Une question que Dalila n\'a'} pas comprise${n > 1 ? 's' : ''}` },
    needs && { key: 'besoins', tab: 'besoins', count: needs.length,
      text: (n) => `${n > 1 ? `${n} demandes` : 'Une demande'} sans service ni donnée de l'AFI` },
    analyses && { key: 'analyses', tab: 'analyses', count: analyses.filter(unanalysed).length,
      text: (n) => `${n > 1 ? `${n} conversations ne sont` : 'Une conversation n\'est'} pas encore analysée${n > 1 ? 's' : ''}`, run: true },
    candidates && { key: 'rejetes', tab: 'rejetes', count: candidates.length,
      text: (n) => `${n > 1 ? `${n} apprentissages refusés` : 'Un apprentissage refusé'} par les contrôles automatiques`, level: 'info' },
  ]
  return items.filter((i) => i && i.count > 0)
}

export const isUnanalysed = unanalysed

export const GROUPS = [
  { label: null, tabs: [['apercu', 'Vue d\'ensemble'], ['guide', 'Guide de Dalila']] },
  { label: 'Ce que Dalila apprend', tabs: [['journal', 'Journal'], ['connaissances', 'Connaissances'], ['rejetes', 'Candidats rejetés']] },
  { label: 'Ce que disent les visiteurs', tabs: [['rappels', 'Demandes de rappel'], ['analyses', 'Conversations'], ['besoins', 'Besoins'], ['mal', 'Mal compris']] },
  { label: 'Configuration', tabs: [['sources', 'Sources'], ['reglages', 'Réglages']] },
]

// one line under each tab's title: what it is, and when to act
export const TAB_INFO = {
  journal: { title: 'Journal des apprentissages', lede: 'Chaque connaissance que Dalila a publiée seule après les contrôles automatiques, avec sa raison et sa source. Annulez une version si elle est fausse : la réponse suivante ne l\'utilise plus.',
    empty: 'Dalila n\'a encore rien publié. Elle apprend des conversations (un mot que plusieurs visiteurs emploient, une question répétée) et ne publie qu\'après des contrôles : pas de chiffre, une source, une ontologie cohérente.' },
  connaissances: { title: 'Connaissances', lede: 'Ce que Dalila sait en plus de l\'ontologie et des données de l\'AFI : synonymes (« maasra zit » = huilerie), concepts, courtes connaissances sourcées. Ajoutez-en, désactivez-en, ou revenez à une version.',
    empty: 'Aucune connaissance ajoutée pour le moment. Ajoutez un synonyme quand un visiteur emploie un mot que Dalila ne relie pas au bon concept.' },
  rejetes: { title: 'Candidats rejetés', lede: 'Ce que Dalila a voulu apprendre et que les contrôles automatiques ont refusé, avec le contrôle échoué. Rien à faire, sauf si un refus vous semble injuste : ajoutez-le alors vous-même dans Connaissances.',
    empty: 'Aucun candidat refusé : tout ce que Dalila a proposé a passé les contrôles, ou elle n\'a rien proposé.' },
  rappels: { title: 'Demandes de rappel', lede: 'Les visiteurs qui ont demandé à être rappelés par un conseiller de l\'AFI. Dalila a écrit le résumé, le visiteur l\'a relu et envoyé avec ses coordonnées et son accord. Rappelez-le, puis marquez la demande comme traitée.',
    empty: 'Aucune demande de rappel. Dalila en propose une quand un visiteur veut parler à une personne ou quand sa question la dépasse.' },
  analyses: { title: 'Conversations', lede: 'Chaque conversation, analysée par le modèle juge : profil du visiteur, intention, stade du projet, sentiment, besoin et questions restées sans réponse. « Lire » ouvre la conversation elle-même : questions et réponses (anonymisées), étapes de Dalila, avis du visiteur.',
    empty: 'Aucune conversation pour le moment. Elles apparaissent ici dès qu\'un visiteur a parlé à Dalila.' },
  besoins: { title: 'Besoins non couverts', lede: 'Ce que des visiteurs ont demandé et qu\'aucun service ni aucune donnée de l\'AFI ne couvre : Dalila leur a donné le contact de l\'AFI. C\'est la liste des services à créer.',
    empty: 'Aucun besoin non couvert : chaque demande a trouvé un service ou une donnée.' },
  mal: { title: 'Questions mal comprises', lede: 'Les questions où Dalila n\'a pas su quoi faire, avec la langue et l\'écriture (arabe, arabizi, latin). Une question qui revient appelle un synonyme ou une source.',
    empty: 'Dalila a compris toutes les questions reçues.' },
  sources: { title: 'Sources partenaires', lede: 'Les pages des partenaires (TIA, APII, APIA, FIPA…) que Dalila lit et cite avec leur lien. Elle ne lit que ces adresses. Quand un site ne répond pas, Dalila continue de citer le dernier texte gardé ; elle réessaie à chaque relecture. Relisez-les après une mise à jour d\'un site.',
    empty: 'Aucune source : Dalila ne répond alors qu\'avec les données de l\'AFI.' },
  reglages: { title: 'Réglages', lede: 'Le modèle, la voix et les langues que Dalila propose aux visiteurs. Ils s\'appliquent sans redémarrer.', empty: '' },
}

export const LANG_NAMES = { fr: 'Français', en: 'English', ar: 'Arabe', tn: 'Tunisien', dz: 'Algérien', ly: 'Libyen', de: 'Deutsch', tr: 'Türkçe' }
export const SCRIPT_NAMES = { arabic: 'écriture arabe', arabizi: 'arabizi', latin: 'écriture latine' }

// The guide: what Dalila does for a visitor, each with a question to try on the map. Kept to what is built and tested.
export const CAPABILITIES = [
  { icon: 'search', title: 'Recommander un lot, et dire pourquoi', text: 'Pour un projet décrit en mots simples, propose le meilleur lot de chaque zone adaptée avec ses raisons : ce que dit le cahier des charges, surface, prix, distance au port ou à l\'autoroute, zone de développement régional. Une zone qui interdit l\'activité n\'est jamais proposée. Chaque chiffre vient de la base de l\'AFI.',
    try: 'Je veux créer une unité de transformation d\'huile d\'olive, environ 3000 m² près de Sfax' },
  { icon: 'file', title: 'Lire le cahier des charges', text: 'Dit si une activité est autorisée, sous conditions ou interdite dans une zone, avec la sous-zone, l\'article et la page du cahier. Le texte est cité, jamais inventé.',
    try: 'Est-ce que je peux installer une huilerie à Korba ?' },
  { icon: 'steps', title: 'Expliquer pourquoi', text: 'Pour un projet ou un secteur, montre le chemin : l\'organisme dont il relève, les commodités utiles et les zones les plus proches.',
    try: 'J\'ai un projet de pêche, à qui m\'adresser ?' },
  { icon: 'chat', title: 'Guider vers le bon service de l\'AFI', text: 'Pose les questions utiles une à une, puis donne la fiche du service : conditions, étapes, pièces, frais, lieu de dépôt.',
    try: 'La banque me demande un papier pour mon prêt, que faut-il ?' },
  { icon: 'plot', title: 'Comparer lots et régions, suivre des lots', text: 'Compare 2 à 4 lots côte à côte (à emporter sur le téléphone par un QR code) ou des gouvernorats : lots libres, prix, zones de développement régional. Pour un promoteur connecté : favoris et alertes quand un lot qui lui convient se libère.',
    try: 'Préviens-moi si un lot de 3000 m² se libère à Sousse' },
  { icon: 'pencil', title: 'Étudier un projet, préparer et vérifier un dossier', text: 'Mène une étude de projet en dix questions et en fait un PDF ; prépare le brouillon d\'une demande d\'acquisition, que le promoteur confirme lui-même ; dans Mon espace, montre la fiche de dépôt du cas du lot et vérifie quelles pièces du dossier manquent.',
    try: 'Préparez ma demande pour le lot 3 de Ras El Morj Monastir' },
  { icon: 'globe', title: 'Parler la langue du visiteur', text: 'Français, arabe, tunisien (en arabe ou en arabizi), algérien, libyen, anglais, allemand, turc. À l\'écrit et à la voix : dictée, conversation, lecture des réponses.',
    try: 'نحب أرض باش نحل معصرة زيت قريب من نابل' },
  { icon: 'chat', title: 'Passer la main à un conseiller', text: 'Quand le visiteur veut parler à une personne ou que la question la dépasse, Dalila résume la conversation ; le visiteur relit, ajoute ses coordonnées et l\'envoie lui-même. La demande arrive dans « Demandes de rappel ».',
    try: 'Je voudrais parler à un conseiller de l\'AFI' },
  { icon: 'link', title: 'Citer les partenaires', text: 'Cherche dans les pages des sources partenaires (TIA, APII, APIA, FIPA) et donne le lien du passage. Un document joint par le visiteur (plan d\'affaires, scan) est lu pour la conversation seulement.',
    try: 'Quelles incitations pour un nouveau promoteur agricole ?' },
]

export const NEVER = [
  'Elle n\'écrit jamais un prix, une surface, des frais ou une distance qu\'un outil n\'a pas donné dans la même réponse.',
  'Elle ne dépose jamais une demande ni une procédure : le promoteur confirme lui-même.',
  'Elle ne nomme jamais le titulaire d\'un lot ni une personne.',
  'Elle ne cite un article de cahier des charges comme texte vérifié qu\'après la vérification d\'une personne.',
  'Elle ne lit que les sources listées ici, et refuse ce qui sort du foncier industriel et de l\'investissement.',
  'Elle n\'envoie jamais les coordonnées d\'un visiteur sans son accord coché.',
]

export const LEARNING_STEPS = [
  ['Les conversations', 'Les visiteurs parlent à Dalila ; leurs avis (pouce levé ou baissé) et ce qu\'elle n\'a pas compris sont gardés.'],
  ['Les candidats', 'Un mot employé par plusieurs visiteurs, une question qui revient deviennent des candidats à apprendre.'],
  ['Les contrôles', 'Chaque candidat passe des contrôles automatiques : pas de chiffre, une source, cohérent avec l\'ontologie. Un refus va dans « Candidats rejetés ».'],
  ['La publication', 'Ce qui passe est publié seul, en une nouvelle version, et noté dans le « Journal ».'],
  ['Votre contrôle', 'Vous annulez une version, désactivez une connaissance ou revenez en arrière : la réponse suivante en tient compte.'],
]

// why a partner source failed, as the agent de l'AFI reads it; the raw error stays for the tooltip
const CAUSES = { delai: 'Le site ne répond pas', injoignable: 'Site injoignable', introuvable: 'Page introuvable', erreur_site: 'Erreur du site',
  page_vide: 'Page vide', refusee: 'Adresse refusée', autre: 'Lecture impossible' }
export function sourceState(r) {
  if (r.etat === 'ok') return { label: 'ok', tone: 'ok', detail: null }
  if (r.etat !== 'échec') return { label: r.etat, tone: 'off', detail: null }
  return { label: CAUSES[r.cause] || CAUSES.autre, tone: 'warn', detail: r.erreur || null }
}

// Dalila's answer as the agent de l'AFI reads it: the names behind her tags, the choices she offered, a PDF's label
export function plain(text) {
  return String(text || '').replace(/^#{1,6}\s+/gm, '').replace(/\*\*(.+?)\*\*|__(.+?)__/g, (_, a, b) => a ?? b).replace(/\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]/g, (_, kind, body) => {
    if (kind === 'CHOIX') return `(choix : ${body.split('|').map((x) => x.trim()).filter(Boolean).join(' · ')})`
    if (kind === 'PDF') {
      if (body.includes('|')) return body.split('|').pop().trim() || 'PDF'
      const last = body.slice(body.lastIndexOf(':') + 1)
      return last && !last.includes('/') ? last.trim() : 'PDF'
    }
    const i = body.indexOf(':')
    return i >= 0 ? body.slice(i + 1).trim() : `${kind.toLowerCase()} ${body.trim()}`
  })
}

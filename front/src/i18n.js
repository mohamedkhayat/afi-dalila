export const LANGS = { fr: 'Français', en: 'English', ar: 'العربية' }
export const RTL = new Set(['ar'])

const S = {
  fr: {
    title: 'Carte des zones industrielles', agentLink: "Agent de l'AFI", askDalila: 'Demander à Dalila', open: 'Ouvrir Dalila', close: 'Fermer',
    welcome: 'Bonjour, je suis Dalila. Je vous aide à trouver un lot, vérifier ce que votre activité peut y faire et préparer vos démarches.',
    placeholder: 'Écrivez ou dictez votre question…', send: 'Envoyer', mic: 'Dicter', micStop: 'Arrêter', speak: 'Lecture à voix haute', speakOn: 'Lecture activée', speakOff: 'Lecture désactivée',
    thinking: 'Dalila réfléchit', unavailable: 'Dalila est momentanément indisponible.', network: 'Connexion perdue.', retry: 'Réessayer',
    voiceDown: 'La voix est indisponible, vous pouvez écrire votre question.', consentTitle: 'Utiliser le micro ?',
    consentBody: "Votre voix est transformée en texte sur nos serveurs, puis oubliée : l'audio n'est jamais conservé. Vous pouvez relire et corriger le texte avant de l'envoyer.",
    allow: 'Autoriser', notNow: 'Pas maintenant', transcript: 'Texte reconnu (modifiable)', notice: 'Note',
    zone: 'Zone', lot: 'Lot', pdf: 'Document', lots: 'lots', free: 'disponibles', noFree: 'Aucun lot disponible pour le moment.', contact: "Contacter l'AFI",
    surface: 'Surface', price: 'Prix au m²', total: 'Prix total', sousZone: 'Sous-zone', commodites: 'À proximité', services: 'Services', cahier: 'Cahier des charges',
    zdr: 'Zone de développement régional', legend: 'Statut des lots', ofLot: 'à propos du lot',
    status: { disponible: 'Disponible', 'non disponible': 'Non disponible', 'réservé': 'Réservé', 'aux enchères': 'Aux enchères', 'attribué': 'Attribué' },
    ask: ['نحب أرض باش نحل معصرة زيت قريب من نابل', "Je cherche un lot de 3000 m² près d'un port, le moins cher possible", "La banque me demande un papier pour mon prêt, que faut-il ?"],
    aboutLot: (n) => `Parle-moi du lot ${n}`, aboutZone: (n) => `Parle-moi de la zone ${n}`,
  },
  en: {
    title: 'Industrial zones map', agentLink: 'AFI agent', askDalila: 'Ask Dalila', open: 'Open Dalila', close: 'Close',
    welcome: 'Hello, I am Dalila. I help you find a lot, check what your activity can do there and prepare your procedures.',
    placeholder: 'Type or dictate your question…', send: 'Send', mic: 'Dictate', micStop: 'Stop', speak: 'Read aloud', speakOn: 'Reading on', speakOff: 'Reading off',
    thinking: 'Dalila is thinking', unavailable: 'Dalila is temporarily unavailable.', network: 'Connection lost.', retry: 'Try again',
    voiceDown: 'Voice is unavailable, you can type your question.', consentTitle: 'Use the microphone?',
    consentBody: 'Your voice is turned into text on our servers, then forgotten: audio is never kept. You can read and edit the text before sending it.',
    allow: 'Allow', notNow: 'Not now', transcript: 'Recognised text (editable)', notice: 'Note',
    zone: 'Zone', lot: 'Lot', pdf: 'Document', lots: 'lots', free: 'available', noFree: 'No lot available right now.', contact: 'Contact the AFI',
    surface: 'Surface', price: 'Price per m²', total: 'Total price', sousZone: 'Sub-zone', commodites: 'Nearby', services: 'Services', cahier: 'Specifications',
    zdr: 'Regional development zone', legend: 'Lot status', ofLot: 'about lot',
    status: { disponible: 'Available', 'non disponible': 'Not available', 'réservé': 'Reserved', 'aux enchères': 'Auction', 'attribué': 'Allocated' },
    ask: ['نحب أرض باش نحل معصرة زيت قريب من نابل', "I'm looking for a 3000 m² lot near a port, as cheap as possible", 'My bank asks me for a paper for my loan, what do I need?'],
    aboutLot: (n) => `Tell me about lot ${n}`, aboutZone: (n) => `Tell me about zone ${n}`,
  },
  ar: {
    title: 'خريطة المناطق الصناعية', agentLink: 'عون الوكالة', askDalila: 'اسأل دليلة', open: 'افتح دليلة', close: 'إغلاق',
    welcome: 'مرحبا، أنا دليلة. نعاونك تلقى قطعة أرض، تتأكد من نشاطك مسموح فيها وتحضّر إجراءاتك.',
    placeholder: 'اكتب أو أملِ سؤالك…', send: 'إرسال', mic: 'إملاء', micStop: 'إيقاف', speak: 'القراءة بصوت عال', speakOn: 'القراءة مفعلة', speakOff: 'القراءة متوقفة',
    thinking: 'دليلة تفكر', unavailable: 'دليلة غير متاحة حاليا.', network: 'انقطع الاتصال.', retry: 'أعد المحاولة',
    voiceDown: 'الصوت غير متاح، يمكنك كتابة سؤالك.', consentTitle: 'استعمال الميكروفون؟',
    consentBody: 'يتحول صوتك إلى نص على خوادمنا ثم يُنسى: لا يتم الاحتفاظ بالتسجيل أبدا. يمكنك قراءة النص وتعديله قبل الإرسال.',
    allow: 'السماح', notNow: 'ليس الآن', transcript: 'النص المعروف (قابل للتعديل)', notice: 'ملاحظة',
    zone: 'منطقة', lot: 'قطعة', pdf: 'وثيقة', lots: 'قطع', free: 'متاحة', noFree: 'لا توجد قطع متاحة حاليا.', contact: 'اتصل بالوكالة',
    surface: 'المساحة', price: 'السعر للمتر المربع', total: 'السعر الجملي', sousZone: 'المنطقة الفرعية', commodites: 'في الجوار', services: 'الخدمات', cahier: 'كراس الشروط',
    zdr: 'منطقة تنمية جهوية', legend: 'حالة القطع', ofLot: 'حول القطعة',
    status: { disponible: 'متاحة', 'non disponible': 'غير متاحة', 'réservé': 'محجوزة', 'aux enchères': 'بالمزاد', 'attribué': 'مسندة' },
    ask: ['نحب أرض باش نحل معصرة زيت قريب من نابل', 'نبحث عن قطعة 3000 م² قريبة من ميناء وبأرخص سعر', 'البنك يطلب مني وثيقة للقرض، شنو لازم؟'],
    aboutLot: (n) => `حدثني عن القطعة ${n}`, aboutZone: (n) => `حدثني عن المنطقة ${n}`,
  },
}
export const t = (lang) => S[lang] || S.fr
export const commoditeLabel = { route: 'Route nationale', otc: 'OTC', port: 'Port', aeroport: 'Aéroport', autoroute: 'Autoroute', gare: 'Gare', gaz: 'Gaz', fibre: 'Fibre', assainissement: 'Assainissement' }

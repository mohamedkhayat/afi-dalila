// Words for the advice cards (recommendation, regions, call-back, « comment la déposer »). Every figure comes from the tool's result.
const nf = new Intl.NumberFormat('fr-FR')
export const n = (v) => (v == null ? '—' : nf.format(v))

const COMMODITE = {
  fr: { port: 'Port', aeroport: 'Aéroport', autoroute: 'Autoroute', gare: 'Gare', gaz: 'Gaz', fibre: 'Fibre optique', assainissement: 'Assainissement' },
  en: { port: 'Port', aeroport: 'Airport', autoroute: 'Highway', gare: 'Station', gaz: 'Gas', fibre: 'Fibre', assainissement: 'Sanitation' },
  ar: { port: 'ميناء', aeroport: 'مطار', autoroute: 'طريق سيارة', gare: 'محطة', gaz: 'غاز', fibre: 'ألياف بصرية', assainissement: 'تطهير' },
}

export const A = {
  fr: {
    lot: 'Lot', src: 'Source : base de l’AFI (lots, prix, commodités), cahiers des charges, ontologie des secteurs.', srcRegions: 'Source : base de l’AFI (zones, lots, prix).',
    zdrNote: 'En zone de développement régional, l’aide de l’État (APII) est déduite du prix du terrain ; son montant se confirme auprès de l’APII.', unverified: 'Fiche de l’AFI pas encore vérifiée par une personne : à confirmer avec l’AFI.',
    reco: 'Lots recommandés', recoFor: (s) => `pour : ${s}`, why: 'Pourquoi ce lot', open: 'Voir sur la carte', ask: 'Préparer ma demande', askText: (num, zone) => `Préparez ma demande pour le lot ${num} de ${zone}`,
    outside: 'Aucun lot ne convenait dans la région demandée : voici les meilleurs ailleurs.',
    regle: { autorisee: 'Activité autorisée par le cahier des charges', sous_conditions: 'Activité autorisée sous conditions par le cahier des charges',
      inconnu: 'Le cahier des charges ne dit rien de cette activité : à confirmer avec l’AFI' },
    page: 'p.', km: (t, d, nom) => `${t} à ${n(d)} km${nom ? ` (${nom})` : ''}`, unknown: (t) => `${t} : distance inconnue`,
    surface: (v, ok) => `Surface : ${n(v)} m²${ok ? ', proche de votre besoin' : ''}`, prix: (m2, tot) => `${n(m2)} DT/m² · total ${n(tot)} DT`,
    zdr: 'Zone de développement régional : l’aide de l’État réduit le prix du terrain',
    regions: 'Comparaison des régions', gouv: 'Gouvernorat', lots: 'Lots libres', prixCol: 'Prix / m²', biggest: 'Plus grand lot', zdrCol: 'ZDR', allow: 'Zones qui autorisent', yes: 'oui', no: 'non',
    rappel: 'Être rappelé par un conseiller de l’AFI', rappelIntro: 'Dalila a résumé votre demande. Relisez-la, corrigez-la si besoin, puis indiquez comment vous joindre.',
    resume: 'Résumé pour le conseiller', questions: 'Questions restées sans réponse', contact: 'Téléphone ou e-mail',
    consent: 'J’accepte que l’AFI reçoive ce résumé et mes coordonnées pour me rappeler.', send: 'Envoyer au conseiller',
    sent: 'Envoyé. Un conseiller de l’AFI vous rappellera.', needConsent: 'Cochez la case pour envoyer.', sendError: 'Envoi impossible pour le moment.',
    count: (n, p) => `${n} pièces à réunir${p ? ` · ${p} montants à payer` : ''}`, checkShort: 'Vérifier mes documents', hintShort: 'PDF, photo ou texte, 6 au plus. Rien n’est gardé.',
    conditionsN: (n) => `Conditions de l’AFI${n ? ` (${n})` : ''}`, rappelShort: 'Être rappelé par un conseiller',
    depot: 'Comment la déposer', depotCase: { zdr: 'Zone de développement régional', littoral_grand_tunis: 'Littoral et Grand Tunis' },
    conditions: 'Conditions', etapes: 'Étapes', lieu: 'Où déposer', frais: 'Frais', pieces: 'Pièces à fournir', paiement: 'À payer', fiche: 'Fiche officielle de l’AFI',
    verbatim: 'Texte de la fiche de l’AFI, sans modification.', check: 'Vérifier mon dossier',
    checkIntro: 'Choisissez vos documents (PDF, photo ou texte, 6 au plus) : Dalila dit quelles pièces sont là et lesquelles manquent. Rien n’est gardé.',
    choose: 'Choisir mes documents', checking: 'Vérification…', fourni: 'Fourni', manquant: 'Manquant', a_payer: 'À payer',
    summary: (f, m) => `${f} pièce(s) reconnue(s), ${m} manquante(s)`, unread: 'Non lus', unmatched: 'Documents non rattachés à une pièce',
    checkError: 'Vérification impossible pour le moment.',
  },
  en: {
    lot: 'Plot', src: 'Source: AFI database (plots, prices, facilities), zone specifications, sector ontology.', srcRegions: 'Source: AFI database (zones, plots, prices).',
    zdrNote: 'In a regional development zone, the State’s aid (APII) is deducted from the land price; the amount is confirmed by the APII.', unverified: 'AFI sheet not yet checked by a person: to confirm with the AFI.',
    reco: 'Recommended plots', recoFor: (s) => `for: ${s}`, why: 'Why this plot', open: 'Show on the map', ask: 'Prepare my request', askText: (num, zone) => `Prepare my request for plot ${num} in ${zone}`,
    outside: 'No plot suited the region asked for: here are the best elsewhere.',
    regle: { autorisee: 'Activity allowed by the zone’s specifications', sous_conditions: 'Activity allowed under conditions by the zone’s specifications',
      inconnu: 'The zone’s specifications say nothing about this activity: to confirm with the AFI' },
    page: 'p.', km: (t, d, nom) => `${t} ${n(d)} km away${nom ? ` (${nom})` : ''}`, unknown: (t) => `${t}: distance unknown`,
    surface: (v, ok) => `Area: ${n(v)} m²${ok ? ', close to your need' : ''}`, prix: (m2, tot) => `${n(m2)} TND/m² · total ${n(tot)} TND`,
    zdr: 'Regional development zone: the State’s aid lowers the land price',
    regions: 'Regions compared', gouv: 'Governorate', lots: 'Free plots', prixCol: 'Price / m²', biggest: 'Largest plot', zdrCol: 'ZDR', allow: 'Zones allowing it', yes: 'yes', no: 'no',
    rappel: 'Get a call back from an AFI adviser', rappelIntro: 'Dalila summarised your request. Read it, correct it if needed, then say how to reach you.',
    resume: 'Summary for the adviser', questions: 'Questions left unanswered', contact: 'Phone or e-mail',
    consent: 'I agree that the AFI receives this summary and my contact details to call me back.', send: 'Send to the adviser',
    sent: 'Sent. An AFI adviser will call you back.', needConsent: 'Tick the box to send.', sendError: 'Could not send it right now.',
    count: (n, p) => `${n} documents to gather${p ? ` · ${p} amounts to pay` : ''}`, checkShort: 'Check my documents', hintShort: 'PDF, photo or text, 6 at most. Nothing is kept.',
    conditionsN: (n) => `AFI’s conditions${n ? ` (${n})` : ''}`, rappelShort: 'Get a call back',
    depot: 'How to file it', depotCase: { zdr: 'Regional development zone', littoral_grand_tunis: 'Coast and Greater Tunis' },
    conditions: 'Conditions', etapes: 'Steps', lieu: 'Where to file', frais: 'Fees', pieces: 'Documents to provide', paiement: 'To pay', fiche: 'AFI’s official sheet',
    verbatim: 'Text of AFI’s sheet, unchanged (in French).', check: 'Check my file',
    checkIntro: 'Choose your documents (PDF, photo or text, 6 at most): Dalila says which ones are there and which are missing. Nothing is kept.',
    choose: 'Choose my documents', checking: 'Checking…', fourni: 'Provided', manquant: 'Missing', a_payer: 'To pay',
    summary: (f, m) => `${f} document(s) recognised, ${m} missing`, unread: 'Not read', unmatched: 'Documents not matched to any item',
    checkError: 'Could not check right now.',
  },
  ar: {
    lot: 'قطعة', src: 'المصدر: قاعدة بيانات الوكالة (القطع، الأسعار، المرافق)، كراسات الشروط، أنطولوجيا القطاعات.', srcRegions: 'المصدر: قاعدة بيانات الوكالة (المناطق، القطع، الأسعار).',
    zdrNote: 'في مناطق التنمية الجهوية تُخصم منحة الدولة (وكالة النهوض بالصناعة والتجديد) من سعر الأرض؛ ويُؤكَّد مبلغها لدى الوكالة.', unverified: 'بطاقة الوكالة لم يتحقق منها شخص بعد: يجب التأكد مع الوكالة.',
    reco: 'قطع مقترحة', recoFor: (s) => `لـ: ${s}`, why: 'لماذا هذه القطعة', open: 'عرض على الخريطة', ask: 'تحضير طلبي', askText: (num, zone) => `حضّر طلبي للقطعة ${num} في ${zone}`,
    outside: 'لا توجد قطعة مناسبة في الجهة المطلوبة: هذه أفضل القطع في جهات أخرى.',
    regle: { autorisee: 'النشاط مسموح به في كراس الشروط', sous_conditions: 'النشاط مسموح به بشروط في كراس الشروط', inconnu: 'كراس الشروط لا يذكر هذا النشاط: يجب التأكد مع الوكالة' },
    page: 'ص.', km: (t, d, nom) => `${t} على بعد ${n(d)} كم${nom ? ` (${nom})` : ''}`, unknown: (t) => `${t}: المسافة غير معروفة`,
    surface: (v, ok) => `المساحة: ${n(v)} م²${ok ? '، قريبة من حاجتك' : ''}`, prix: (m2, tot) => `${n(m2)} د/م² · المجموع ${n(tot)} د`,
    zdr: 'منطقة تنمية جهوية: منحة الدولة تخفّض سعر الأرض',
    regions: 'مقارنة الجهات', gouv: 'الولاية', lots: 'قطع متاحة', prixCol: 'السعر / م²', biggest: 'أكبر قطعة', zdrCol: 'تنمية جهوية', allow: 'مناطق تسمح بالنشاط', yes: 'نعم', no: 'لا',
    rappel: 'طلب اتصال من مستشار الوكالة', rappelIntro: 'لخّصت دليلة طلبك. اقرأه وصحّحه إن لزم، ثم اذكر كيف يمكن الاتصال بك.',
    resume: 'ملخص للمستشار', questions: 'أسئلة بقيت دون جواب', contact: 'الهاتف أو البريد الإلكتروني',
    consent: 'أوافق على أن تتلقى الوكالة هذا الملخص ومعطيات الاتصال بي.', send: 'إرسال إلى المستشار',
    sent: 'تم الإرسال. سيتصل بك مستشار من الوكالة.', needConsent: 'ضع علامة في الخانة للإرسال.', sendError: 'تعذّر الإرسال حاليًا.',
    count: (n, p) => `${n} وثيقة يجب جمعها${p ? ` · ${p} مبالغ للدفع` : ''}`, checkShort: 'التحقق من وثائقي', hintShort: 'PDF أو صورة أو نص، 6 على الأكثر. لا يُحفظ شيء.',
    conditionsN: (n) => `شروط الوكالة${n ? ` (${n})` : ''}`, rappelShort: 'طلب اتصال من مستشار',
    depot: 'كيف تودعه', depotCase: { zdr: 'منطقة تنمية جهوية', littoral_grand_tunis: 'الشريط الساحلي وتونس الكبرى' },
    conditions: 'الشروط', etapes: 'المراحل', lieu: 'مكان الإيداع', frais: 'المعاليم', pieces: 'الوثائق المطلوبة', paiement: 'للدفع', fiche: 'البطاقة الرسمية للوكالة',
    verbatim: 'نص بطاقة الوكالة دون تغيير (بالفرنسية).', check: 'التحقق من ملفي',
    checkIntro: 'اختر وثائقك (PDF أو صورة أو نص، 6 على الأكثر): تقول دليلة أي الوثائق موجودة وأيها ناقصة. لا يُحفظ شيء.',
    choose: 'اختيار وثائقي', checking: 'جارٍ التحقق…', fourni: 'موجودة', manquant: 'ناقصة', a_payer: 'للدفع',
    summary: (f, m) => `${f} وثيقة معروفة، ${m} ناقصة`, unread: 'لم تُقرأ', unmatched: 'وثائق غير مرتبطة بأي عنصر',
    checkError: 'تعذّر التحقق حاليًا.',
  },
}
export const a = (lang) => A[lang] || A.fr
export const commodite = (t, lang) => (COMMODITE[lang] || COMMODITE.fr)[t] || t

// one reason of `recommander_lots` as a sentence; the figures are the tool's
export function reasonText(r, lang) {
  const s = a(lang)
  if (r.critere === 'regle') {
    const where = [r.sous_zone, r.article, r.page != null ? `${s.page} ${r.page}` : null].filter(Boolean).join(', ')
    return `${s.regle[r.etat] || s.regle.inconnu}${r.etat !== 'inconnu' && where ? ` (${where})` : ''}`
  }
  if (r.critere === 'commodite') return r.etat === 'inconnu' ? s.unknown(commodite(r.type, lang)) : s.km(commodite(r.type, lang), r.distance_km, r.nom)
  if (r.critere === 'surface') return s.surface(r.surface_m2, r.etat === 'ok')
  if (r.critere === 'prix') return s.prix(r.prix_m2, r.prix_total)
  if (r.critere === 'zdr') return s.zdr
  return ''
}

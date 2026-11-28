import re, sys, collections
# (id, label_fr, label_ar, keywords) — first match wins, so specific before general
SECTEURS = [
 ("dattes", "Dattes : conditionnement et export", "تكييف وتصدير التمور", r"تمور|التمر|الواحة"),
 ("huiles", "Huile d'olive et huiles végétales", "زيت الزيتون والزيوت النباتية", r"زيت|زيوت|معصرة|الدهن"),
 ("mer", "Produits de la mer", "منتوجات البحر", r"البحر|أسماك|الأسماك|الجنبري|crevettes|التن|السردين|القشريات"),
 ("viandes", "Viandes et volailles", "اللحوم والدواجن", r"مذبح|مسلخ|دواجن|الدواجن|لحوم|دجاج"),
 ("lait", "Lait et fromages", "الحليب والأجبان", r"أجبان|الأجبان|الحليب"),
 ("aliments_animaux", "Aliments pour animaux", "الأعلاف", r"علف|أعلاف|الأعلاف|العلف|أغذية حيوانات|الحيوانية|للحيوانات|بروتينات حيوانية"),
 ("fruits_legumes", "Fruits, légumes et conserves", "الخضر والغلال والمصبرات", r"\bالغلال|\bغلال|\bالخضر|خضار|زيتون الطاولة|مخللات|عصائر|الفواكه"),
 ("cereales_confiserie", "Céréales, biscuiterie, confiserie, café et épices", "الحبوب والحلويات والقهوة والتوابل", r"القمح|بسكويت|البسكويت|حلويات|الحلويات|شكلاطة|الكاكاو|القهوة|التوابل|البهارات|المشروبات|الثلج الغذائي|مواد غذائية|المواد الغذائية|منتوجات غذائية|ثلج"),
 ("froid_stockage", "Stockage, froid et distribution", "الخزن والتبريد والتوزيع", r"تبريد|خزن|تخزين|مستودع|توزيع|تعبئة|تكييس|المنتوجات الفلاحية|المواد الفلاحية|المواد الزراعية"),
 ("pharma_medical", "Pharmacie, dispositifs médicaux et cosmétiques", "الأدوية والمستلزمات الطبية والتجميل", r"أدوية|الأدوية|طبية|طبي|صيدلية|تصفية الدم|المكملات|مكملات|العدسات|الإسنان|التجميل|المستخلصات"),
 ("recyclage", "Recyclage et traitement des déchets", "الرسكلة ومعالجة النفايات", r"رسكلة|نفايات|النفايات|فضلات|الفضلات|مخلفات|تثمين|تدوير|فواضل|البطاريات|خراطيش"),
 ("plasturgie", "Plasturgie et caoutchouc", "البلاستيك والمطاط", r"بلاستيك|البلاستيك|اليلاستيك|اللدائن|المطاط|قنوات الري|الأنابيب|stretch|الخزانات|مكانس|الأكياس"),
 ("chimie", "Chimie : détergents, peintures, engrais", "الكيمياء", r"كيمي|الكيمياوية|الصودا|soude|تنظيف|المنظفات|الطلاء|الأسمدة|المبيدات|التشحيم|حبر|الإيتانول|الولاعات"),
 ("energie", "Énergie et gaz", "الطاقة والغاز", r"الغاز|الطاقة الشمسية|الشمسية|الكهروضوئية|وقود|الفحم"),
 ("auto", "Composants automobiles", "مكونات السيارات", r"السيارات|للسيارات|cables automobile|الحافلات|الشاحنات|العربات|الدراجات"),
 ("electrique", "Électrique, électronique et électroménager", "الكهرباء والإلكترونيك والأجهزة المنزلية", r"كهرب|الكتروني|ألكترومنزلية|إلكترون|الإلكترونية|ألكترون|كهرومنزلية|الكهرومنزلية|التبريد وتكييف|إعلامية|التلفاز|الضفائر|الكوابل|الموصلات|الدوائر"),
 ("marbre_ceramique", "Marbre, pierre et céramique", "الرخام والحجارة والخزف", r"رخام|الرخام|القرانيت|كوارتز|السيراميك|الخزف|الصحون|الرمل"),
 ("materiaux", "Matériaux de construction : béton, ciment", "مواد البناء", r"خرسان|الخرسانة|الإسمنت|إسمنت|البلوك|الكلنكر|مواد البناء|مواد إنشائية|قوالب بناء|حديد البناء|الهندسة المدنية|الفيتورة"),
 ("metallurgie", "Métallurgie et constructions métalliques", "المعادن والهياكل المعدنية", r"معدن|المعادن|المعدنية|حديد|الحديد|الألمنيوم|الألومنيوم|الالمنيوم|الأليمنيوم|سباكة|حدادة|لحام|الأسلاك|السلاسل"),
 ("bois", "Bois et ameublement", "الخشب والأثاث", r"خشب|الخشب|أثاث|الأثاث|اثاث|الاثاث|موبيليا|الموبيليا|نجارة|تأثيث|ستتائر"),
 ("mecanique", "Mécanique et équipements industriels", "الميكانيك والمعدات الصناعية", r"ميكانيك|الميكانيكية|آلات|الات|المعدات|معدات|التهوئة|الفلاكسيبل|السفن|mécanique|مركبات"),
 ("textile", "Textile et habillement", "النسيج والملابس", r"نسيج|النسيج|خياطة|الخياطة|الملابس|التطريز|الخيوط|الأقمشة|المرتبات|النسيجية"),
 ("cuir", "Cuir et chaussures", "الجلود والأحذية", r"أحذية|الأحذية|جلد|الجلد|مقاعد"),
 ("papier", "Papier, carton, emballage et impression", "الورق والكرتون والطباعة", r"ورق|الورق|كرتون|الكرتون|الكرطون|طباعة|مطبعة|للطباعة|السليلوز|اللف|الأغلفة|أغلفة|عبوات|المعلبات|التعبئة والتغليف"),
 ("services", "Services aux entreprises et centres de vie", "الخدمات", r"خدمات|الخدمات|صيانة|للصيانة|تحاليل|للتحاليل|مخبر|رقابة|نداء|طب الشغل|مركز حياة|مركزحياتي|مركز حياتي|قاعة|مقر|إصلاح|تصليح|ورشة|محلات|فضاءات|معالجة الحرارية|معالجة القطع"),
]
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")]
cnt = collections.Counter(); ex = collections.defaultdict(list); unk = []
for n, t in rows:
    n = int(n)
    for sid, fr, ar, kw in SECTEURS:
        if re.search(kw, t, re.I): cnt[sid] += n; ex[sid].append(t); break
    else: unk.append((n, t))
tot = sum(int(n) for n, _ in rows)
for sid, fr, ar, _ in SECTEURS: print(f"{cnt[sid]:4d}  {sid:20s} {fr} | {ar} | ex: {' ; '.join(ex[sid][:3])}")
print(f"\nclassified {sum(cnt.values())}/{tot}; unclassified {len(unk)} distinct:")
for n, t in unk: print(n, t)

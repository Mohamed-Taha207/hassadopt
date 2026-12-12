// Sanabil: Arabic / French / English for the whole site.
// The screens are written in English; this layer translates every text on screen as it appears
// (exact phrases first, then patterns for sentences with numbers or names). Arabic switches the page to right-to-left.
'use strict';
const I18N = (() => {
  // English → [French, Arabic]
  const D = {
    // landing, login, menu
    "Algeria · grain harvest decision engine": ["Algérie · moteur de décision pour la moisson", "الجزائر · محرّك قرار لحصاد الحبوب"],
    "Ask Sanabil": ["Demander à Sanabil", "اسأل سنابل"], "Office assistant": ["Assistant de l'office", "مساعد المكتب"], "Field assistant": ["Assistant du terrain", "مساعد الميدان"],
    "Questions about using Sanabil": ["Questions sur l'utilisation de Sanabil", "أسئلة حول استخدام سنابل"], "Ask where to find something…": ["Demandez où trouver quelque chose…", "اسأل أين تجد شيئًا…"],
    "How do I request a harvest?": ["Comment demander la moisson ?", "كيف أطلب الحصاد؟"], "What is a proof and how do I send one?": ["Qu'est-ce qu'une preuve et comment l'envoyer ?", "ما هو الإثبات وكيف أرسله؟"],
    "Where do I see my harvest date?": ["Où voir ma date de moisson ?", "أين أرى موعد حصادي؟"], "How do I publish a plan?": ["Comment publier un plan ?", "كيف أنشر خطة؟"],
    "How do I review proofs?": ["Comment examiner les preuves ?", "كيف أراجع الإثباتات؟"], "A combine broke down: what do I do?": ["Une moissonneuse est en panne : que faire ?", "تعطّلت حصّادة: ماذا أفعل؟"],
    "The assistant is not configured on this server (no AI key). Everything else works.": ["L'assistant n'est pas configuré sur ce serveur (pas de clé IA). Tout le reste fonctionne.", "المساعد غير مُفعّل على هذا الخادم (لا يوجد مفتاح ذكاء اصطناعي). كل الباقي يعمل."],
    "You reached the limit of questions for this hour. Try again later.": ["Vous avez atteint la limite de questions pour cette heure. Réessayez plus tard.", "بلغت الحدّ الأقصى للأسئلة في هذه الساعة. حاول لاحقًا."],
    "Demo datasets": ["Jeux de données de démo", "بيانات العرض التجريبية"], "Wilaya": ["Wilaya", "الولاية"], "About": ["Description", "الوصف"],
    "Fields": ["Champs", "الحقول"], "Loaded": ["Chargé", "محمّل"], "Load": ["Charger", "تحميل"], "Dataset loaded": ["Jeu de données chargé", "تمّ تحميل البيانات"],
    "Load this dataset? All current data (plans, requests, proofs...) is replaced.": ["Charger ce jeu de données ? Toutes les données actuelles (plans, demandes, preuves…) seront remplacées.", "تحميل هذه البيانات؟ ستُستبدل كل البيانات الحالية (الخطط، الطلبات، الإثباتات…)."],
    "Each wilaya has its own communes, centres, fleet, crops and climate. Loading one replaces all data; demo accounts keep the password demo1234.": ["Chaque wilaya a ses communes, centres, flotte, cultures et climat. En charger une remplace toutes les données ; les comptes de démo gardent le mot de passe demo1234.", "لكل ولاية بلدياتها ومراكزها وأسطولها ومحاصيلها ومناخها. تحميل واحدة يستبدل كل البيانات؛ تحتفظ الحسابات التجريبية بكلمة المرور demo1234."],
    "Biggest cereal wilaya: many large farms, few combines (strong shortage).": ["Première wilaya céréalière : beaucoup de grandes exploitations, peu de moissonneuses (forte pénurie).", "أكبر ولاية منتجة للحبوب: مزارع كبيرة كثيرة وحصّادات قليلة (نقص حادّ)."],
    "Mid-size high plains around the city: mixed farms, moderate shortage, wetter spring.": ["Hautes plaines de taille moyenne autour de la ville : exploitations variées, pénurie modérée, printemps plus humide.", "هضاب متوسطة حول المدينة: مزارع متنوّعة، نقص معتدل، ربيع أكثر رطوبة."],
    "Enough combines for the area: shows the planner when there is little shortage.": ["Assez de moissonneuses pour la surface : montre le planificateur quand la pénurie est faible.", "حصّادات كافية للمساحة: يُظهر عمل المخطّط عندما يكون النقص ضعيفًا."],
    "Western plains: warmer and drier, more barley, early ripening, tight fleet.": ["Plaines de l'ouest : plus chaud et plus sec, plus d'orge, maturité précoce, flotte juste.", "سهول الغرب: أدفأ وأجفّ، شعير أكثر، نضج مبكّر، وأسطول محدود."],
    "Smaller wilaya: small farms around the Sour El Ghozlane plateau, mid shortage.": ["Wilaya plus petite : petites exploitations autour du plateau de Sour El Ghozlane, pénurie moyenne.", "ولاية أصغر: مزارع صغيرة حول هضبة سور الغزلان، نقص متوسط."],
    "Small and fast: 60 fields and 4 combines, so an optimized plan takes seconds (quick demos).": ["Petit et rapide : 60 champs et 4 moissonneuses, un plan optimisé prend quelques secondes (démos rapides).", "صغيرة وسريعة: 60 حقلًا و4 حصّادات، فتستغرق الخطة المحسَّنة ثوانٍ (عروض سريعة)."],
    "The original demo: 200 fields, 12 combines (2026-like shortage).": ["La démo d'origine : 200 champs, 12 moissonneuses (pénurie comme en 2026).", "العرض الأصلي: 200 حقل و12 حصّادة (نقص مشابه لموسم 2026)."],
    "Fields that missed the promise": ["Champs hors promesse", "حقول لم يُحترم وعدها"], "Days late beyond the promise (total)": ["Jours de retard au-delà de la promesse (total)", "أيام التأخير بعد الوعد (المجموع)"],
    "Value of grain lost (USD)": ["Valeur du grain perdu (USD)", "قيمة الحبوب الضائعة (دولار)"], "Average wait of small farms (days)": ["Attente moyenne des petites exploitations (jours)", "متوسط انتظار المزارع الصغيرة (أيام)"],
    "Combine road km": ["Km de route des moissonneuses", "كلم طريق الحصّادات"], "Truck waiting at centres (h)": ["Attente des camions aux centres (h)", "انتظار الشاحنات في المراكز (سا)"],
    "Truck km": ["Km des camions", "كلم الشاحنات"], "Fields where the farmer claimed a date": ["Champs où l'agriculteur a déclaré une date", "حقول أعلن فلّاحها تاريخًا"],
    "Farmers' replies: not ripe yet": ["Réponses des agriculteurs : pas encore mûr", "ردود الفلّاحين: لم ينضج بعد"], "Average error of our estimate (days)": ["Erreur moyenne de notre estimation (jours)", "متوسط خطأ تقديرنا (أيام)"],
    "First come first served vs Sanabil": ["Premier arrivé, premier servi vs Sanabil", "الأسبق فالأسبق مقابل سنابل"],
    "Runs both on the same season (same seed) and shows the comparison when they finish.": ["Lance les deux sur la même saison (même graine) et affiche la comparaison à la fin.", "يشغّل الطريقتين على نفس الموسم (نفس البذرة) ويعرض المقارنة عند انتهائهما."],
    "Run the comparison": ["Lancer la comparaison", "تشغيل المقارنة"], "Comparison running… the result appears here by itself.": ["Comparaison en cours… le résultat s'affichera ici.", "المقارنة جارية… ستظهر النتيجة هنا تلقائيًا."],
    "Run one simulation": ["Lancer une simulation", "تشغيل محاكاة واحدة"], "Dataset": ["Jeu de données", "البيانات"],
    "Green: B is better. Red: B is worse. Both runs are scored against the same hidden truth when they use the same seed.": ["Vert : B est meilleur. Rouge : B est moins bon. Avec la même graine, les deux sont évalués sur la même vérité cachée.", "الأخضر: B أفضل. الأحمر: B أسوأ. بنفس البذرة تُقيَّم الطريقتان على نفس الحقيقة المخفية."],
    "Pick two different simulations (for example first come first served as A and optimized as B).": ["Choisissez deux simulations différentes (par ex. premier arrivé comme A et optimisé comme B).", "اختر محاكاتين مختلفتين (مثلًا الأسبق فالأسبق كـ A والمحسَّنة كـ B)."],
    "Place (click on the map)": ["Emplacement (cliquez sur la carte)", "المكان (انقر على الخريطة)"],
    "Owner": ["Propriétaire", "المالك"],
    "Home commune": ["Commune d'attache", "بلدية الانتماء"],
    "Hectares per day": ["Hectares par jour", "هكتار في اليوم"],
    "Grain tank (t)": ["Trémie (t)", "خزان الحبوب (طن)"],
    "Plate": ["Immatriculation", "رقم اللوحة"],
    "Capacity (t)": ["Capacité (t)", "الحمولة (طن)"],
    "Unloading bays": ["Quais de déchargement", "أرصفة التفريغ"],
    "Minutes to unload a truck": ["Minutes pour décharger un camion", "دقائق تفريغ الشاحنة"],
    "Opens at": ["Ouvre à", "يفتح على"],
    "Closes at": ["Ferme à", "يغلق على"],
    "Storage capacity (t)": ["Capacité de stockage (t)", "سعة التخزين (طن)"],
    "Role": ["Rôle", "الدور"],
    "New truck": ["Nouveau camion", "شاحنة جديدة"],
    "+ New combine": ["+ Nouvelle moissonneuse", "+ حصّادة جديدة"],
    "Saved": ["Enregistré", "تمّ الحفظ"],
    "Added": ["Ajouté", "تمّت الإضافة"],
    "Deleted": ["Supprimé", "تمّ الحذف"],
    "Private owner": ["Propriétaire privé", "مالك خاص"],
    "Administrator": ["Administrateur", "مسؤول"],
    "Dispatcher": ["Répartiteur", "موزّع"],
    "Truck driver": ["Chauffeur de camion", "سائق شاحنة"],
    "Requests added": ["Demandes ajoutées", "طلبات أُضيفت"],
    "New farmers": ["Nouveaux agriculteurs", "فلّاحون جدد"],
    "New fields": ["Nouveaux champs", "حقول جديدة"],
    "Rows to fix": ["Lignes à corriger", "أسطر للتصحيح"],
    "Rows to fix in your file": ["Lignes à corriger dans votre fichier", "أسطر يجب تصحيحها في ملفك"],
    "Problem": ["Problème", "المشكلة"],
    "Drop the file here or click to choose it": ["Déposez le fichier ici ou cliquez pour le choisir", "ضع الملف هنا أو انقر لاختياره"],
    "Download the template": ["Télécharger le modèle", "تنزيل النموذج"],
    "Drop the file below.": ["Déposez le fichier ci-dessous.", "ضع الملف في الأسفل."],
    "What each column means": ["Signification de chaque colonne", "معنى كل عمود"],
    "Column": ["Colonne", "العمود"],
    "Meaning": ["Signification", "المعنى"],
    "Farmer's phone (+213…)": ["Téléphone de l'agriculteur (+213…)", "هاتف الفلّاح (+213…)"],
    "Farmer's name": ["Nom de l'agriculteur", "اسم الفلّاح"],
    "Name of the field": ["Nom du champ", "اسم الحقل"],
    "Position of the field (longitude, latitude)": ["Position du champ (longitude, latitude)", "موقع الحقل (خط الطول، خط العرض)"],
    "Area in hectares": ["Surface en hectares", "المساحة بالهكتار"],
    "durum_wheat, soft_wheat, barley, triticale or oats": ["durum_wheat (blé dur), soft_wheat (blé tendre), barley (orge), triticale ou oats (avoine)", "durum_wheat (قمح صلب)، soft_wheat (قمح لين)، barley (شعير)، triticale أو oats (شوفان)"],
    "Variety (can be empty)": ["Variété (peut être vide)", "الصنف (يمكن تركه فارغًا)"],
    "Sowing date, year-month-day (2025-12-10)": ["Date de semis, année-mois-jour (2025-12-10)", "تاريخ الزرع، سنة-شهر-يوم (2025-12-10)"],
    "yes or no": ["yes (oui) ou no (non)", "yes (نعم) أو no (لا)"],
    "Date of the request (can be empty)": ["Date de la demande (peut être vide)", "تاريخ الطلب (يمكن تركه فارغًا)"],
    "The sowing date is missing.": ["La date de semis manque.", "تاريخ الزرع ناقص."],
    "The sowing date is in the future.": ["La date de semis est dans le futur.", "تاريخ الزرع في المستقبل."],
    "Cereals are sown between September and March.": ["Les céréales sont semées entre septembre et mars.", "تُزرع الحبوب بين سبتمبر ومارس."],
    "The sowing date must look like 2025-12-10.": ["La date de semis doit ressembler à 2025-12-10.", "يجب أن يكون تاريخ الزرع مثل 2025-12-10."],
    "The crop is not one of: durum_wheat, soft_wheat, barley, triticale, oats.": ["La culture doit être : durum_wheat, soft_wheat, barley, triticale, oats.", "يجب أن يكون المحصول: durum_wheat، soft_wheat، barley، triticale، oats."],
    "The area must be between 0 and 5000 ha.": ["La surface doit être entre 0 et 5000 ha.", "يجب أن تكون المساحة بين 0 و5000 هكتار."],
    "The position is not in Algeria.": ["La position n'est pas en Algérie.", "الموقع ليس في الجزائر."],
    "Irrigated must be yes or no.": ["Irrigué doit être yes ou no.", "يجب أن يكون السقي yes أو no."],
    "A number is missing or wrong (position or area).": ["Un nombre manque ou est faux (position ou surface).", "رقم ناقص أو خاطئ (الموقع أو المساحة)."],
    "Storm or heavy rain": ["Orage ou forte pluie", "عاصفة أو مطر غزير"],
    "A combine broke down": ["Une moissonneuse est en panne", "تعطّلت حصّادة"],
    "A combine is repaired": ["Une moissonneuse est réparée", "أُصلحت حصّادة"],
    "A collection centre is closed": ["Un centre de collecte est fermé", "مركز تجميع مغلق"],
    "Strong (no harvest that day)": ["Fort (pas de moisson ce jour-là)", "قوية (لا حصاد ذلك اليوم)"],
    "Medium": ["Moyen", "متوسطة"],
    "Light": ["Léger", "خفيفة"],
    "Day of the storm": ["Jour de l'orage", "يوم العاصفة"],
    "Strength": ["Intensité", "الشدّة"],
    "Which combine": ["Quelle moissonneuse", "أي حصّادة"],
    "From": ["À partir du", "ابتداءً من"],
    "Days to repair": ["Jours de réparation", "أيام الإصلاح"],
    "Which centre": ["Quel centre", "أي مركز"],
    "Day": ["Jour", "اليوم"],
    "What happened?": ["Que s'est-il passé ?", "ماذا حدث؟"],
    "When": ["Quand", "متى"],
    "What happened": ["Événement", "ما حدث"],
    "New plan": ["Nouveau plan", "خطة جديدة"],
    "Storm": ["Orage", "عاصفة"],
    "from": ["à partir du", "ابتداءً من"],
    "days": ["jours", "أيام"],
    "Event recorded. A new plan is being prepared: open Plans, check \"What changed\", then publish it.": ["Événement enregistré. Un nouveau plan est en préparation : ouvrez Plans, vérifiez « Ce qui a changé », puis publiez-le.", "تمّ تسجيل الحدث. خطة جديدة قيد الإعداد: افتح الخطط، راجع «ما الذي تغيّر» ثم انشرها."],
    "Event recorded. It will be used by the next plan (publish a plan first to get automatic re-plans).": ["Événement enregistré. Il sera utilisé par le prochain plan (publiez d'abord un plan pour les re-planifications automatiques).", "تمّ تسجيل الحدث. ستستخدمه الخطة القادمة (انشر خطة أولًا لإعادة التخطيط التلقائي)."],
    "Harvest promise": ["Promesse de moisson", "وعد الحصاد"],
    "A small farm is up to (ha)": ["Une petite exploitation fait jusqu'à (ha)", "المزرعة الصغيرة حتى (هكتار)"],
    "Small farms are harvested within (days after ripe)": ["Petites exploitations moissonnées sous (jours après maturité)", "تُحصد المزارع الصغيرة خلال (أيام بعد النضج)"],
    "Other farms are harvested within (days after ripe)": ["Autres exploitations moissonnées sous (jours après maturité)", "تُحصد المزارع الأخرى خلال (أيام بعد النضج)"],
    "Working day": ["Journée de travail", "يوم العمل"],
    "Combine working hours per day": ["Heures de travail des moissonneuses par jour", "ساعات عمل الحصّادة في اليوم"],
    "Work starts at (hour)": ["Début du travail (heure)", "يبدأ العمل على (الساعة)"],
    "Grain per truckload (t)": ["Grain par camion (t)", "حبوب كل شاحنة (طن)"],
    "Proofs from farmers": ["Preuves des agriculteurs", "إثباتات الفلّاحين"],
    "Ask for a proof when the farmer’s date is earlier than our estimate by more than (days)": ["Demander une preuve quand la date de l'agriculteur précède notre estimation de plus de (jours)", "اطلب إثباتًا عندما يسبق تاريخ الفلّاح تقديرنا بأكثر من (أيام)"],
    "Days the farmer has to send the proof": ["Jours pour envoyer la preuve", "أيام إرسال الإثبات"],
    "A video or photo must be recent (hours)": ["Une vidéo ou photo doit être récente (heures)", "يجب أن يكون الفيديو أو الصورة حديثًا (ساعات)"],
    "After this many rejected proofs, only a visit is accepted": ["Après ce nombre de preuves refusées, seule une visite est acceptée", "بعد هذا العدد من الإثباتات المرفوضة تُقبل الزيارة فقط"],
    "Re-planning": ["Re-planification", "إعادة التخطيط"],
    "Re-plan automatically after an event": ["Re-planifier automatiquement après un événement", "إعادة التخطيط تلقائيًا بعد حدث"],
    "Days kept fixed when re-planning": ["Jours gardés fixes lors d'une re-planification", "أيام تبقى ثابتة عند إعادة التخطيط"],
    "Grain value and planning time": ["Valeur du grain et temps de calcul", "قيمة الحبوب ووقت التخطيط"],
    "Price of grain (USD per tonne)": ["Prix du grain (USD par tonne)", "سعر الحبوب (دولار للطن)"],
    "Planning time per week of season (seconds)": ["Temps de calcul par semaine de saison (secondes)", "وقت التخطيط لكل أسبوع من الموسم (ثوانٍ)"],
    "Nothing changed": ["Aucun changement", "لا تغيير"],
    "These rules apply to the estimates and to the next plans.": ["Ces règles s'appliquent aux estimations et aux prochains plans.", "تُطبَّق هذه القواعد على التقديرات والخطط القادمة."],
    "Map": ["Carte", "خريطة"],
    "Satellite": ["Satellite", "قمر صناعي"],
    "Light map": ["Carte claire", "خريطة فاتحة"],
    "Registrations": ["Inscriptions", "التسجيلات"],
    "Registration": ["Inscription", "التسجيل"],
    "Location": ["Emplacement", "الموقع"],
    "Harvest-date promise": ["Promesse de date de moisson", "وعد موعد الحصاد"],
    "Harvest request": ["Demande de moisson", "طلب الحصاد"],
    "View form": ["Voir le formulaire", "عرض الاستمارة"],
    "Close": ["Fermer", "إغلاق"],
    "Search": ["Rechercher", "بحث"],
    "Promise": ["Promesse", "الوعد"],
    "With promise": ["Avec promesse", "مع الوعد"],
    "Without promise": ["Sans promesse", "بدون وعد"],
    "Search a farmer, phone, field or commune": ["Chercher un agriculteur, téléphone, champ ou commune", "ابحث عن فلّاح أو هاتف أو حقل أو بلدية"],
    "days after ripe": ["jours après maturité", "أيام بعد النضج"],
    "no (registered after 31 March)": ["non (inscrit après le 31 mars)", "لا (سُجّل بعد 31 مارس)"],
    "not yet": ["pas encore", "ليس بعد"],
    "Farmers register their fields themselves in the app. Here you can read every registration form. Fields registered before 31 March get the harvest-date promise.": ["Les agriculteurs inscrivent eux-mêmes leurs champs dans l'application. Ici, vous lisez chaque formulaire d'inscription. Les champs inscrits avant le 31 mars ont la promesse de date de moisson.", "يسجّل الفلّاحون حقولهم بأنفسهم في التطبيق. هنا تقرأ كل استمارة تسجيل. الحقول المسجّلة قبل 31 مارس تستفيد من وعد موعد الحصاد."],
    "Estimated": ["Estimée", "مُقدَّر"],
    "Scheduled": ["Planifiée", "مُبرمج"],
    "Being harvested": ["En cours de moisson", "قيد الحصاد"],
    "Harvested": ["Moissonnée", "تمّ حصاده"],
    "Cancelled": ["Annulée", "ملغى"],
    "Farmer's date": ["Date de l'agriculteur", "تاريخ الفلّاح"],
    "Impact across all wilayas": ["Impact sur toutes les wilayas", "الأثر في كل الولايات"],
    "Tonnes of grain saved": ["Tonnes de grain sauvées", "أطنان الحبوب المُنقذة"],
    "Value saved (USD)": ["Valeur sauvée (USD)", "القيمة المُنقذة (دولار)"],
    "More fields harvested on time": ["Champs en plus moissonnés à temps", "حقول إضافية حُصدت في وقتها"],
    "Days late avoided": ["Jours de retard évités", "أيام تأخير تمّ تجنّبها"],
    "Combine road km saved": ["Km de route économisés", "كلم طريق تمّ توفيرها"],
    "seasons compared": ["saisons comparées", "مواسم تمّت مقارنتها"],
    "fields": ["champs", "حقول"],
    "of grain saved per 1,000 ha harvested.": ["de grain sauvées pour 1 000 ha moissonnés.", "من الحبوب المُنقذة لكل 1000 هكتار محصود."],
    "At a larger scale": ["À plus grande échelle", "على نطاق أوسع"],
    "Cereal area (ha)": ["Surface céréalière (ha)", "مساحة الحبوب (هكتار)"],
    "Same savings per hectare as measured above. Put the official cereal area of the region or country.": ["Mêmes gains par hectare que mesurés ci-dessus. Indiquez la surface céréalière officielle de la région ou du pays.", "نفس المكاسب لكل هكتار كما قيست أعلاه. ضع مساحة الحبوب الرسمية للمنطقة أو البلد."],
    "Every comparison": ["Toutes les comparaisons", "كل المقارنات"],
    "Grain lost, first come first served (t)": ["Grain perdu, premier arrivé (t)", "الحبوب الضائعة، الأسبق فالأسبق (طن)"],
    "Grain lost, Sanabil (t)": ["Grain perdu, Sanabil (t)", "الحبوب الضائعة، سنابل (طن)"],
    "Saved (t)": ["Sauvé (t)", "المُنقذ (طن)"],
    "Clear history": ["Effacer l'historique", "مسح السجلّ"],
    "Clear the impact history?": ["Effacer l'historique d'impact ?", "مسح سجلّ الأثر؟"],
    "Run \"First come first served vs Sanabil\" on one or more wilayas (Settings → Demo datasets): every comparison is added here, even after you switch wilaya.": ["Lancez « Premier arrivé vs Sanabil » sur une ou plusieurs wilayas (Paramètres → Jeux de données) : chaque comparaison s'ajoute ici, même après un changement de wilaya.", "شغّل «الأسبق فالأسبق مقابل سنابل» على ولاية أو أكثر (الإعدادات ← بيانات العرض): تُضاف كل مقارنة هنا حتى بعد تغيير الولاية."],
    "Responsible contact": ["Contact responsable", "جهة الاتصال المسؤولة"],
    "Every field harvested": ["Chaque champ moissonné", "كل حقل يُحصد"],
    "on its day.": ["le bon jour.", "في يومه."],
    "Ripeness estimates, combine schedules and collection-centre slots, planned together so less grain is lost in the field.": [
      "Estimations de maturité, plannings des moissonneuses et créneaux des centres de collecte, planifiés ensemble pour perdre moins de grain au champ.",
      "تقدير النضج وجداول الحصّادات ومواعيد مراكز التجميع، مخطّطة معًا لتقليل ضياع الحبوب في الحقل."],
    "I'm a farmer": ["Je suis agriculteur", "أنا فلّاح"],
    "Register fields, follow your harvest date, get notified of changes.": ["Enregistrez vos champs, suivez votre date de moisson, soyez prévenu des changements.", "سجّل حقولك، تابع موعد حصادك، وتلقَّ إشعارًا بكل تغيير."],
    "I'm with the harvest office": ["Je fais partie de l'office de la moisson", "أنا من مكتب الحصاد"],
    "Plans, proofs, the simulator and the live season.": ["Plans, preuves, simulateur et saison en direct.", "الخطط، الإثباتات، المحاكي والموسم مباشرة."],
    "Combine operator? Log in here": ["Conducteur de moissonneuse ? Connectez-vous ici", "سائق حصّادة؟ سجّل الدخول هنا"],
    "Contacts": ["Contacts", "جهات الاتصال"],
    "Pick a grain to open a section.": ["Choisissez un grain pour ouvrir une section.", "اختر حبّة لفتح قسم."],
    "Welcome, farmer": ["Bienvenue, agriculteur", "مرحبًا بك أيها الفلّاح"],
    "Log in to follow your fields and your harvest date.": ["Connectez-vous pour suivre vos champs et votre date de moisson.", "سجّل الدخول لمتابعة حقولك وموعد حصادك."],
    "Harvest office": ["Office de la moisson", "مكتب الحصاد"],
    "Dispatchers and administrators log in here.": ["Répartiteurs et administrateurs se connectent ici.", "يسجّل الموزّعون والمسؤولون الدخول هنا."],
    "Combine operator": ["Conducteur de moissonneuse", "سائق الحصّادة"],
    "Log in to see your jobs for the day.": ["Connectez-vous pour voir vos travaux du jour.", "سجّل الدخول لرؤية أعمال اليوم."],
    "◂ Wheat menu": ["◂ Menu épi", "◂ قائمة السنبلة"],
    "Log out": ["Se déconnecter", "تسجيل الخروج"],
    "← Back": ["← Retour", "→ رجوع"],
    "The harvest office and the collection centres.": ["L'office de la moisson et les centres de collecte.", "مكتب الحصاد ومراكز التجميع."],
    "Loading…": ["Chargement…", "جارٍ التحميل…"],
    "Create your account": ["Créez votre compte", "أنشئ حسابك"],
    "Farmers only. You can register fields right after.": ["Réservé aux agriculteurs. Vous pourrez enregistrer vos champs juste après.", "للفلّاحين فقط. يمكنك تسجيل حقولك مباشرة بعد ذلك."],
    "Full name": ["Nom complet", "الاسم الكامل"],
    "Phone": ["Téléphone", "الهاتف"],
    "Password (6+ characters)": ["Mot de passe (6 caractères ou plus)", "كلمة المرور (6 أحرف أو أكثر)"],
    "Language": ["Langue", "اللغة"],
    "Create account": ["Créer le compte", "إنشاء الحساب"],
    "I already have an account": ["J'ai déjà un compte", "لديّ حساب بالفعل"],
    "Password": ["Mot de passe", "كلمة المرور"],
    "Log in": ["Se connecter", "تسجيل الدخول"],
    "Use the demo account": ["Utiliser le compte de démo", "استخدام الحساب التجريبي"],
    "Create an account": ["Créer un compte", "إنشاء حساب"],
    // screens (menu)
    "My fields": ["Mes champs", "حقولي"], "My requests": ["Mes demandes", "طلباتي"], "Notifications": ["Notifications", "الإشعارات"],
    "Profile": ["Profil", "الملف الشخصي"], "My jobs": ["Mes travaux", "أعمالي"], "Report breakdown": ["Signaler une panne", "الإبلاغ عن عطل"],
    "Plans": ["Plans", "الخطط"], "Proofs": ["Preuves", "الإثباتات"], "Simulator": ["Simulateur", "المحاكي"], "Requests": ["Demandes", "الطلبات"],
    "Fleet": ["Flotte", "الأسطول"], "Events": ["Événements", "الأحداث"],
    "Live map": ["Carte en direct", "الخريطة المباشرة"], "Settings": ["Paramètres", "الإعدادات"],
    // common
    "Nothing here yet.": ["Rien pour l'instant.", "لا شيء هنا بعد."], "Key": ["Clé", "المفتاح"], "Value": ["Valeur", "القيمة"],
    "Save": ["Enregistrer", "حفظ"], "Cancel": ["Annuler", "إلغاء"], "Delete": ["Supprimer", "حذف"], "Edit": ["Modifier", "تعديل"],
    "Add": ["Ajouter", "إضافة"], "View": ["Voir", "عرض"], "Refresh": ["Actualiser", "تحديث"], "Status": ["Statut", "الحالة"],
    "Name": ["Nom", "الاسم"], "Email": ["E-mail", "البريد الإلكتروني"], "Address": ["Adresse", "العنوان"], "Hours": ["Horaires", "ساعات العمل"],
    "Date": ["Date", "التاريخ"], "Details": ["Détails", "التفاصيل"], "Note": ["Note", "ملاحظة"], "Type": ["Type", "النوع"],
    "Title": ["Titre", "العنوان"], "Message": ["Message", "الرسالة"], "Kind": ["Type", "النوع"], "File": ["Fichier", "الملف"],
    "Start": ["Début", "البداية"], "End": ["Fin", "النهاية"], "Done": ["Terminé", "تمّ"], "Issue": ["Problème", "مشكلة"],
    "Today": ["Aujourd'hui", "اليوم"], "◀ Previous day": ["◀ Jour précédent", "◀ اليوم السابق"], "Next day ▶": ["Jour suivant ▶", "اليوم التالي ▶"],
    "◀ Previous": ["◀ Précédent", "◀ السابق"], "Next ▶": ["Suivant ▶", "التالي ▶"], "Filter": ["Filtrer", "تصفية"],
    "(any)": ["(tous)", "(الكل)"], "(choose)": ["(choisir)", "(اختر)"], "yes": ["oui", "نعم"], "no": ["non", "لا"],
    "none yet": ["pas encore", "لا شيء بعد"], "Play": ["Lecture", "تشغيل"], "Pause": ["Pause", "إيقاف مؤقت"],
    // crops
    "Durum wheat": ["Blé dur", "القمح الصلب"], "Soft wheat": ["Blé tendre", "القمح اللين"], "Barley": ["Orge", "الشعير"],
    "Triticale": ["Triticale", "التريتيكال"], "Oats": ["Avoine", "الشوفان"],
    "durum_wheat": ["blé dur", "قمح صلب"], "soft_wheat": ["blé tendre", "قمح لين"], "barley": ["orge", "شعير"], "triticale": ["triticale", "تريتيكال"], "oats": ["avoine", "شوفان"],
    // farmer: fields
    "Forecast": ["Prévision", "التوقّع"], "Request harvest": ["Demander la moisson", "طلب الحصاد"],
    "Optional: the day your field is ready. If it is much earlier than our estimate, you will be asked for proof (GPS video or photo, specialist report, or a visit).": [
      "Facultatif : le jour où votre champ est prêt. S'il est bien plus tôt que notre estimation, une preuve vous sera demandée (vidéo ou photo GPS, rapport d'un spécialiste, ou visite).",
      "اختياري: اليوم الذي يكون فيه حقلك جاهزًا. إذا كان أبكر بكثير من تقديرنا، سيُطلب منك إثبات (فيديو أو صورة بالـGPS، تقرير مختص، أو زيارة)."],
    "My field is ready from (optional)": ["Mon champ est prêt à partir du (facultatif)", "حقلي جاهز ابتداءً من (اختياري)"],
    "Notes (optional)": ["Remarques (facultatif)", "ملاحظات (اختياري)"], "Send request": ["Envoyer la demande", "إرسال الطلب"],
    "Field": ["Champ", "الحقل"], "Commune": ["Commune", "البلدية"], "Crop": ["Culture", "المحصول"], "Variety": ["Variété", "الصنف"],
    "Area (ha)": ["Surface (ha)", "المساحة (هكتار)"], "Sown": ["Semé le", "تاريخ الزرع"], "Irrigated": ["Irrigué", "مسقي"],
    "Registered": ["Enregistré le", "تاريخ التسجيل"], "Register a field": ["Enregistrer un champ", "تسجيل حقل"],
    "The sowing date is mandatory: without it the platform refuses the field. Registration closes on 31 March for the harvest-date promise.": [
      "La date de semis est obligatoire : sans elle, la plateforme refuse le champ. Les inscriptions ferment le 31 mars pour la date de moisson garantie.",
      "تاريخ الزرع إلزامي: بدونه ترفض المنصّة الحقل. يُغلق التسجيل يوم 31 مارس للاستفادة من موعد الحصاد المضمون."],
    "Variety (optional)": ["Variété (facultatif)", "الصنف (اختياري)"], "Sowing date": ["Date de semis", "تاريخ الزرع"],
    "Longitude": ["Longitude", "خط الطول"], "Latitude": ["Latitude", "خط العرض"], "Register field": ["Enregistrer le champ", "تسجيل الحقل"],
    "ripe from": ["mûr à partir du", "ناضج ابتداءً من"], "most likely ripe day": ["jour de maturité le plus probable", "اليوم الأرجح للنضج"],
    "ripe until": ["mûr jusqu'au", "ناضج حتى"], "expected yield (t/ha)": ["rendement attendu (t/ha)", "المردود المتوقّع (طن/هكتار)"],
    "expected tonnes": ["tonnes attendues", "الأطنان المتوقّعة"], "grain lost per day of waiting": ["grain perdu par jour d'attente", "الحبوب الضائعة عن كل يوم انتظار"],
    "harvestable days": ["jours moissonnables", "أيام صالحة للحصاد"], "Next 7 days of weather": ["Météo des 7 prochains jours", "الطقس في الأيام السبعة القادمة"],
    "Max °C": ["Max °C", "العظمى °م"], "Min °C": ["Min °C", "الصغرى °م"], "Rain mm": ["Pluie mm", "المطر مم"],
    // farmer: requests
    "Request": ["Demande", "الطلب"], "Our estimate": ["Notre estimation", "تقديرنا"], "Your date": ["Votre date", "تاريخك"], "Proof": ["Preuve", "الإثبات"],
    "Ripe date used": ["Date de maturité retenue", "تاريخ النضج المعتمد"], "Expected t": ["t attendues", "الأطنان المتوقّعة"],
    "Harvest slot": ["Créneau de moisson", "موعد الحصاد"], "Combine": ["Moissonneuse", "الحصّادة"], "Centre": ["Centre", "المركز"],
    "your date": ["votre date", "تاريخك"], "ripe date used": ["date de maturité retenue", "تاريخ النضج المعتمد"], "status": ["statut", "الحالة"],
    "notes": ["remarques", "ملاحظات"], "proof": ["preuve", "الإثبات"],
    "Your slot and who to call": ["Votre créneau et qui appeler", "موعدك ومن تتصل به"], "combine operator": ["conducteur de moissonneuse", "سائق الحصّادة"],
    "centre phone": ["téléphone du centre", "هاتف المركز"], "Timeline": ["Historique", "السجلّ"], "Send proof": ["Envoyer la preuve", "إرسال الإثبات"],
    "Ask for a visit": ["Demander une visite", "طلب زيارة"], "Visit requested: the harvest office will contact you.": ["Visite demandée : l'office de la moisson vous contactera.", "تمّ طلب الزيارة: سيتصل بك مكتب الحصاد."],
    "Mark all read": ["Tout marquer comme lu", "تعليم الكل كمقروء"], "Mark read": ["Marquer comme lu", "تعليم كمقروء"], "Profile saved": ["Profil enregistré", "تمّ حفظ الملف الشخصي"],
    "Collection centres": ["Centres de collecte", "مراكز التجميع"], "Edit the office contacts (centre contacts: Fleet → Centres → Edit)": ["Modifier les contacts de l'office (contacts des centres : Flotte → Centres → Modifier)", "تعديل جهات اتصال المكتب (جهات اتصال المراكز: الأسطول ← المراكز ← تعديل)"],
    "Save contacts": ["Enregistrer les contacts", "حفظ جهات الاتصال"], "Contacts saved": ["Contacts enregistrés", "تمّ حفظ جهات الاتصال"],
    "Stand in your field and press Start GPS.": ["Placez-vous dans votre champ et appuyez sur Démarrer le GPS.", "قف في حقلك واضغط على تشغيل الـGPS."],
    "Film the crop for about 30 seconds (or take a photo, or attach a specialist report).": ["Filmez la culture environ 30 secondes (ou prenez une photo, ou joignez un rapport de spécialiste).", "صوّر المحصول نحو 30 ثانية (أو التقط صورة، أو أرفق تقرير مختص)."],
    "Press Send proof, within 48 hours of filming. A video or photo is refused if its GPS points are not on your field.": ["Appuyez sur Envoyer la preuve dans les 48 heures après le tournage. Une vidéo ou photo est refusée si ses points GPS ne sont pas sur votre champ.", "اضغط على إرسال الإثبات خلال 48 ساعة من التصوير. يُرفض الفيديو أو الصورة إذا لم تكن نقاط الـGPS داخل حقلك."],
    "Start GPS": ["Démarrer le GPS", "تشغيل الـGPS"], "Demo only: simulate GPS points at the field (a laptop is not in the field)": ["Démo uniquement : simuler des points GPS sur le champ (un ordinateur portable n'est pas au champ)", "للعرض فقط: محاكاة نقاط GPS في الحقل (الحاسوب ليس في الحقل)"],
    "GPS: not recording": ["GPS : pas d'enregistrement", "الـGPS: لا تسجيل"], "GPS: recording…": ["GPS : enregistrement…", "الـGPS: جارٍ التسجيل…"],
    // operator
    "no machine linked": ["aucune machine liée", "لا توجد آلة مرتبطة"], "Travel (min)": ["Trajet (min)", "التنقّل (دقيقة)"], "No jobs on this day.": ["Aucun travail ce jour-là.", "لا أعمال في هذا اليوم."],
    "Truck and technician jobs arrive in a later step.": ["Les travaux des camions et techniciens arrivent plus tard.", "أعمال الشاحنات والتقنيين ستُضاف لاحقًا."],
    "Report a breakdown": ["Signaler une panne", "الإبلاغ عن عطل"], "Your combine is marked broken; the next plan the dispatcher runs takes it into account.": ["Votre moissonneuse est marquée en panne ; le prochain plan du répartiteur en tiendra compte.", "تمّ تسجيل حصّادتك كمعطّلة؛ ستأخذ الخطة القادمة ذلك بعين الاعتبار."],
    "Expected repair (hours)": ["Réparation prévue (heures)", "مدة الإصلاح المتوقّعة (ساعات)"],
    // admin: plans
    "Run a plan": ["Lancer un plan", "تشغيل خطة"],
    "Optimized: about 2–3 minutes (this page refreshes by itself). Baseline = first-come-first-served, a few seconds. Re-plan: starts from the published plan, keeps tomorrow and changes as few slots as possible (events start one automatically).": [
      "Optimisé : environ 2–3 minutes (la page se rafraîchit seule). Référence = premier arrivé, premier servi, quelques secondes. Re-planifier : part du plan publié, garde demain et change le moins de créneaux possible (les événements en lancent un automatiquement).",
      "المحسَّنة: نحو 2–3 دقائق (تتحدّث الصفحة تلقائيًا). المرجعية = الأسبق فالأسبق، بضع ثوانٍ. إعادة التخطيط: تنطلق من الخطة المنشورة، تُبقي الغد وتغيّر أقل عدد ممكن من المواعيد (الأحداث تُطلقها تلقائيًا)."],
    "Re-plan the published plan now": ["Re-planifier le plan publié maintenant", "إعادة تخطيط الخطة المنشورة الآن"], "Mode": ["Mode", "النمط"],
    "Solver seconds (optional)": ["Secondes du solveur (facultatif)", "ثواني المحلّل (اختياري)"], "From (optional)": ["Du (facultatif)", "من (اختياري)"], "To (optional)": ["Au (facultatif)", "إلى (اختياري)"],
    "Run plan": ["Lancer le plan", "تشغيل الخطة"], "Plan": ["Plan", "الخطة"], "Created": ["Créé le", "أُنشئت"], "Missed promise": ["Promesse manquée", "وعد لم يُحترم"],
    "Grain lost (t)": ["Grain perdu (t)", "الحبوب الضائعة (طن)"], "Road km": ["Km de route", "كلم الطريق"], "Centre queue (h)": ["File au centre (h)", "الانتظار بالمركز (سا)"],
    "Changes": ["Changements", "التغييرات"], "Published": ["Publié", "منشورة"], "Publish": ["Publier", "نشر"], "Scorecard": ["Bilan", "بطاقة النتائج"],
    "Solver": ["Solveur", "المحلّل"], "Combine timetable": ["Planning des moissonneuses", "جدول الحصّادات"], "Field assignments": ["Affectation des champs", "توزيع الحقول"],
    "Combine positions": ["Positions des moissonneuses", "مواقع الحصّادات"], "Centre slots": ["Créneaux des centres", "مواعيد المراكز"], "What changed": ["Ce qui a changé", "ما الذي تغيّر"],
    "Days late": ["Jours de retard", "أيام التأخير"], "Bay": ["Quai", "الرصيف"], "Unloading": ["Déchargement", "التفريغ"], "Arrives": ["Arrivée", "الوصول"], "Wait (min)": ["Attente (min)", "الانتظار (دقيقة)"],
    "Each truckload of grain gets a centre and an unloading appointment (bay, time). Enough trucks are assumed.": ["Chaque camion de grain reçoit un centre et un rendez-vous de déchargement (quai, heure). On suppose assez de camions.", "تحصل كل شاحنة حبوب على مركز وموعد تفريغ (رصيف، ساعة). نفترض توفّر شاحنات كافية."],
    "Scorecard change (this plan minus the previous)": ["Évolution du bilan (ce plan moins le précédent)", "تغيّر النتائج (هذه الخطة ناقص السابقة)"],
    "Change": ["Écart", "الفرق"], "Before": ["Avant", "قبل"], "After": ["Après", "بعد"], "Days moved": ["Jours décalés", "أيام الإزاحة"], "Combines": ["Moissonneuses", "الحصّادات"], "Days": ["Jours", "الأيام"],
    // admin: requests, fleet, import, events, map, proofs, simulator, settings
    "All harvest requests": ["Toutes les demandes de moisson", "كل طلبات الحصاد"], "Submitted from": ["Soumis du", "مقدَّم من"], "Submitted to": ["Soumis au", "مقدَّم إلى"],
    "Farmer": ["Agriculteur", "الفلّاح"], "Submitted": ["Soumis", "مقدَّم"], "Ripe window": ["Fenêtre de maturité", "فترة النضج"], "Point": ["Point", "النقطة"],
    "New combine": ["Nouvelle moissonneuse", "حصّادة جديدة"], "Trucks": ["Camions", "الشاحنات"], "Centres": ["Centres", "المراكز"], "New centre": ["Nouveau centre", "مركز جديد"],
    "Technicians": ["Techniciens", "التقنيون"], "Users": ["Utilisateurs", "المستخدمون"], "New user": ["Nouvel utilisateur", "مستخدم جديد"],
    "Fields to change (JSON)": ["Champs à modifier (JSON)", "الحقول المراد تعديلها (JSON)"], "New item (JSON)": ["Nouvel élément (JSON)", "عنصر جديد (JSON)"],
    "Upload": ["Envoyer", "رفع"], "Row": ["Ligne", "السطر"], "Errors": ["Erreurs", "الأخطاء"],
    "Import harvest requests": ["Importer des demandes de moisson", "استيراد طلبات الحصاد"],
    "Details (JSON)": ["Détails (JSON)", "التفاصيل (JSON)"], "Record event": ["Enregistrer l'événement", "تسجيل الحدث"], "Record an event": ["Enregistrer un événement", "تسجيل حدث"],
    "A storm makes its day too wet to harvest; a breakdown removes the combine for its repair days. Each event re-plans the published plan automatically.": [
      "Un orage rend la journée trop humide pour moissonner ; une panne retire la moissonneuse pendant sa réparation. Chaque événement re-planifie automatiquement le plan publié.",
      "العاصفة تجعل يومها رطبًا جدًا للحصاد؛ والعطل يُخرج الحصّادة طوال أيام إصلاحها. كل حدث يعيد تخطيط الخطة المنشورة تلقائيًا."],
    "Event": ["Événement", "الحدث"], "Re-plan": ["Re-planification", "إعادة التخطيط"], "Live map (positions as last reported)": ["Carte en direct (dernières positions connues)", "الخريطة المباشرة (آخر المواقع المُبلَّغ عنها)"],
    "Machines and centres": ["Machines et centres", "الآلات والمراكز"], "Position": ["Position", "الموقع"], "Open the report": ["Ouvrir le rapport", "فتح التقرير"],
    "claimed date": ["date déclarée", "التاريخ المُعلَن"], "GPS points": ["Points GPS", "نقاط الـGPS"], "Ripe from (accept)": ["Mûr à partir du (accepter)", "ناضج ابتداءً من (قبول)"],
    "Note to the farmer": ["Note pour l'agriculteur", "ملاحظة للفلّاح"], "Accept": ["Accepter", "قبول"], "Proofs for claimed dates": ["Preuves des dates déclarées", "إثباتات التواريخ المُعلَنة"],
    "A farmer whose date is much earlier than our estimate sends a GPS video or photo (checked automatically: on the field, recent), a specialist report, or asks for a visit. Accepting replaces the estimate in the next plans.": [
      "Un agriculteur dont la date est bien plus tôt que notre estimation envoie une vidéo ou photo GPS (vérifiée automatiquement : sur le champ, récente), un rapport de spécialiste, ou demande une visite. Accepter remplace l'estimation dans les prochains plans.",
      "الفلّاح الذي يكون تاريخه أبكر بكثير من تقديرنا يرسل فيديو أو صورة بالـGPS (تُفحص آليًا: داخل الحقل وحديثة)، أو تقرير مختص، أو يطلب زيارة. القبول يعوّض التقدير في الخطط القادمة."],
    "Claimed date": ["Date déclarée", "التاريخ المُعلَن"], "Checks": ["Contrôles", "الفحوص"], "View file": ["Voir le fichier", "عرض الملف"], "Reject": ["Refuser", "رفض"],
    "Reason for the farmer (optional)": ["Motif pour l'agriculteur (facultatif)", "السبب للفلّاح (اختياري)"],
    "Season simulator": ["Simulateur de saison", "محاكي الموسم"], "Policy": ["Politique", "السياسة"], "Real queue": ["File réelle", "الطابور الحقيقي"],
    "on (claims, proofs, replies)": ["activée (déclarations, preuves, réponses)", "مفعّل (تصريحات، إثباتات، ردود)"], "off (estimates only)": ["désactivée (estimations seules)", "معطّل (تقديرات فقط)"],
    "baseline (first come first served)": ["référence (premier arrivé, premier servi)", "مرجعية (الأسبق فالأسبق)"], "optimized": ["optimisé", "محسَّنة"], "baseline": ["référence", "مرجعية"],
    "Seed": ["Graine", "البذرة"], "Run simulation": ["Lancer la simulation", "تشغيل المحاكاة"], "Simulations": ["Simulations", "المحاكاة"], "Sim": ["Sim", "محاكاة"],
    "Wasted combine h": ["Heures perdues des moissonneuses", "ساعات الحصّادات الضائعة"], "Replay": ["Rejouer", "إعادة العرض"], "Compare two simulations": ["Comparer deux simulations", "مقارنة محاكاتين"],
    "Compare": ["Comparer", "قارن"], "Measure": ["Mesure", "المقياس"], "Change settings": ["Modifier les paramètres", "تعديل الإعدادات"],
    "Only the keys you list change; unknown keys are refused. They apply to predictions and the next plans.": ["Seules les clés indiquées changent ; les clés inconnues sont refusées. Elles s'appliquent aux prévisions et aux prochains plans.", "تتغيّر فقط المفاتيح التي تذكرها؛ وتُرفض المفاتيح غير المعروفة. تُطبَّق على التوقّعات والخطط القادمة."],
    "Changes (JSON)": ["Changements (JSON)", "التغييرات (JSON)"], "Save changes": ["Enregistrer les changements", "حفظ التغييرات"], "Settings saved": ["Paramètres enregistrés", "تمّ حفظ الإعدادات"],
    "Current settings": ["Paramètres actuels", "الإعدادات الحالية"],
    // status values
    "submitted": ["soumise", "مقدَّم"], "predicted": ["estimée", "مُقدَّر"], "scheduled": ["planifiée", "مُبرمج"], "harvested": ["moissonnée", "تمّ حصاده"],
    "cancelled": ["annulée", "ملغى"], "in_progress": ["en cours", "قيد التنفيذ"], "pending": ["en attente", "قيد الانتظار"], "verified": ["vérifiée", "مُتحقَّق منه"],
    "rejected": ["refusée", "مرفوض"], "required": ["requise", "مطلوب"], "auto_accepted": ["acceptée automatiquement", "مقبول تلقائيًا"], "expired": ["expirée", "منتهي الأجل"],
    "accepted": ["acceptée", "مقبول"], "done": ["terminé", "تمّ"], "running": ["en cours", "قيد التشغيل"], "queued": ["en file", "في الانتظار"], "failed": ["échec", "فشل"],
    "available": ["disponible", "متاح"], "broken": ["en panne", "معطّل"], "busy": ["occupé", "مشغول"], "open": ["ouvert", "مفتوح"], "closed": ["fermé", "مغلق"],
    "farmer": ["agriculteur", "فلّاح"], "dispatcher": ["répartiteur", "موزّع"], "admin": ["administrateur", "مسؤول"], "operator": ["conducteur", "سائق"], "combine_operator": ["conducteur de moissonneuse", "سائق حصّادة"],
    "storm": ["orage", "عاصفة"], "breakdown": ["panne", "عطل"], "repair": ["réparation", "إصلاح"], "centre_closed": ["centre fermé", "مركز مغلق"],
    "video": ["vidéo", "فيديو"], "photo": ["photo", "صورة"], "report": ["rapport", "تقرير"], "visit": ["visite", "زيارة"],
    // notification titles from the server
    "Harvest scheduled": ["Moisson planifiée", "تمّت برمجة الحصاد"], "Harvest slot changed": ["Créneau de moisson modifié", "تغيّر موعد الحصاد"],
    "Urgent: harvest slot changed": ["Urgent : créneau de moisson modifié", "عاجل: تغيّر موعد الحصاد"], "Harvest no longer scheduled": ["Moisson déprogrammée", "لم يعد الحصاد مبرمجًا"],
    "Proof needed for your date": ["Preuve requise pour votre date", "إثبات مطلوب لتاريخك"], "Proof accepted": ["Preuve acceptée", "تمّ قبول الإثبات"],
    "Proof rejected": ["Preuve refusée", "تمّ رفض الإثبات"], "Proof not received": ["Preuve non reçue", "لم يصل الإثبات"], "New work plan": ["Nouveau plan de travail", "خطة عمل جديدة"],
    "Proof to review": ["Preuve à examiner", "إثبات للمراجعة"], "Visit requested": ["Visite demandée", "زيارة مطلوبة"],
  };
  // sentences with numbers or names: [regex, French, Arabic] ($1, $2… are kept as they are)
  const P = [
    [/^Notifications \((\d+)\)$/, 'Notifications ($1)', 'الإشعارات ($1)'],
    [/^Good morning, (.+)$/, 'Bonjour, $1', 'صباح الخير، $1'], [/^Good afternoon, (.+)$/, 'Bon après-midi, $1', 'مساء الخير، $1'],
    [/^Good evening, (.+)$/, 'Bonsoir, $1', 'مساء الخير، $1'], [/^Welcome, (.+)$/, 'Bienvenue, $1', 'مرحبًا، $1'],
    [/^Platform day (.*)$/, 'Jour de la plateforme $1', 'يوم المنصّة $1'],
    [/^(.+) · (farmer|dispatcher|admin|operator|combine_operator) · day (.+)$/, (m) => [`${m[1]} · ${D[m[2]][0]} · jour ${m[3]}`, `${m[1]} · ${D[m[2]][1]} · يوم ${m[3]}`]],
    [/^My fields \((\d+)\)$/, 'Mes champs ($1)', 'حقولي ($1)'], [/^My harvest requests \((\d+)\)$/, 'Mes demandes de moisson ($1)', 'طلبات حصادي ($1)'],
    [/^Notifications \((\d+) unread of (\d+)\)$/, 'Notifications ($1 non lues sur $2)', 'الإشعارات ($1 غير مقروءة من $2)'],
    [/^Request harvest for (.+)$/, 'Demander la moisson pour $1', 'طلب الحصاد لـ $1'], [/^Forecast for (.+) \(as of (.+)\)$/, 'Prévision pour $1 (au $2)', 'التوقّع لـ $1 (بتاريخ $2)'],
    [/^Delete (.+)\?$/, 'Supprimer $1 ?', 'حذف $1؟'], [/^Field (\S+) deleted$/, 'Champ $1 supprimé', 'تمّ حذف الحقل $1'],
    [/^Field (\S+) registered in (.+)\.$/, 'Champ $1 enregistré à $2.', 'تمّ تسجيل الحقل $1 في $2.'],
    [/^Request (\S+) created\. Ripe date used for planning: (.+)\.$/, 'Demande $1 créée. Date de maturité retenue pour le plan : $2.', 'تمّ إنشاء الطلب $1. تاريخ النضج المعتمد للتخطيط: $2.'],
    [/^Request (\S+) created\. Your date is (\S+), our estimate (\S+): send a proof before (\S+) \(My requests\)\.$/,
      'Demande $1 créée. Votre date est le $2, notre estimation le $3 : envoyez une preuve avant le $4 (Mes demandes).',
      'تمّ إنشاء الطلب $1. تاريخك $2 وتقديرنا $3: أرسل إثباتًا قبل $4 (طلباتي).'],
    [/^Request (\S+)$/, 'Demande $1', 'الطلب $1'], [/^Cancel request (\S+)\?$/, 'Annuler la demande $1 ?', 'إلغاء الطلب $1؟'],
    [/^Request (\S+) cancelled$/, 'Demande $1 annulée', 'تمّ إلغاء الطلب $1'], [/^ \(before (.+)\)$/, ' (avant le $1)', ' (قبل $1)'],
    [/^GPS: (\d+) points$/, 'GPS : $1 points', 'الـGPS: $1 نقطة'],
    [/^Proof (\S+) sent: the harvest office will review it\.$/, 'Preuve $1 envoyée : l\'office de la moisson va l\'examiner.', 'تمّ إرسال الإثبات $1: سيراجعه مكتب الحصاد.'],
    [/^Proof for (.+): your date (\S+), our estimate (\S+)$/, 'Preuve pour $1 : votre date $2, notre estimation $3', 'إثبات لـ $1: تاريخك $2، تقديرنا $3'],
    [/^My jobs on (.+)$/, 'Mes travaux du $1', 'أعمالي يوم $1'],
    [/^Machine: (.+) · published plan: (.+)$/, 'Machine : $1 · plan publié : $2', 'الآلة: $1 · الخطة المنشورة: $2'],
    [/^Plan (\S+) \((optimized|baseline|replan)\)$/, 'Plan $1 ($2)', 'الخطة $1 ($2)'], [/^Plan (\S+) queued$/, 'Plan $1 en file', 'الخطة $1 في الانتظار'],
    [/^Re-plan (\S+) queued \(from (\S+)\)$/, 'Re-planification $1 en file (depuis $2)', 'إعادة التخطيط $1 في الانتظار (من $2)'],
    [/^Published (\S+): (\d+) requests scheduled, (\d+) farmers notified$/, '$1 publié : $2 demandes planifiées, $3 agriculteurs prévenus', 'تمّ نشر $1: $2 طلبًا مبرمجًا، و$3 فلّاحين تمّ إشعارهم'],
    [/^Fields whose slot changed \((\d+)\)$/, 'Champs dont le créneau a changé ($1)', 'الحقول التي تغيّر موعدها ($1)'],
    [/^Compared with (.+)$/, 'Comparé à $1', 'مقارنةً بـ $1'], [/^Events \((\d+)\)$/, 'Événements ($1)', 'الأحداث ($1)'],
    [/^Rejected rows \((\d+)\)$/, 'Lignes refusées ($1)', 'الأسطر المرفوضة ($1)'],
    [/^Import done: (\d+) requests created, (\d+) rows rejected$/, 'Import terminé : $1 demandes créées, $2 lignes refusées', 'انتهى الاستيراد: $1 طلبًا أُنشئ، و$2 سطرًا مرفوضًا'],
    [/^page (\d+) \/ (\d+) · (\d+) requests$/, 'page $1 / $2 · $3 demandes', 'الصفحة $1 / $2 · $3 طلبًا'],
    [/^Collection centres \((\d+)\)$/, 'Centres de collecte ($1)', 'مراكز التجميع ($1)'],
    [/^Simulations (\S+) and (\S+) queued$/, 'Simulations $1 et $2 en file', 'المحاكاتان $1 و$2 في الانتظار'],
    [/^A = (\S+) · (.+) · seed (\d+)$/, (m) => [`A = ${m[1]} · ${tr2(m[2], 0)} · graine ${m[3]}`, `A = ${m[1]} · ${tr2(m[2], 1)} · البذرة ${m[3]}`]],
    [/^B = (\S+) · (.+) · seed (\d+)$/, (m) => [`B = ${m[1]} · ${tr2(m[2], 0)} · graine ${m[3]}`, `B = ${m[1]} · ${tr2(m[2], 1)} · البذرة ${m[3]}`]],
    [/^(sim_\d+) · (.+) · seed (\d+)$/, (m) => [`${m[1]} · ${tr2(m[2], 0)} · graine ${m[3]}`, `${m[1]} · ${tr2(m[2], 1)} · البذرة ${m[3]}`]],
    [/^\+ New (.+)$/, (m) => [`+ ${(D[`New ${m[1]}`] || [m[1]])[0]}`, `+ ${(D[`New ${m[1]}`] || [, m[1]])[1]}`]],
    [/^Edit: (.+)$/, 'Modifier : $1', 'تعديل: $1'], [/^Added: (.+)$/, 'Ajouté : $1', 'تمّت الإضافة: $1'],
    [/^Simulation (\S+) queued$/, 'Simulation $1 en file', 'المحاكاة $1 في الانتظار'], [/^running (\d+)%$/, 'en cours $1 %', 'قيد التشغيل $1%'],
    [/^Proof (\S+) accepted$/, 'Preuve $1 acceptée', 'تمّ قبول الإثبات $1'], [/^Proof (\S+) rejected$/, 'Preuve $1 refusée', 'تمّ رفض الإثبات $1'],
    [/^Breakdown recorded as event (\S+)$/, 'Panne enregistrée comme événement $1', 'تمّ تسجيل العطل كحدث $1'],
    // notification bodies from the server
    [/^(.+): harvest on (\S+) from (\S+) by (.+?)(?:; grain to (.+?)(?: \(first unloading (\S+)\))?)?\.$/, (m) => [
      `${m[1]} : moisson le ${m[2]} à partir de ${m[3]} par ${m[4]}${m[5] ? ` ; grain vers ${m[5]}` + (m[6] ? ` (premier déchargement ${m[6]})` : '') : ''}.`,
      `${m[1]}: الحصاد يوم ${m[2]} ابتداءً من ${m[3]} بواسطة ${m[4]}${m[5] ? `؛ الحبوب إلى ${m[5]}` + (m[6] ? ` (أول تفريغ ${m[6]})` : '') : ''}.`]],
    [/^(.+): was (.+)\. Now (.+?)\.(?: Reason: (.+)\.)?$/, (m) => [
      `${m[1]} : c'était ${slotFr(m[2])}. Désormais ${slotFr(m[3])}.${m[4] ? ` Motif : ${m[4]}.` : ''}`,
      `${m[1]}: كان ${slotAr(m[2])}. الآن ${slotAr(m[3])}.${m[4] ? ` السبب: ${m[4]}.` : ''}`]],
    [/^(.+): your slot of (\S+) was removed from the plan\. The dispatcher will contact you\.$/, '$1 : votre créneau du $2 a été retiré du plan. Le répartiteur vous contactera.', '$1: أُزيل موعدك ليوم $2 من الخطة. سيتصل بك الموزّع.'],
    [/^(.+): you asked for (\S+), but we expect the field ripe from (\S+)\. Send a GPS video or photo, a specialist report, or ask for a visit before (\S+)\.$/,
      '$1 : vous avez demandé le $2, mais nous attendons la maturité à partir du $3. Envoyez une vidéo ou photo GPS, un rapport de spécialiste, ou demandez une visite avant le $4.',
      '$1: طلبت يوم $2، لكننا نتوقّع نضج الحقل ابتداءً من $3. أرسل فيديو أو صورة بالـGPS، أو تقرير مختص، أو اطلب زيارة قبل $4.'],
    [/^(.+): your field counts as ripe from (\S+)\. The next plan will use this date\.$/, '$1 : votre champ est considéré mûr à partir du $2. Le prochain plan utilisera cette date.', '$1: يُعتبر حقلك ناضجًا ابتداءً من $2. ستعتمد الخطة القادمة هذا التاريخ.'],
    [/^(.+): the proof was not accepted(?:: (.+?))?\. The guessed ripe date is kept\.( From now on, only a visit is accepted\.)?$/, (m) => [
      `${m[1]} : la preuve n'a pas été acceptée${m[2] ? ` : ${m[2]}` : ''}. La date de maturité estimée est conservée.${m[3] ? ' Désormais, seule une visite est acceptée.' : ''}`,
      `${m[1]}: لم يُقبل الإثبات${m[2] ? `: ${m[2]}` : ''}. يُحتفظ بتاريخ النضج المُقدَّر.${m[3] ? ' من الآن فصاعدًا تُقبل الزيارة فقط.' : ''}`]],
    [/^No proof arrived for request (\S+) by (\S+): the guessed ripe date is kept\.$/, 'Aucune preuve reçue pour la demande $1 avant le $2 : la date estimée est conservée.', 'لم يصل أي إثبات للطلب $1 قبل $2: يُحتفظ بالتاريخ المُقدَّر.'],
    [/^(.+): (\d+) jobs in the published plan (\S+)\.$/, '$1 : $2 travaux dans le plan publié $3.', '$1: $2 عملًا في الخطة المنشورة $3.'],
  ];
  const POL = { 'first come first served': ['premier arrivé, premier servi', 'الأسبق فالأسبق'], 'optimized + real queue': ['optimisé + file réelle', 'محسَّنة + الطابور الحقيقي'], 'optimized (estimates only)': ['optimisé (estimations seules)', 'محسَّنة (تقديرات فقط)'] };
  const tr2 = (p, k) => (POL[p] ? POL[p][k] : p);
  const slotFr = (s) => s.replace(/^(\S+) from (\S+) by (.+?)(?:; grain to (.+?)(?: \(first unloading (\S+)\))?)?$/, (_, d, t, c, g, u) => `le ${d} à ${t} par ${c}${g ? ` ; grain vers ${g}` + (u ? ` (premier déchargement ${u})` : '') : ''}`);
  const slotAr = (s) => s.replace(/^(\S+) from (\S+) by (.+?)(?:; grain to (.+?)(?: \(first unloading (\S+)\))?)?$/, (_, d, t, c, g, u) => `يوم ${d} على الساعة ${t} بواسطة ${c}${g ? `؛ الحبوب إلى ${g}` + (u ? ` (أول تفريغ ${u})` : '') : ''}`);

  const LANGS = { en: 'EN', fr: 'FR', ar: 'ع' };
  let lang = 'en';
  try { lang = localStorage.getItem('sanabil_lang') || ''; } catch (e) { /* storage unavailable */ }
  let chosen = !!lang;
  if (!LANGS[lang]) { const n = (navigator.language || 'en').slice(0, 2); lang = LANGS[n] ? n : 'en'; }

  function tr(text) {
    if (lang === 'en' || !text) return text;
    const k = lang === 'fr' ? 0 : 1;
    const lead = text.match(/^\s*/)[0], tail = text.match(/\s*$/)[0], core = text.trim();
    if (!core) return text;
    if (D[core]) return lead + D[core][k] + tail;
    for (const [re, fr, ar] of P) {
      const m = core.match(re);
      if (!m) continue;
      if (typeof fr === 'function') return lead + fr(m)[k] + tail;
      return lead + core.replace(re, k ? ar : fr) + tail;
    }
    return text;
  }

  const orig = new WeakMap(), wrote = new WeakMap();
  const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'PRE', 'CODE']);
  function doText(n) {
    const p = n.parentNode;
    if (!p || SKIP.has(p.nodeName) || (p.closest && p.closest('[data-noi18n]'))) return;
    if (!orig.has(n) || wrote.get(n) !== n.nodeValue) orig.set(n, n.nodeValue);
    const t = tr(orig.get(n));
    if (t !== n.nodeValue) { wrote.set(n, t); n.nodeValue = t; } else wrote.set(n, n.nodeValue);
  }
  function doAttrs(e) {
    for (const a of ['placeholder', 'title']) {
      if (!e.hasAttribute || !e.hasAttribute(a)) continue;
      const key = `i18n${a}`;
      if (!(key in e.dataset) || e.dataset[`${key}w`] !== e.getAttribute(a)) e.dataset[key] = e.getAttribute(a);
      const t = tr(e.dataset[key]); e.setAttribute(a, t); e.dataset[`${key}w`] = t;
    }
    if ((e.nodeName === 'INPUT' && !['date', 'number', 'file'].includes(e.type)) || e.nodeName === 'TEXTAREA') e.setAttribute('dir', 'auto');
  }
  function walk(root) {
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1 || SKIP.has(root.nodeName)) return;
    doAttrs(root);
    const it = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = it.nextNode(); n; n = it.nextNode()) { if (n.nodeType === 3) doText(n); else doAttrs(n); }
  }
  let busy = false;
  const obs = new MutationObserver((list) => {
    if (busy) return;
    busy = true;
    for (const m of list) {
      if (m.type === 'characterData') doText(m.target);
      else for (const n of m.addedNodes) walk(n);
    }
    obs.takeRecords(); busy = false;
  });

  function apply() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    busy = true; walk(document.body); obs.takeRecords(); busy = false;
    document.querySelectorAll('.lang-switch button').forEach((b) => b.classList.toggle('on', b.dataset.lang === lang));
  }
  function set(l, remember = true) {
    if (!LANGS[l]) return;
    lang = l;
    if (remember) { chosen = true; try { localStorage.setItem('sanabil_lang', l); } catch (e) { /* storage unavailable */ } }
    apply();
  }
  function switcher() {
    const box = document.createElement('div');
    box.className = 'lang-switch'; box.setAttribute('data-noi18n', '');
    for (const [k, label] of Object.entries(LANGS)) {
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.lang = k; b.textContent = label; b.className = k === lang ? 'on' : '';
      b.addEventListener('click', () => set(k));
      box.append(b);
    }
    return box;
  }
  obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  apply();
  return { tr, set, switcher, get lang() { return lang; }, get chosen() { return chosen; } };
})();

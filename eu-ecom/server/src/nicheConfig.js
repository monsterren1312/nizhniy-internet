// Что искать по каждой подкатегории.
// [статьи английской Википедии], запросы для площадок и Google: en | de | fr | it | es | nl | pl | sv
// Статьи на языках стран лежат в topics.json. После правки списка выполните: npm run topics

import { readFileSync } from 'node:fs';
import { CATEGORIES, NODES } from '../../ecom/src/catalog.js';

const LANGS = ['en', 'de', 'fr', 'it', 'es', 'nl', 'pl', 'sv'];

export const SEARCH = {
  'pets.dogs': [['Dog'], 'dog bed|hundebett|panier chien|cuccia cane|cama perro|hondenmand|legowisko dla psa|hundbädd'],
  'pets.cats': [['Cat'], 'cat tree|kratzbaum|arbre à chat|tiragraffi gatto|rascador gato|krabpaal|drapak dla kota|klösträd'],
  'pets.aquarium': [['Aquarium', 'Aquarium fish'], 'aquarium light|aquarium led|éclairage aquarium|luce acquario|luz acuario|aquarium verlichting|oświetlenie akwarium|akvarium belysning'],
  'pets.birds': [['Budgerigar', 'Parrot'], 'bird toys|vogelspielzeug|jouet perroquet|giochi pappagalli|juguetes loros|vogelspeelgoed|zabawki dla papug|fågelleksaker'],
  'pets.rodents': [['Guinea pig', 'Hamster'], 'hamster wheel|hamsterrad|roue hamster|ruota criceto|rueda hamster|hamsterwiel|kołowrotek dla chomika|hamsterhjul'],
  'sport.strength': [['Strength training', 'Dumbbell'], 'resistance bands|kurzhanteln|haltères|manubri|mancuernas|dumbbells|hantle|hantlar'],
  'sport.yoga': [['Yoga', 'Pilates'], 'yoga mat|yogamatte|tapis de yoga|tappetino yoga|esterilla yoga|yogamat|mata do jogi|yogamatta'],
  'sport.running': [['Running', 'Marathon'], 'running belt|laufgürtel|ceinture running|marsupio running|cinturón running|hardloopriem|pas do biegania|löparbälte'],
  'sport.camping': [['Camping', 'Tent'], 'camping tent|campingzelt|tente camping|tenda campeggio|tienda de campaña|tent kamperen|namiot turystyczny|campingtält'],
  'sport.hiking': [['Hiking', 'Trekking pole'], 'trekking poles|trekkingstöcke|bâtons de randonnée|bastoncini trekking|bastones trekking|wandelstokken|kije trekkingowe|vandringsstavar'],
  'electronics.smarthome': [['Home automation', 'Smart speaker'], 'smart plug|smart steckdose|prise connectée|presa smart wifi|enchufe inteligente|slimme stekker|gniazdko wifi|smart plugg'],
  'electronics.audio': [['Headphones', 'Loudspeaker'], 'wireless earbuds|bluetooth kopfhörer|écouteurs bluetooth|auricolari bluetooth|auriculares bluetooth|bluetooth oordopjes|słuchawki bezprzewodowe|trådlösa hörlurar'],
  'electronics.coffee': [['Coffeemaker', 'Espresso machine', 'Moka pot'], 'coffee maker|kaffeemaschine|machine à café|macchina caffè|cafetera|koffiezetapparaat|ekspres do kawy|kaffebryggare'],
  'electronics.airfryer': [['Deep fryer', 'Air fryer'], 'air fryer|heißluftfritteuse|friteuse sans huile|friggitrice ad aria|freidora de aire|airfryer|frytkownica beztłuszczowa|airfryer'],
  'electronics.vacuum': [['Robotic vacuum cleaner', 'Vacuum cleaner'], 'robot vacuum|saugroboter|aspirateur robot|robot aspirapolvere|robot aspirador|robotstofzuiger|robot sprzątający|robotdammsugare'],
  'devices.charging': [['USB-C', 'Battery charger'], 'power bank|powerbank|batterie externe|powerbank|batería externa|powerbank|powerbank|powerbank'],
  'devices.watches': [['Smartwatch', 'Activity tracker'], 'smartwatch|smartwatch|montre connectée|smartwatch|reloj inteligente|smartwatch|smartwatch|smartklocka'],
  'devices.keyboards': [['Computer keyboard', 'Computer mouse'], 'mechanical keyboard|mechanische tastatur|clavier mécanique|tastiera meccanica|teclado mecánico|mechanisch toetsenbord|klawiatura mechaniczna|mekaniskt tangentbord'],
  'devices.gaming': [['Video game console', 'Game controller'], 'wireless gamepad|gaming controller|manette sans fil|controller wireless|mando inalámbrico|draadloze controller|pad bezprzewodowy|trådlös handkontroll'],
  'beauty.skincare': [['Hyaluronic acid', 'Retinol'], 'hyaluronic acid serum|hyaluronsäure serum|sérum acide hyaluronique|siero acido ialuronico|sérum ácido hialurónico|hyaluronzuur serum|serum kwas hialuronowy|hyaluronsyra serum'],
  'beauty.hair': [['Hairstyle', 'Shampoo'], 'hair brush|haarbürste|brosse à cheveux|spazzola capelli|cepillo pelo|haarborstel|szczotka do włosów|hårborste'],
  'beauty.makeup': [['Cosmetics', 'Lipstick'], 'makeup brushes|make-up pinsel|pinceaux maquillage|pennelli trucco|brochas maquillaje|make-up kwasten|pędzle do makijażu|sminkborstar'],
  'beauty.perfume': [['Perfume', 'Eau de Cologne'], 'perfume|parfum|parfum|profumo|perfume|parfum|perfumy|parfym'],
  'beauty.nails': [['Nail polish', 'Manicure'], 'nail lamp|uv lampe nägel|lampe uv ongles|lampada unghie|lámpara uñas|nagellamp|lampa do paznokci|nagellampa'],
  'home.lighting': [['LED lamp', 'Light fixture'], 'led strip|led streifen|ruban led|striscia led|tira led|led strip|taśma led|led list'],
  'home.garden': [['Garden', 'Gardening'], 'raised garden bed|hochbeet|jardinière surélevée|orto rialzato|huerto elevado|moestuinbak|podwyższona grządka|odlingslåda'],
  'home.plants': [['Houseplant', 'Monstera deliciosa'], 'self watering planter|blumentopf bewässerung|pot auto-arrosage|vaso autoirrigante|maceta autorriego|zelfwaterende pot|doniczka samonawadniająca|självvattnande kruka'],
  'home.furniture': [['Furniture', 'Chair'], 'folding table|klapptisch|table pliante|tavolo pieghevole|mesa plegable|klaptafel|stolik składany|fällbord'],
  'home.sleep': [['Mattress', 'Pillow'], 'memory foam pillow|orthopädisches kissen|oreiller ergonomique|cuscino cervicale|almohada viscoelástica|orthopedisch kussen|poduszka ortopedyczna|ergonomisk kudde'],
  'home.kitchen': [['Frying pan', 'Cookware and bakeware'], 'frying pan|bratpfanne|poêle antiadhésive|padella antiaderente|sartén antiadherente|koekenpan|patelnia|stekpanna'],
  'fashion.shoes': [['Sneakers', 'Shoe'], 'sneakers|sneaker|baskets|sneakers|zapatillas|sneakers|sneakersy|sneakers'],
  'fashion.bags': [['Handbag', 'Backpack'], 'crossbody bag|umhängetasche|sac bandoulière|borsa a tracolla|bolso bandolera|schoudertas|torebka na ramię|axelremsväska'],
  'fashion.jewelry': [['Jewellery', 'Earring'], 'necklace|halskette|collier|collana|collar mujer|ketting|naszyjnik|halsband dam'],
  'fashion.sunglasses': [['Sunglasses'], 'polarized sunglasses|sonnenbrille polarisiert|lunettes de soleil polarisées|occhiali da sole polarizzati|gafas de sol polarizadas|zonnebril gepolariseerd|okulary przeciwsłoneczne|solglasögon'],
  'fashion.watches': [['Watch', 'Wristwatch'], 'quartz watch|armbanduhr|montre|orologio da polso|reloj pulsera|horloge|zegarek na rękę|armbandsur'],
  'kids.blocks': [['Lego', 'Construction set'], 'magnetic tiles|magnetbausteine|jeu magnétique construction|costruzioni magnetiche|construcciones magnéticas|magnetisch speelgoed|klocki magnetyczne|magnetiska byggklossar'],
  'kids.boardgames': [['Board game', 'Card game'], 'board game|brettspiel|jeu de société|gioco da tavolo|juego de mesa|bordspel|gra planszowa|brädspel'],
  'kids.plush': [['Stuffed toy', 'Doll'], 'plush toy|kuscheltier|peluche|peluche|peluche|knuffel|pluszak|gosedjur'],
  'kids.baby': [['Baby transport', 'Infant'], 'stroller organizer|kinderwagen organizer|organisateur poussette|organizer passeggino|organizador carrito bebé|kinderwagen organizer|organizer do wózka|barnvagnsväska'],
  'kids.learning': [['Montessori education', 'Toy'], 'montessori toys|montessori spielzeug|jouet montessori|giochi montessori|juguetes montessori|montessori speelgoed|zabawki montessori|montessori leksaker'],
  'health.vitamins': [['Vitamin D', 'Dietary supplement'], 'vitamin d3|vitamin d3 k2|vitamine d3|vitamina d3|vitamina d3|vitamine d3|witamina d3|vitamin d3'],
  'health.protein': [['Creatine', 'Whey protein'], 'creatine|kreatin|créatine|creatina|creatina|creatine|kreatyna|kreatin'],
  'health.minerals': [['Magnesium', 'Zinc'], 'magnesium glycinate|magnesium bisglycinat|magnésium bisglycinate|magnesio bisglicinato|magnesio bisglicinato|magnesium bisglycinaat|magnez diglicynian|magnesium bisglycinat'],
  'health.massage': [['Massage', 'Acupressure'], 'massage gun|massagepistole|pistolet de massage|pistola massaggio|pistola de masaje|massage gun|pistolet do masażu|massagepistol'],
  'health.sleep': [['Sleep', 'Insomnia'], 'sleep mask|schlafmaske|masque de sommeil|mascherina notte|antifaz dormir|slaapmasker|maska do spania|sovmask'],
  'care.eco': [['Zero waste', 'Beeswax'], 'bamboo toothbrush|bambus zahnbürste|brosse à dents bambou|spazzolino bambù|cepillo dientes bambú|bamboe tandenborstel|szczoteczka bambusowa|bambu tandborste'],
  'care.dental': [['Toothbrush', 'Electric toothbrush'], 'electric toothbrush|elektrische zahnbürste|brosse à dents électrique|spazzolino elettrico|cepillo eléctrico dientes|elektrische tandenborstel|szczoteczka elektryczna|eltandborste'],
  'care.shaving': [['Shaving', 'Razor', 'Beard'], 'safety razor|rasierhobel|rasoir de sûreté|rasoio di sicurezza|maquinilla clásica afeitar|safety razor|maszynka do golenia|rakhyvel'],
  'care.laundry': [['Laundry detergent', 'Washing machine'], 'laundry sheets|waschmittelblätter|feuilles de lessive|fogli detersivo lavatrice|láminas detergente|wasstrips|listki do prania|tvättark'],
  'care.soap': [['Soap'], 'handmade soap|naturseife|savon artisanal|sapone artigianale|jabón artesanal|handgemaakte zeep|mydło naturalne|handgjord tvål'],
  'food.coffee': [['Coffee'], 'coffee beans|kaffeebohnen|café en grains|caffè in grani|café en grano|koffiebonen|kawa ziarnista|kaffebönor'],
  'food.tea': [['Matcha', 'Tea'], 'matcha|matcha pulver|thé matcha|tè matcha|té matcha|matcha poeder|matcha|matcha pulver'],
  'food.sweets': [['Chocolate'], 'chocolate gift box|schokolade geschenk|coffret chocolat|cioccolatini regalo|bombones regalo|chocolade cadeau|czekoladki prezent|chokladask'],
  'food.oil': [['Olive oil', 'Spice'], 'spice set|gewürzset|coffret épices|set spezie|set especias|kruidenset|zestaw przypraw|kryddset'],
  'auto.ebike': [['Electric bicycle', 'Pedelec'], 'e-bike bag|e-bike zubehör|accessoire vélo électrique|accessori e-bike|accesorios bicicleta eléctrica|e-bike accessoires|akcesoria rower elektryczny|elcykel tillbehör'],
  'auto.bike': [['Bicycle', 'Cycling'], 'bike lights|fahrradlicht|éclairage vélo|luci bicicletta|luces bicicleta|fietsverlichting|lampki rowerowe|cykelbelysning'],
  'auto.car': [['Dashcam', 'Car', 'Tire'], 'dash cam|dashcam|dashcam voiture|dash cam auto|cámara coche|dashcam|wideorejestrator|bilkamera'],
  'auto.moto': [['Motorcycle', 'Motorcycle helmet'], 'motorcycle gloves|motorradhandschuhe|gants moto|guanti moto|guantes moto|motorhandschoenen|rękawice motocyklowe|mc-handskar'],
};

// Группы товаров в опросе Евростата об онлайн-покупках.
export const EUROSTAT = {
  pets: ['I_BOPG', 'прочие товары, сюда входят и товары для животных'],
  sport: ['I_BSPG', 'спортивные товары без одежды'],
  electronics: ['I_BEEQU1', 'электроника и бытовая техника'],
  devices: ['I_BHARD1', 'компьютеры, телефоны и аксессуары к ним'],
  beauty: ['I_BCBW', 'косметика и товары для красоты'],
  home: ['I_BFURN1', 'мебель, товары для дома и сада'],
  fashion: ['I_BCLOT1', 'одежда, обувь и аксессуары'],
  kids: ['I_BCG', 'игрушки и товары для детей'],
  health: ['I_BMED1', 'лекарства и витамины'],
  care: ['I_BCPH', 'товары для уборки и гигиены'],
  food: ['I_BFDS', 'продукты и напитки из магазинов'],
  auto: ['I_BBMC', 'велосипеды, автомобили и запчасти'],
};

// Где межъязыковая ссылка ведёт не туда, статья указана вручную.
const FIXED = {
  'electronics.smarthome': { de: ['Smart Home', 'Smart Speaker'], sv: ['Hemautomation'] },
  'fashion.watches': { de: ['Armbanduhr'], it: ['Orologio da polso', 'Orologio'], sv: ['Armbandsur', 'Ur'] },
  'kids.blocks': { de: ['Lego'], pl: ['Lego'], sv: ['Lego'] },
  'care.eco': { es: ['Cero Desechos'] },
};

let topics = {};
try {
  topics = JSON.parse(readFileSync(new URL('./topics.json', import.meta.url), 'utf8'));
} catch {
  console.warn('Нет файла server/src/topics.json, выполните npm run topics');
}

const word = (id, lang) => SEARCH[id][1].split('|')[LANGS.indexOf(lang)];

// id — категория или подкатегория. У категории данные складываются из её подкатегорий.
export function nicheConfig(id) {
  const node = Object.hasOwn(NODES, String(id)) ? NODES[id] : NODES[CATEGORIES[0].id];
  const [eurostat, eurostatName] = EUROSTAT[node.category];
  return {
    ...node,
    eurostat,
    eurostatName,
    mainSub: node.subs[0],
    queryEn: word(node.subs[0], 'en'),
    keywords: (lang) => node.subs.map((s) => word(s, lang)),
    topics: (lang) => [...new Set(node.subs.flatMap((s) => FIXED[s]?.[lang] || topics[s]?.[lang] || []))],
  };
}

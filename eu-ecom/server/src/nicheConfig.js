// Что искать по каждой нише.
// keywords: слова для Google (DataForSEO) и поиска на площадках. Первое слово — главный запрос.
// topics: статьи Википедии, по просмотрам которых видно интерес к теме.
// eurostat: группа товаров в опросе Евростата об онлайн-покупках.
// queryEn: запрос для поставщиков (CJ и AliExpress ищут по-английски).

export const NICHE_CONFIG = {
  pets: {
    queryEn: 'dog bed',
    eurostat: 'I_BOPG',
    eurostatName: 'прочие товары, сюда входят и товары для животных',
    keywords: {
      de: ['hundebett', 'katzenbaum', 'hundespielzeug'], fr: ['panier chien'], it: ['cuccia cane'], es: ['cama perro'],
      nl: ['hondenmand'], pl: ['legowisko dla psa'], sv: ['hundbädd'],
    },
    topics: {
      de: ['Haushund', 'Hauskatze', 'Heimtier'], fr: ['Chien', 'Chat', 'Animal de compagnie'], it: ['Canis lupus familiaris', 'Felis silvestris catus', 'Animale da compagnia'],
      es: ['Perro', 'Felis catus', 'Animal de compañía'], nl: ['Hond', 'Kat (dier)', 'Gezelschapdier'], pl: ['Pies domowy', 'Kot domowy', 'Zwierzęta domowe'],
      sv: ['Hund', 'Katt', 'Sällskapsdjur'],
    },
  },
  fitness: {
    queryEn: 'resistance bands',
    eurostat: 'I_BSPG',
    eurostatName: 'спортивные товары без одежды',
    keywords: {
      de: ['widerstandsbänder', 'yogamatte', 'kurzhanteln'], fr: ['bande élastique musculation'], it: ['bande elastiche fitness'],
      es: ['bandas elásticas fitness'], nl: ['weerstandsbanden'], pl: ['gumy do ćwiczeń'], sv: ['träningsband'],
    },
    topics: {
      de: ['Hantel', 'Krafttraining', 'Fitness'], fr: ['Haltère', 'Musculation', 'Condition physique'], it: ['Manubrio (pesistica)', 'Allenamento contro resistenza', 'Fitness (sport)'],
      es: ['Mancuerna', 'Entrenamiento de fuerza', 'Fitness'], nl: ['Dumbbell', 'Krachttraining', 'Fitness'], pl: ['Hantle', 'Sprawność fizyczna'],
      sv: ['Hantel', 'Styrketräning'],
    },
  },
  smarthome: {
    queryEn: 'smart plug',
    eurostat: 'I_BEEQU1',
    eurostatName: 'электроника и бытовая техника',
    keywords: {
      de: ['smart steckdose', 'wlan kamera', 'smart glühbirne'], fr: ['prise connectée'], it: ['presa smart wifi'], es: ['enchufe inteligente'],
      nl: ['slimme stekker'], pl: ['gniazdko wifi'], sv: ['smart plugg'],
    },
    topics: {
      de: ['Smart Home', 'Smart Speaker', 'Internet der Dinge'], fr: ['Domotique', 'Enceinte connectée', 'Internet des objets'], it: ['Domotica', 'Altoparlante intelligente', 'Internet delle cose'],
      es: ['Domótica', 'Altavoz inteligente', 'Internet de las cosas'], nl: ['Domotica', 'Slimme speaker', 'Internet der dingen'], pl: ['Automatyka domowa', 'Internet rzeczy'],
      sv: ['Hemautomation', 'Smart högtalare', 'Sakernas internet'],
    },
  },
  skincare: {
    queryEn: 'hyaluronic acid serum',
    eurostat: 'I_BCBW',
    eurostatName: 'косметика и товары для красоты',
    keywords: {
      de: ['hyaluronsäure serum', 'gesichtsserum', 'retinol creme'], fr: ['sérum acide hyaluronique'], it: ['siero acido ialuronico'],
      es: ['sérum ácido hialurónico'], nl: ['hyaluronzuur serum'], pl: ['serum kwas hialuronowy'], sv: ['hyaluronsyra serum'],
    },
    topics: {
      de: ['Retinol', 'Hyaluronsäure', 'Hautpflege'], fr: ['Rétinol', 'Acide hyaluronique', 'Cosmétique'], it: ['Retinolo', 'Acido ialuronico', 'Cosmesi'],
      es: ['Retinol', 'Ácido hialurónico', 'Cosmético'], nl: ['Retinol', 'Hyaluronan', 'Huidverzorging'], pl: ['Retinol', 'Kwas hialuronowy', 'Kosmetyki'],
      sv: ['Retinol', 'Hyaluronan', 'Kosmetika'],
    },
  },
  eco: {
    queryEn: 'bamboo toothbrush',
    eurostat: 'I_BCPH',
    eurostatName: 'товары для уборки и гигиены',
    keywords: {
      de: ['bambus zahnbürste', 'bienenwachstücher', 'wiederverwendbare einkaufstaschen'], fr: ['brosse à dents bambou'], it: ['spazzolino bambù'],
      es: ['cepillo dientes bambú'], nl: ['bamboe tandenborstel'], pl: ['szczoteczka bambusowa'], sv: ['bambu tandborste'],
    },
    topics: {
      de: ['Zero Waste', 'Zahnbürste', 'Bienenwachs'], fr: ['Zéro déchet', 'Brosse à dents', "Cire d'abeille"], it: ['Rifiuti Zero', 'Spazzolino da denti', "Cera d'api"],
      es: ['Cero Desechos', 'Cepillo de dientes'], nl: ['Zero waste', 'Tandenborstel', 'Bijenwas'], pl: ['Zero waste', 'Szczoteczka do zębów', 'Wosk pszczeli'],
      sv: ['Tandborste', 'Bivax'],
    },
  },
};

export const NICHE_IDS = Object.keys(NICHE_CONFIG);

export function nicheConfig(id) {
  const key = Object.hasOwn(NICHE_CONFIG, String(id)) ? String(id) : 'pets';
  return { id: key, ...NICHE_CONFIG[key] };
}

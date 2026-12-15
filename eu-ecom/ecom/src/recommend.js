// Рекомендации: балл от 0 до 100 из живых данных. Что важнее, зависит от выбранной цели.
import { pct, signedPct } from './format.js';
import { PERIODS } from './regions.js';

// Веса: рост за период, рост к прошлому году, сезон впереди, доля покупателей, онлайн-торговля страны.
export const GOALS = {
  balance: { name: 'Сбалансированно', w: { growth: 25, growthYear: 25, next: 20, buyers: 20, retail: 10 } },
  growth: { name: 'Быстрый рост', w: { growth: 45, growthYear: 35, next: 10, buyers: 5, retail: 5 } },
  market: { name: 'Много покупателей', w: { growth: 10, growthYear: 15, next: 10, buyers: 50, retail: 15 } },
  season: { name: 'Скоро сезон', w: { growth: 15, growthYear: 15, next: 60, buyers: 10, retail: 0 } },
};

// Значение, которое даёт ноль баллов, и значение, которое даёт максимум.
const RANGE = { growth: [-30, 30], growthYear: [-30, 30], next: [-30, 30], buyers: [0, 30], retail: [-10, 10] };

export function score(d, goal) {
  // Без роста за период и за год советовать не на чем.
  if (d.growth == null || d.growthYear == null) return null;
  let got = 0;
  let max = 0;
  for (const [k, w] of Object.entries(GOALS[goal].w)) {
    if (d[k] == null) continue;
    const [lo, hi] = RANGE[k];
    got += w * Math.max(0, Math.min(1, (d[k] - lo) / (hi - lo)));
    max += w;
  }
  // Мало просмотров — мало уверенности: такой балл подтягиваем к середине.
  const sure = Math.min(1, d.perDay / 50);
  return Math.round(50 + ((got / max) * 100 - 50) * sure);
}

export const VERDICTS = {
  take: { name: 'Стоит пробовать', tone: 'up' },
  watch: { name: 'Присмотреться', tone: '' },
  skip: { name: 'Не сейчас', tone: 'down' },
};
export const verdict = (s) => (s >= 65 ? 'take' : s >= 45 ? 'watch' : 'skip');

const MONTHS = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'];
export const monthName = (m) => MONTHS[m - 1];

// [подпись, значение, тон]
export function reasons(d, period) {
  const t = (x) => (x > 0 ? 'up' : x < 0 ? 'down' : '');
  return [
    [`Интерес ${PERIODS.find((p) => p.days === period).prev}`, signedPct(d.growth), t(d.growth)],
    period !== 365 && ['К прошлому году', signedPct(d.growthYear), t(d.growthYear)],
    d.next != null && ['Ближайшие 2 месяца, как год назад', signedPct(d.next), t(d.next)],
    d.buyers != null && ['Покупают онлайн', pct(d.buyers), ''],
  ].filter(Boolean);
}

// Дополнительные фильтры по нишам. Одни и те же в «Обзоре», «Идеях», «Подборе» и таблице ниш.
export const FILTERS = {
  trend: ['Тренд', [['all', 'Любой'], ['up', 'Растёт'], ['fast', 'Растёт больше 20%'], ['down', 'Падает']]],
  year: ['К прошлому году', [['all', 'Не важно'], ['up', 'Растёт'], ['down', 'Падает']]],
  season: ['Сезон', [['all', 'Не важно'], ['soon', 'Скоро сезон'], ['even', 'Круглый год'], ['seasonal', 'Сезонные']]],
  buyers: ['Покупают онлайн', [['all', 'Не важно'], ['10', 'От 10%'], ['20', 'От 20%'], ['30', 'От 30%']]],
  interest: ['Просмотров в день', [['all', 'Не важно'], ['100', 'От 100'], ['500', 'От 500'], ['1000', 'От 1 000']]],
};
export const NO_FILTERS = Object.fromEntries(Object.keys(FILTERS).map((k) => [k, 'all']));
export const activeFilters = (f) => Object.values(f).filter((v) => v !== 'all').length;

// d: поля спроса и buyers числом. Если данных для условия нет, ниша его не проходит.
export function passes(d, f) {
  const { trend, year, season, buyers, interest } = f;
  if (trend === 'up' && !(d.growth > 0)) return false;
  if (trend === 'fast' && !(d.growth > 20)) return false;
  if (trend === 'down' && !(d.growth < 0)) return false;
  if (year === 'up' && !(d.growthYear > 0)) return false;
  if (year === 'down' && !(d.growthYear < 0)) return false;
  if (season === 'soon' && !(d.next > 10)) return false;
  if (season === 'even' && d.seasonal !== false) return false;
  if (season === 'seasonal' && d.seasonal !== true) return false;
  if (buyers !== 'all' && !(d.buyers >= Number(buyers))) return false;
  if (interest !== 'all' && !(d.perDay >= Number(interest))) return false;
  return true;
}

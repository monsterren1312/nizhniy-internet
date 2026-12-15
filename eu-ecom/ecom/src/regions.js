// Страны, с которыми работает сайт. vat — обычная ставка НДС в процентах.
export const REGION_INFO = {
  DE: { name: 'Германия', where: 'в Германии', vat: 19 },
  AT: { name: 'Австрия', where: 'в Австрии', vat: 20 },
  FR: { name: 'Франция', where: 'во Франции', vat: 20 },
  IT: { name: 'Италия', where: 'в Италии', vat: 22 },
  ES: { name: 'Испания', where: 'в Испании', vat: 21 },
  NL: { name: 'Нидерланды', where: 'в Нидерландах', vat: 21 },
  PL: { name: 'Польша', where: 'в Польше', vat: 23 },
  SE: { name: 'Швеция', where: 'в Швеции', vat: 25 },
};
export const PERIODS = [
  { days: 30, label: '30 дней', prev: 'к предыдущим 30 дням' },
  { days: 90, label: '90 дней', prev: 'к предыдущим 90 дням' },
  { days: 365, label: 'Год', prev: 'к прошлому году' },
];

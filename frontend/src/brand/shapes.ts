/** Логотип по частям: колос из отдельных зёрен и буквы. На заставке они слетаются со всех сторон. */

/** Левое зерно пары, правое — его зеркало. top — верхний край. */
const grain = (top: number) =>
  `M22 ${top + 12}C22 ${top + 2} 30 ${top - 2} 39 ${top + 2}C64 ${top + 13} 86 ${top + 31} 96.5 ${top + 55}` +
  `L96.5 ${top + 118}C50 ${top + 106} 22 ${top + 70} 22 ${top + 12}Z`

const mirror = 'translate(200 0) scale(-1 1)'

interface Part {
  path: string
  transform?: string
  from: [x: number, y: number, turn: number] // откуда прилетает
  order: number // которым встаёт на место
}

export const TIP: Part = { path: 'M100 0C117 22 123 42 121 61C119 84 111 100 100 113C89 100 81 84 79 61C77 42 83 22 100 0Z', from: [0, -260, 0], order: 8 }
export const STEM = 'M94.5 376H105.5L107 520H93Z'
export const GRAINS: Part[] = [64, 162, 260].flatMap((top, row) => [
  { path: grain(top), from: [-240, 60 - row * 50, -110], order: 6 - row * 2 },
  { path: grain(top), transform: mirror, from: [240, 60 - row * 50, 110], order: 7 - row * 2 },
])

const LETTERS = {
  T: { width: 68, path: 'M0 0H68V22H45V80H23V22H0Z' },
  R: { width: 72, path: 'M0 0H42C60 0 70 10 70 27C70 38 65 46 55 50L72 80H47L33 53H22V80H0ZM22 20V35H39C44 35 47 32 47 27.5C47 23 44 20 39 20Z' },
  A: { width: 76, path: 'M26 0H50L76 80H52L48 66H28L24 80H0ZM38 25L32.5 48H43.5Z' },
  D: { width: 70, path: 'M0 0H32C56 0 70 16 70 40C70 64 56 80 32 80H0ZM22 21V59H31C42 59 47 52 47 40C47 28 42 21 31 21Z' },
  E: { width: 59, path: 'M0 0H58V21H22V30H53V49H22V59H59V80H0Z' },
}

const GAP = 7

/** Буквы слова и где каждая стоит. */
export const WORD: { path: string; x: number }[] = []
export let WORD_WIDTH = -GAP
for (const name of ['T', 'R', 'A', 'D', 'E', 'R'] as const) {
  WORD.push({ path: LETTERS[name].path, x: WORD_WIDTH + GAP })
  WORD_WIDTH += LETTERS[name].width + GAP
}

/** Одинаковые при каждом запуске «случайные» числа: потёртости не должны прыгать. */
function createRandom(seed: number) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647
}

/** Потёртости: точки по площади width × height. */
export function makeSpecks(seed: number, count: number, width: number, height: number, largest: number) {
  const random = createRandom(seed)
  return Array.from({ length: count }, () => ({
    x: Math.round(random() * width),
    y: Math.round(random() * height),
    size: Number((0.6 + random() ** 3 * largest).toFixed(1)),
    opacity: Number((0.15 + random() * 0.6).toFixed(2)),
  }))
}

/** Царапины на буквах. */
export function makeScratches(seed: number, count: number, width: number, height: number) {
  const random = createRandom(seed)
  return Array.from({ length: count }, () => {
    const length = 8 + random() * 34
    const angle = -0.6 - random() * 0.5
    return {
      path: `M${Math.round(random() * width)} ${Math.round(random() * height)}l${Math.round(length * Math.cos(angle))} ${Math.round(length * Math.sin(angle))}`,
      thickness: Number((0.5 + random() * 1.6).toFixed(1)),
      opacity: Number((0.25 + random() * 0.6).toFixed(2)),
    }
  })
}

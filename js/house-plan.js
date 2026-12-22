// The demo house: the pieces, their prices (ReplicatedStorage.Survival.Building) and where each one
// stands. Studs, the game's axes: x right, y up, z towards the viewer; r = quarter turns about y.
export const PIECES = {
  Foundation: { name: 'Фундамент', wood: 4, stick: 0 },
  Wall: { name: 'Стена', wood: 3, stick: 0 },
  Window: { name: 'Окно', wood: 3, stick: 2 },
  Door: { name: 'Дверь', wood: 3, stick: 3 },
  Roof: { name: 'Скат крыши', wood: 3, stick: 2 },
  Chest: { name: 'Сундук', wood: 4, stick: 2 },
};
export const PLAN = [
  ['Foundation', -4, 0, -4, 0], ['Foundation', 4, 0, -4, 0], ['Foundation', -4, 0, 4, 0], ['Foundation', 4, 0, 4, 0],
  ['Wall', -4, 0, -8, 0], ['Wall', 4, 0, -8, 0], ['Wall', -8, 0, -4, 1], ['Wall', 8, 0, -4, 1],
  ['Window', -8, 0, 4, 1], ['Window', 8, 0, 4, 1], ['Window', -4, 0, 8, 0], ['Door', 4, 0, 8, 0],
  ['Roof', -4, 8, -4, 0], ['Roof', 4, 8, -4, 0], ['Roof', -4, 8, 4, 2], ['Roof', 4, 8, 4, 2],
  ['Chest', 13, -1, 5, 0],
].map(([kind, x, y, z, r], i) => ({ i, kind, x, y, z, r }));

const WALLS = ['Wall', 'Window', 'Door'];
const has = (placed, kinds) => PLAN.filter((p) => kinds.includes(p.kind)).every((p) => placed.has(p.i));

// The next free place for a piece, or the reason it cannot stand yet (the game's own rules, shortened)
export function nextSpot(kind, placed) {
  const spot = PLAN.find((p) => p.kind === kind && !placed.has(p.i));
  if (!spot) return { why: 'Для этой детали мест больше нет' };
  if (WALLS.includes(kind) && !has(placed, ['Foundation'])) return { why: 'Сначала положи весь фундамент' };
  if (kind === 'Roof' && !has(placed, WALLS)) return { why: 'Крыше нужны все стены' };
  return { spot };
}
export function cost(placed) {
  let wood = 0, stick = 0;
  for (const p of PLAN) if (placed.has(p.i)) { wood += PIECES[p.kind].wood; stick += PIECES[p.kind].stick; }
  return { wood, stick };
}

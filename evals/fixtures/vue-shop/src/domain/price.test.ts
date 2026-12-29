import { expect, it } from 'vitest';

import { formatCents, lineTotal } from './price';

it('takes a tenth off from ten pieces on', () => {
  expect(lineTotal(200, 9)).toBe(1800);
  expect(lineTotal(200, 10)).toBe(1800);
});

it('writes cents as euros', () => {
  expect(formatCents(1250)).toBe('12.50 €');
});

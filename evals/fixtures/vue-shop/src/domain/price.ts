/** The price of a line of the cart, in cents: from ten pieces on, a tenth off. */
export function lineTotal(priceCents: number, count: number): number {
  const full = priceCents * count;
  return count >= 10 ? Math.round(full * 0.9) : full;
}

export function formatCents(cents: number): string {
  return `${(cents / 100).toFixed(2)} €`;
}

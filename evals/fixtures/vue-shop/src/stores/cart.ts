import { defineStore } from 'pinia';

import type { Product } from '../api/products';
import { lineTotal } from '../domain/price';

export const useCartStore = defineStore('cart', {
  state: () => ({ lines: [] as { product: Product; count: number }[] }),
  getters: {
    total: (state) => state.lines.reduce((sum, line) => sum + lineTotal(line.product.priceCents, line.count), 0),
  },
  actions: {
    add(product: Product) {
      const line = this.lines.find((one) => one.product.id === product.id);
      if (line) line.count += 1;
      else this.lines.push({ product, count: 1 });
    },
  },
});

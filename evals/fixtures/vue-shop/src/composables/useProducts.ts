import { onMounted, ref } from 'vue';

import { ApiError } from '../api/client';
import { listProducts, type Product } from '../api/products';

/** The products of the shop, with the states of their loading. */
export function useProducts() {
  const products = ref<Product[]>([]);
  const failure = ref('');
  const loading = ref(true);
  onMounted(async () => {
    try {
      products.value = await listProducts();
    } catch (error) {
      failure.value = error instanceof ApiError ? 'The products could not be loaded.' : 'You are offline.';
    } finally {
      loading.value = false;
    }
  });
  return { products, failure, loading };
}

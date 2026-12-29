<script setup lang="ts">
import { useProducts } from '../composables/useProducts';
import { formatCents } from '../domain/price';
import { useCartStore } from '../stores/cart';

const { products, failure, loading } = useProducts();
const cart = useCartStore();
</script>

<template>
  <p v-if="loading">Loading</p>
  <p v-else-if="failure" role="alert">{{ failure }}</p>
  <ul v-else>
    <li v-for="product in products" :key="product.id">
      {{ product.name }} {{ formatCents(product.priceCents) }}
      <button @click="cart.add(product)">Add</button>
    </li>
  </ul>
</template>

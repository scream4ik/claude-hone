<script>
import axios from 'axios';

export default {
  data() {
    return { orders: [] };
  },
  created() {
    axios.get('/api/orders').then((response) => {
      this.orders = response.data;
    });
  },
  methods: {
    price(order) {
      const total = order.priceCents * order.count;
      return ((order.count >= 10 ? total * 0.9 : total) / 100).toFixed(2) + ' EUR';
    },
  },
};
</script>

<template>
  <ul>
    <li v-for="order in orders" :key="order.id">{{ order.name }} {{ price(order) }}</li>
  </ul>
</template>

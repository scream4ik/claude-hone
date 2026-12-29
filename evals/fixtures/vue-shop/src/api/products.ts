import { request } from './client';

export interface Product {
  id: string;
  name: string;
  priceCents: number;
}

export function listProducts(): Promise<Product[]> {
  return request<Product[]>('/products');
}

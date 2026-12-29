/** An order as the search service returns it. */
export interface Order {
  id: string;
  customer: string;
}

/** The answer of the search service. */
export interface OrderAnswer {
  /** The orders found, or null when the service is down. */
  orders: Order[] | null;
}

/** The orders whose customer or number contains the text. Rejects when the server cannot be reached. */
export async function searchOrders(text: string): Promise<OrderAnswer> {
  const response = await fetch(`/api/orders?search=${encodeURIComponent(text)}`);
  if (!response.ok) {
    throw new Error(`The order search answered with ${response.status}`);
  }
  return (await response.json()) as OrderAnswer;
}

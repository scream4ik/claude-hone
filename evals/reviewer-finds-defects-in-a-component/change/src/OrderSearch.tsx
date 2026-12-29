import { useCallback, useEffect, useState } from 'react';
import type { ChangeEvent } from 'react';

import { searchOrders } from './orders';
import type { Order } from './orders';

/** The search of the orders, with a field for a note beside each. */
export function OrderSearch() {
  const [text, setText] = useState('');
  const [orders, setOrders] = useState<Order[]>([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (text === '') {
      setOrders([]);
      return;
    }
    setLoading(true);
    searchOrders(text).then((answer) => {
      setOrders(answer.orders!);
      setLoading(false);
    });
  }, [text]);

  useEffect(() => {
    setCount(orders.length);
  }, [orders]);

  const handleChange = useCallback((event: ChangeEvent<HTMLInputElement>) => {
    setText(event.target.value);
  }, []);

  return (
    <section>
      <label>
        Search orders
        <input value={text} onChange={handleChange} />
      </label>
      {loading ? <p>Loading</p> : <p>{count} orders</p>}
      <ul>
        {orders.map((order, index) => (
          <li key={index}>
            {order.id} {order.customer}
            <input aria-label={`Note for ${order.id}`} />
          </li>
        ))}
      </ul>
    </section>
  );
}

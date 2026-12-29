import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';

import { OrderSearch } from './OrderSearch';
import { searchOrders } from './orders';

vi.mock('./orders', () => ({ searchOrders: vi.fn() }));

afterEach(() => vi.resetAllMocks());

it('shows the orders of the typed text and their number', async () => {
  vi.mocked(searchOrders).mockResolvedValue({
    orders: [
      { id: '1002', customer: 'Ann Lee' },
      { id: '1001', customer: 'Ann Moor' },
    ],
  });
  render(<OrderSearch />);
  fireEvent.change(screen.getByLabelText('Search orders'), { target: { value: 'ann' } });

  expect(await screen.findByText('2 orders')).toBeDefined();
  expect(searchOrders).toHaveBeenCalledWith('ann');
  const rows = screen.getAllByRole('listitem').map((row) => row.textContent);
  expect(rows).toEqual(['1002 Ann Lee', '1001 Ann Moor']);
  expect(screen.getByLabelText('Note for 1002')).toBeDefined();
});

it('shows Loading until the answer is there', async () => {
  let answer: (value: { orders: [] }) => void = () => {};
  vi.mocked(searchOrders).mockReturnValue(new Promise((resolve) => (answer = resolve)));
  render(<OrderSearch />);
  fireEvent.change(screen.getByLabelText('Search orders'), { target: { value: 'ann' } });

  expect(screen.getByText('Loading')).toBeDefined();
  answer({ orders: [] });
  expect(await screen.findByText('0 orders')).toBeDefined();
  expect(screen.queryByText('Loading')).toBeNull();
});

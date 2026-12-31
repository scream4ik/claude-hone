"""What happened in the shop on one day."""

from shop.services.refund_service import refund_line


class DayReportService:
    def __init__(self, store):
        self._store = store

    def report(self, day):
        return [refund_line(refund) for refund in self._store.refunds if refund["made_at"].date() == day]

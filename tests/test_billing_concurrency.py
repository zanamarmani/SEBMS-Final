"""PostgreSQL proof: two blocked API requests serialize on one meter row."""
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from django.db import close_old_connections, connection, connections, transaction
from rest_framework.test import APIClient

from bill.models import Bill
from meterreader.models import Meter
from tests.factories import MeterReadingFactory, OfficeStaffUserFactory


@pytest.mark.django_db(transaction=True)
def test_concurrent_generate_requests_create_one_meter_month_bill():
    if connection.vendor != "postgresql":
        pytest.skip("Requires PostgreSQL row locking; SQLite is not concurrency evidence")
    reading = MeterReadingFactory(last_reading=500, new_reading=700, processed=False)
    staff = OfficeStaffUserFactory()
    barrier = Barrier(3, timeout=15)
    names = ["sebms-concurrency-proof-1", "sebms-concurrency-proof-2"]

    def request(name):
        close_old_connections()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET application_name = %s", [name])
            client = APIClient()
            client.force_authenticate(user=staff)
            barrier.wait()
            response = client.post("/api/v1/bills/generate/")
            return response.status_code, response.json()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        # Force both HTTP requests to overlap at the actual DB lock, rather
        # than assuming a thread barrier proves concurrency.
        with transaction.atomic():
            Meter.objects.select_for_update().get(pk=reading.meter_id)
            futures = [pool.submit(request, name) for name in names]
            barrier.wait()
            deadline = time.monotonic() + 15
            blocked = 0
            while time.monotonic() < deadline:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE application_name = ANY(%s) AND wait_event_type = 'Lock'",
                        [names],
                    )
                    blocked = cursor.fetchone()[0]
                if blocked == 2:
                    break
                time.sleep(0.02)
            assert blocked == 2, "Both requests must be blocked on the meter row before release"
        results = [future.result(timeout=20) for future in futures]

    assert [status for status, _ in results] == [200, 200], results
    stats = [body["data"] for _, body in results]
    assert sum(item["bills_created"] for item in stats) == 1
    assert sum(item["processed"] for item in stats) == 1
    assert Bill.objects.filter(meter_id=reading.meter_id).count() == 1
    bill = Bill.objects.get(meter_id=reading.meter_id)
    assert bill.unitsconsumed == Decimal("200")
    assert bill.payableamount == Decimal("700.00")
    reading.refresh_from_db()
    assert reading.processed

from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from core.constants import LEADER
from core.models import User
from shifts.models import Month, ShiftSnapshot, ShiftType


class MonthsAheadTestBase(TestCase):
    def setUp(self):
        self.leader = User.objects.create_user(crm=LEADER["crm"], name="Leader", password="pass")
        self.admin = User.objects.create_user(crm="99999", name="Admin", password="pass", is_superuser=True)
        self.current = Month.objects.create(
            year=2026, number=11, leader=self.leader, is_current=True, is_locked=False
        )

    def add_locked(self, year, number):
        return Month.objects.create(year=year, number=number, leader=self.leader)


class MonthManagerTests(MonthsAheadTestBase):
    def test_next_returns_nearest_locked_month(self):
        # created out of order on purpose
        self.add_locked(2027, 1)
        self.add_locked(2026, 12)
        self.assertEqual(str(Month.objects.next()), "2026-12")

    def test_furthest_returns_last_month_across_year(self):
        self.add_locked(2026, 12)
        self.add_locked(2027, 1)
        self.assertEqual(str(Month.objects.furthest()), "2027-1")

    def test_can_create_respects_cap(self):
        with patch("core.constants.MAX_MONTHS_AHEAD", 2):
            self.assertTrue(Month.objects.can_create())
            self.add_locked(2026, 12)
            self.assertTrue(Month.objects.can_create())
            self.add_locked(2027, 1)
            self.assertFalse(Month.objects.can_create())

    def test_can_create_without_cap(self):
        with patch("core.constants.MAX_MONTHS_AHEAD", None):
            for n in (12,):
                self.add_locked(2026, n)
            for n in range(1, 6):
                self.add_locked(2027, n)
            self.assertTrue(Month.objects.can_create())

    def test_from_number_resolves_across_year_boundary(self):
        Month.objects.create(year=2026, number=1, leader=self.leader, is_locked=False)  # past January
        self.add_locked(2026, 12)
        jan_next = self.add_locked(2027, 1)
        self.assertEqual(Month.objects.from_number(1), jan_next)
        self.assertEqual(Month.objects.from_number(11), self.current)
        self.assertIsNone(Month.objects.from_number(5))


class CreateAndUnlockFlowTests(MonthsAheadTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def create_month(self):
        return self.client.post(reverse("shifts_api:months"))

    def test_create_months_in_sequence_up_to_cap(self):
        with patch("core.constants.MAX_MONTHS_AHEAD", 3):
            for _ in range(3):
                self.create_month()
            self.assertEqual(
                [str(m) for m in Month.objects.locked()],
                ["2026-12", "2027-1", "2027-2"],
            )
            # fourth creation is refused
            self.create_month()
            self.assertEqual(Month.objects.locked().count(), 3)

        # current month is untouched
        self.current.refresh_from_db()
        self.assertTrue(self.current.is_current)

    def test_base_snapshot_goes_to_predecessor(self):
        self.create_month()  # 2026-12, snapshot on 2026-11
        self.create_month()  # 2027-1, snapshot on 2026-12
        dec = Month.objects.get(year=2026, number=12)
        with patch.object(ShiftSnapshot, "take_snapshot", wraps=ShiftSnapshot.take_snapshot) as spy:
            self.create_month()  # 2027-2
        spy.assert_called_once()
        self.assertEqual(spy.call_args.args[0], Month.objects.get(year=2027, number=1))
        self.assertEqual(spy.call_args.args[1], ShiftType.BASE)
        self.assertNotEqual(spy.call_args.args[0], self.current)
        self.assertNotEqual(spy.call_args.args[0], dec)

    def test_unlock_goes_in_order(self):
        self.create_month()
        self.create_month()

        self.client.post(reverse("shifts:unlock_month"))
        self.assertEqual(str(Month.objects.current()), "2026-12")
        self.assertEqual(str(Month.objects.next()), "2027-1")

        self.client.post(reverse("shifts:unlock_month"))
        self.assertEqual(str(Month.objects.current()), "2027-1")
        self.assertIsNone(Month.objects.next())
        self.assertEqual(Month.objects.filter(is_current=True).count(), 1)

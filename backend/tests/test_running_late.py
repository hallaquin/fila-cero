import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Counter, Service, TicketStatus
from app.queue_service import QueueError, call_next, create_ticket, finish, people_ahead, set_hold
from app.schemas import TicketCreate


class RunningLate(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine, expire_on_commit=False)()
        service = Service(id=1, name="Información", prefix="A")
        self.counter = Counter(id=1, name="Taquilla 1", services=[service])
        self.db.add(self.counter)
        self.db.commit()
        self.tickets = [create_ticket(self.db, TicketCreate(
            service_id=1, name="Ana Díaz", pin="1234", document_type="CEDULA",
            document_prefix="V", document_number=str(20_000_000 + n))) for n in range(4)]

    def attend_next(self):
        code = call_next(self.db, self.counter).code
        finish(self.db, self.counter, TicketStatus.SERVED)
        return code

    def test_others_pass_and_the_place_is_kept(self):
        first = self.tickets[0]
        set_hold(self.db, first, True)
        self.assertEqual(self.attend_next(), "A-002")
        self.assertEqual(self.attend_next(), "A-003")
        set_hold(self.db, first, False)  # arrived: next, before A-004
        self.assertEqual(people_ahead(self.db, first), 0)
        self.assertEqual(self.attend_next(), "A-001")
        self.assertEqual(self.attend_next(), "A-004")

    def test_several_late_keep_their_order(self):
        set_hold(self.db, self.tickets[1], True)
        set_hold(self.db, self.tickets[0], True)
        self.assertEqual(self.attend_next(), "A-003")
        set_hold(self.db, self.tickets[1], False)
        set_hold(self.db, self.tickets[0], False)
        self.assertEqual([self.attend_next(), self.attend_next()], ["A-001", "A-002"])

    def test_those_late_are_not_called(self):
        for ticket in self.tickets:
            set_hold(self.db, ticket, True)
        with self.assertRaises(QueueError):
            call_next(self.db, self.counter)

    def test_only_while_waiting(self):
        call_next(self.db, self.counter)
        with self.assertRaises(QueueError):
            set_hold(self.db, self.tickets[0], True)


if __name__ == "__main__":
    unittest.main()

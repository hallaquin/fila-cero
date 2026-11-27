import unittest

from pydantic import ValidationError

from app.routers.auth import AccessPasswordIn
from app.schemas import TicketCreate

VALID = {"service_id": 1, "name": "Ana Díaz", "pin": "1234", "document_type": "CEDULA",
         "document_prefix": "V", "document_number": "12345678"}


def ticket(**changes) -> TicketCreate:
    return TicketCreate(**{**VALID, **changes})


class TicketValidation(unittest.TestCase):
    def test_accepts_usual_names_and_documents(self):
        t = ticket(name="  María José   D’Ávila-Pérez ", document_number="V-12.345.678")
        self.assertEqual(t.name, "María José D’Ávila-Pérez")
        self.assertEqual(t.document_id, "V-12345678")

    def test_rejects_meaningless_input(self):
        cases = [{"name": "123"}, {"name": "  "}, {"name": "@@##"}, {"document_number": "abc12345"},
                 {"document_number": "12"}, {"pin": "12a4"}, {"pin": "²²²²"},
                 {"contact_channel": "email", "contact": "hola"},
                 {"contact_channel": "telegram", "contact": "mi usuario"}]
        for change in cases:
            with self.subTest(change), self.assertRaises(ValidationError):
                ticket(**change)

    def test_web_channel_keeps_no_contact(self):
        self.assertEqual(ticket(contact="<script>").contact, "")

    def test_new_access_password_cannot_be_blank(self):
        with self.assertRaises(ValidationError):
            AccessPasswordIn(manager_password="Encargado2026!", new_password=" " * 8)


if __name__ == "__main__":
    unittest.main()

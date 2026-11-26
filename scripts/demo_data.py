"""Fills a running Fila Cero with fictitious tickets, to show or record the system.

It only uses the public API, like a real citizen and a real operator would.
To start over: docker compose down -v && docker compose up -d

Usage: python3 scripts/demo_data.py [http://localhost:8080]
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
OPERATOR_PASSWORD = os.getenv("OPERATOR_ACCESS_PASSWORD", "Taquilla2026!")
DEMO_PIN = "1234"

# (service id, name). Services: 1 information, 2 documents, 3 certificates.
PEOPLE = [
    (1, "María González"), (2, "José Rodríguez"), (3, "Ana Martínez"), (1, "Luis Hernández"),
    (2, "Carmen Pérez"), (1, "Pedro Sánchez"), (3, "Rosa Ramírez"), (2, "Carlos Torres"),
    (1, "Elena Flores"), (2, "Miguel Rivas"), (3, "Julia Mendoza"), (1, "Andrés Castillo"),
]


def call(path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    method = "GET" if body is None else "POST"
    request = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def create_tickets():
    created = 0
    for number, (service_id, name) in enumerate(PEOPLE, start=1):
        try:
            call("/api/tickets", {
                "service_id": service_id, "name": name, "pin": DEMO_PIN,
                "document_type": "CEDULA", "document_prefix": "V",
                "document_number": str(20_000_000 + number),
            })
            created += 1
        except urllib.error.HTTPError as error:
            if error.code != 409:  # 409: this person already has an active ticket
                raise
    return created


def attend(counter_id, absent_first):
    """Leaves the counter attending someone, so the waiting-room screen has calls."""
    token = call("/api/auth/login", {"counter_id": counter_id, "password": OPERATOR_PASSWORD})["token"]
    if call("/api/operator/counter", token=token)["current"]:
        return
    call("/api/operator/call-next", {}, token)
    if absent_first:  # an extra call in the history, without distorting the average attention time
        call("/api/operator/absent", {}, token)
        call("/api/operator/call-next", {}, token)


def main():
    print(f"Turnos creados: {create_tickets()}")
    try:
        attend(1, absent_first=True)
        attend(2, absent_first=False)
    except urllib.error.HTTPError as error:
        if error.code != 401:
            raise
        print("La clave de operador no es la inicial (fue cambiada): no se llamó ningún turno.")
        print("Indíquela en la variable OPERATOR_ACCESS_PASSWORD o reinicie los datos.")
    for service in call("/api/services"):
        print(f"  {service['name']}: {service['waiting']} en espera")
    print(f"Para consultar un turno: cédula V-20000012, PIN {DEMO_PIN}")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as error:
        raise SystemExit(f"No se pudo completar ({error}). ¿Está el sistema en {BASE_URL}?")

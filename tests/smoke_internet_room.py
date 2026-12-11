"""Open a temporary room and verify a guest round trip through the public HTTPS route."""

import argparse
import socket
from time import monotonic, sleep
from unittest.mock import patch

from internet_tunnel import TUNNEL_DOMAIN
from room import INTERNET_JOIN_DNS_SECONDS, RoomSession


def wait_for(session, predicate, seconds):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        state = session.snapshot()
        if state.error:
            raise AssertionError(state.error)
        if predicate(state):
            return state
        sleep(0.15)
    raise AssertionError("Internet-Raum hat den erwarteten Zustand nicht erreicht.")


def main():
    host = RoomSession("Test-Gastgeber", internet=True)
    guest = None
    try:
        invited = wait_for(host, lambda state: state.code.startswith("NET."), 115)
        print("Internet-Raum geoeffnet. Testgast tritt bei.", flush=True)
        guest = RoomSession("Test-Gast", invited.code)
        wait_for(guest, lambda state: len(state.members) == 2, INTERNET_JOIN_DNS_SECONDS + 15)
        host.update(True, True, 67, "downed")
        state = wait_for(guest, lambda state: any(row.health == 67 and row.status == "downed"
                                                  for row in state.members if not row.own), 5)
        assert not state.message
        guest.update(False, False, None, None)
        wait_for(guest, lambda state: len(state.members) == 2 and
                 all(row.health is None and row.status is None for row in state.members), 7)
        guest.update(False, True, None, None)
        host.update(True, True, 67, "downed")
        wait_for(guest, lambda state: any(row.health == 67 for row in state.members), 5)
        host.update(False, True, 67, "downed")
        wait_for(guest, lambda state: len(state.members) == 2 and
                 all(row.health is None and row.status is None for row in state.members), 7)
    except AssertionError:
        problem = host.snapshot().error
        if problem:
            print(f"Test-Gastgeber meldet {problem}", flush=True)
        raise
    finally:
        if guest is not None:
            guest.close(wait=True)
        host.close(wait=True)
    print("Internet-Raum über HTTPS erreicht. Beitritt, HP und Status sowie beide Freigaben geprüft.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate-dns-failure", action="store_true")
    if parser.parse_args().simulate_dns_failure:
        getaddrinfo = socket.getaddrinfo

        def getaddrinfo_without_tunnel_host(host, *args, **kwargs):
            if isinstance(host, str) and host.endswith(f".{TUNNEL_DOMAIN}"):
                raise socket.gaierror(socket.EAI_NONAME, "Simulated system DNS failure")
            return getaddrinfo(host, *args, **kwargs)

        with patch("socket.getaddrinfo", getaddrinfo_without_tunnel_host):
            main()
        print("Beide Helfer haben den Tunnel ohne Aufloesung durch das System-DNS erreicht.")
    else:
        main()

import os
import unittest
from unittest.mock import AsyncMock, patch

with patch.dict(os.environ, DOT_KEY="x"*48, FLIGHTY_TOKEN="dummy"):
    import app

flight = dict(id="00000000-0000-4000-8000-000000000001", airline={"iata":"UA"},
              flightNumber="857", departure={}, arrival={})
empty = dict(flights=[], next_offset=None)
saved = dict(flights=[dict(id=flight["id"], is_mine=True)], next_offset=None)


class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_add(self):
        for matches, snapshots, expected, calls in [
            ([], [], "not added", 0),
            ([flight, flight], [], "not added", 0),
            ([flight], [saved], "already tracked", 0),
            ([flight], [empty, saved], "added", 1),
            ([flight], [empty, empty], "unconfirmed, check Flighty", 1),
        ]:
            with patch.object(app, "lookup", AsyncMock(return_value=matches)), \
                 patch.object(app.service, "list_flights", AsyncMock(side_effect=snapshots)), \
                 patch.object(app.client, "request", AsyncMock()) as write:
                result = await app.add_flight("UA857", "2027-02-17")
                self.assertEqual(result["status"], expected)
                self.assertEqual(write.await_count, calls)

    def test_route(self):
        route = app.describe(dict(flight, departure={"airport":{"iata":"SFO"}},
                                  arrival={"scheduledAirport":{"iata":"PVG"}}))
        self.assertEqual((route["origin"], route["destination"]), ("SFO", "PVG"))

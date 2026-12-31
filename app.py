"""Single-account Flighty bridge. Only the three tools below are published."""
import asyncio
import hmac
import os
import re
from datetime import date
from uuid import UUID

from flighty_mcp.client import FlightyClient
from flighty_mcp.service import FlightyService
from mcp.server.mcpserver import MCPServer
from starlette.responses import PlainTextResponse

token = os.environ["FLIGHTY_TOKEN"]
key = os.environ["DOT_KEY"]
if not token or len(key) < 40:
    raise RuntimeError("Missing credentials")
client = FlightyClient()
service = FlightyService(client)
server = MCPServer("Flighty for MyDot", log_level="WARNING")
lock = asyncio.Lock()


async def lookup(code, day):
    match = re.fullmatch(r"([A-Z0-9]{2})\s*([0-9]{1,4})", code.strip().upper())
    if not match or date.fromisoformat(day).isoformat() != day:
        raise ValueError("Use an IATA flight number and YYYY-MM-DD")
    carrier, number = match.groups()
    airlines = (await service.search_catalog(token, "remoteAirline", carrier, 100))["results"]
    ids = {a["id"] for a in airlines if a.get("iata") == carrier}
    if len(ids) != 1:
        raise ValueError("Airline not uniquely identified")
    result = await client.request("search_flights", token, payload={
        "departureDate": day, "via": "",
        "flightNumberSearch": {"airlineId": ids.pop(), "flightNumber": number}
    }, include_connectivity=False)
    data = result["data"]
    return data.get("response", data).get("flights", [])


def describe(f):
    def airport(end):
        return (f[end].get("scheduledAirport") or f[end].get("airport") or {}).get("iata")
    return {"flight": f["airline"].get("iata", "") + str(f["flightNumber"]),
            "origin": airport("departure"), "destination": airport("arrival"),
            "departure": f["departure"].get("schedule", {}).get("gateOriginal")}


@server.tool()
async def search_flights(flight_number: str, departure_date: str) -> list[dict]:
    """Find a flight by IATA number (UA857) and local departure date (YYYY-MM-DD)."""
    return [describe(f) for f in await lookup(flight_number, departure_date)]


@server.tool()
async def list_flights() -> list[dict]:
    """Show up to 50 upcoming My Flights with local times."""
    rows = await service.list_flights(token, when="upcoming", mine_only=True, archived=False)
    return [{"flight": r["flight_number"], "origin": r["origin"]["iata"],
             "destination": r["destination"]["iata"], "departure": r["departure_local"]}
            for r in rows["flights"]]


@server.tool()
async def add_flight(flight_number: str, departure_date: str) -> dict:
    """Only on explicit request, add one unique IATA flight to My Flights. Use YYYY-MM-DD local departure date."""
    async with lock:
        matches = await lookup(flight_number, departure_date)
        if len(matches) != 1:
            return {"status": "not added", "matches": len(matches)}
        f = matches[0]
        info = describe(f)
        fid = str(UUID(f["id"]))

        async def check():
            rows = await service.list_flights(token, start_date=departure_date,
                                              end_date=departure_date, limit=200, refresh=True)
            if rows["next_offset"] is not None:
                raise ValueError("Too many flights to check")
            return next((r for r in rows["flights"] if r["id"] == fid), None)

        existing = await check()
        if existing:
            return dict(info, status="already tracked", mine=existing["is_mine"])
        await client.request("subscribe_flight", token, path={"flight_id": fid},
                             params={"is_passenger": "true"})
        saved = await check()
        return dict(info, status="added" if saved and saved["is_mine"] else "unconfirmed, check Flighty")


mcp = server.streamable_http_app(host="0.0.0.0", stateless_http=True, json_response=True,
                                 max_request_body_size=65536)


async def app(scope, receive, send):
    if scope["type"] == "http":
        if scope["path"] == "/health":
            return await PlainTextResponse("ok")(scope, receive, send)
        headers = dict(scope["headers"])
        if not hmac.compare_digest(headers.get(b"authorization", b""), b"Bearer " + key.encode()):
            return await PlainTextResponse("Unauthorized", 401, headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
    await mcp(scope, receive, send)

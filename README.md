# Flighty for MyDot

I wanted to tell my assistant “Add UA857 to Flighty” while my Mac was asleep. This is my personal experiment in making that work with a small, self-hosted [Model Context Protocol](https://modelcontextprotocol.io/) server.

**This is an unofficial personal project.** Flighty has no affiliation with it and hasn't endorsed it. I built it to explore a workflow for myself. I don't run a public service, offer support, or guarantee that it will keep working. It uses [swiftyspiffy/flighty-mcp](https://github.com/swiftyspiffy/flighty-mcp) to talk to an undocumented API. Flighty can change that API or revoke credentials at any time.

## What you can ask

| Example request | Tool | What happens |
| --- | --- | --- |
| “Find UA857 on February 17, 2027.” | `search_flights` | Looks up the schedule without saving it. |
| “Add that flight to My Flights.” | `add_flight` | Checks for a unique match and duplicates, adds the flight, then reads it back. |
| “What am I flying next?” | `list_flights` | Returns up to 50 upcoming personal flights with local times. |

Use a two-character airline code and the departure airport's local date in YYYY-MM-DD format. If a result is ambiguous or an add comes back unconfirmed, check Flighty before retrying. Remove flights in the Flighty app. The server has no delete tool.

## Before you try it

Run your own instance for **one account**. Anyone with your MCP key can view your upcoming travel and add flights. A client can invoke the write tool without a separate confirmation screen. Enable tool approval in your client if you want to review each change.

The server holds a more powerful Flighty account credential. Only proceed if you trust your host and understand that risk. Keep your diagnostic file, tokens, and keys out of chat, source control, issue reports, and build contexts. Review Flighty's terms before use. Account features may vary. This project makes no promise about subscription requirements.

## Deploy your own copy on Fly.io

You need Python 3.14, the [Fly CLI](https://fly.io/docs/flyctl/install/), a Fly account, and an MCP client that supports Streamable HTTP with a custom bearer token. Fly usage can incur charges. The included configuration uses one small machine in San Jose that stops when idle. Change `primary_region` in `fly.toml` if needed.

1. Clone the repo, sign in, and pick a globally unique app name.

   ```sh
   git clone https://github.com/VincentZhao12/flighty-dot.git
   cd flighty-dot
   python3.14 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   .venv/bin/python -m unittest
   fly auth login
   export APP=replace-with-your-own-app-name
   fly apps create "$APP"
   ```

2. Generate a random password of at least 40 characters in your password manager for `DOT_KEY`. Use a new key dedicated to this server. Follow the [upstream account setup guide](https://github.com/swiftyspiffy/flighty-mcp#1-get-your-flighty-token) for your own Flighty account. Keep the diagnostic file outside the checkout.

3. Run the following in the same terminal. It prompts privately for both values and sends them to Fly's secret store through standard input. Only enter the individual credential values, never the entire diagnostic file.

   ```sh
   .venv/bin/python - <<'PY'
   import getpass, os, subprocess
   key = getpass.getpass("New MCP key (DOT_KEY): ")
   token = getpass.getpass("Flighty account token: ")
   if len(key) < 40 or not token or not key.isascii():
       raise SystemExit("Use a long ASCII key and a nonempty account token.")
   import json
   data = f"DOT_KEY={json.dumps(key)}\nFLIGHTY_TOKEN={json.dumps(token)}\n"
   subprocess.run(["fly", "secrets", "import", "--stage", "-a", os.environ["APP"]],
                  input=data, text=True, check=True)
   PY
   fly deploy --remote-only --ha=false -a "$APP"
   fly status -a "$APP"
   echo "https://$APP.fly.dev/mcp"
   ```

4. Add the printed URL to your MCP client. Select Streamable HTTP and enter only `DOT_KEY` in the bearer token field. For clients that take raw headers, use `Authorization: Bearer <DOT_KEY>`. OAuth discovery is unavailable. Never give your assistant the Flighty account token.

5. Start with a flight search. Check the route and date, then explicitly ask to add it and verify the result in Flighty. Allow extra time for cold starts and the first account sync.

## Maintenance

A request to `/health` only confirms the process is up. A successful `list_flights` call checks account access. HTTP 401 at the MCP endpoint usually means the client key is missing or incorrect. If the account credential expires or a secret leaks, replace the affected credential, repeat step 3, and update your client if the MCP key changed. Contact Flighty support if you need to invalidate an account credential.

Deploy updates manually with the same deploy command. To stop hosting permanently, remove your own app through the Fly dashboard.

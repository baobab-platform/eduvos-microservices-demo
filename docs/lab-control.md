# Optional Lab control API

Start the local launcher explicitly. The controller listens only at `http://127.0.0.1:18190`. Orders and Inventory retain their existing business contracts. The guided project has separate volumes.

| Method and path | Scope |
| --- | --- |
| GET `/lab/status` | Observed Docker service state, applied Inventory delay, restoration marker and fixed project name |
| POST `/lab/action` | One of the four allowlisted lifecycle operations |
| GET `/lab/recovery` | Host status and restoration page for use while Orders is unavailable |

The first two endpoints require the capability in `X-TradeLab-Token`. POST must have the exact local Origin plus an `application/json` body of at most 4096 bytes. An unexpected Host is rejected. No cross-origin permission is granted.

Accepted payloads are `{"action":"stop-inventory"}`, `{"action":"restore-defaults"}`, `{"action":"restart-orders"}`, and `{"action":"set-delay","seconds":1.5}`. Delay is limited to 0–2 seconds in steps of 0.5. Unexpected fields or action names are rejected. Requests do not accept shell expressions, filesystem paths, project names or service names.

200 means the action and its lifecycle observation completed. 400 indicates invalid input, 401 a missing or invalid capability, 403 an invalid Origin or Host, 409 a mutation already in progress, 415 an unsupported request content type, and 503 an unavailable or unverified lifecycle operation. A timeout does not guarantee that a Docker operation was cancelled. Inspect and restore defaults before interpreting the result.

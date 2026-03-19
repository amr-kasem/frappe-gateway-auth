# Frappe Gateway Auth

A Frappe app that replaces cookie/session-based authentication with trusted API gateway headers. Designed for deploying Frappe behind an API gateway (Kong, Traefik, Envoy, etc.) in containerized/microservice environments.

## How It Works

When Frappe sits behind an API gateway that handles authentication, this app:

1. Reads a user identifier (UUID) from a gateway-injected request header
2. Resolves it to a Frappe user via a fast indexed lookup
3. On first encounter, provisions a shadow user by calling an internal user profile service
4. Maps external roles to Frappe roles via a configurable mapping table
5. Sets `frappe.session.user` — Frappe proceeds as if the user logged in normally

No cookies, no CSRF tokens, no Frappe login flow. The gateway is the sole authentication authority.

## Requirements

- Frappe Framework >= 15.0
- An API gateway that injects a user identity header on every request
- An internal `/userprofile` endpoint that returns user data by ID
- All traffic to Frappe **must** pass through the gateway (no direct access)

## Installation

```bash
bench get-app https://github.com/yourorg/frappe-gateway-auth.git
bench --site your-site install-app frappe_gateway_auth
```

### Disable CSRF

Since the gateway is the trust boundary, CSRF protection is not needed:

```bash
bench --site your-site set-config ignore_csrf 1
```

## Configuration

After installation, configure via **Gateway Auth Settings** in the Frappe desk:

| Setting | Description |
|---|---|
| **User Profile URL** | Internal URL of the user profile service (e.g. `http://userprofile-svc/userprofile`) |
| **User ID Header** | Request header name injected by the gateway (default: `X-User-Id`) |
| **Role Mapping** | Table mapping external role names to Frappe roles |

### Role Mapping

Add rows to map your gateway's role vocabulary to Frappe roles:

| External Role | Frappe Role |
|---|---|
| `admin` | `Moderator` |
| `instructor` | `Course Creator` |
| `evaluator` | `Batch Evaluator` |
| `student` | `LMS Student` |

One external role can map to multiple Frappe roles (add multiple rows with the same external role name). Only roles present in the mapping table are managed — system-assigned roles are never touched.

## User Profile Service Contract

The app calls `GET {userprofile_url}/{uuid}` on first encounter with a new user ID. The service must return JSON:

```json
{
  "email": "user@example.com",
  "full_name": "Jane Doe",
  "first_name": "Jane",
  "last_name": "Doe",
  "roles": ["instructor", "admin"]
}
```

| Field | Required | Description |
|---|---|---|
| `email` | Yes | Used as Frappe's primary user identifier |
| `full_name` | No | Display name |
| `first_name` | No | Falls back to first word of `full_name` |
| `last_name` | No | Optional |
| `roles` | No | List of external role strings to map |

Non-200 responses fail closed — no partial user record is created.

## Architecture

```
API Gateway
  ├── authenticates request
  ├── injects X-User-Id header
  └── forwards to Frappe
        │
        ├── auth hook reads X-User-Id
        ├── looks up User by username (indexed)
        ├── if new → calls /userprofile → creates shadow user → maps roles
        ├── sets frappe.session.user
        └── request proceeds normally
```

Shadow users are created as `Website User` type with no password. The UUID is stored in the `username` field for fast lookup. Frappe needs these records for `doc.owner`, permission queries, and role resolution.

## Health Checks

`/api/method/ping` is excluded from the auth hook and responds without requiring the identity header. Use this for liveness probes.

## License

AGPL-3.0

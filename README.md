# Demo — AAP Event-Driven Ansible project

Git project layout for **Ansible Automation Platform** Automation Decisions (EDA). Rulebooks live under `extensions/eda/rulebooks/` at the repository root.

## Repository layout

```text
├── inventory.yml
├── requirements.yml
├── vars/
│   └── cert_monitor.yml          # Example endpoints and poll intervals
├── playbooks/
│   ├── HelloWorld.yml
│   └── create_jira_cert_ticket.yml
└── extensions/
    └── eda/
        ├── plugins/
        │   └── event_source/
        │       └── cert_expiry_check.py
        └── rulebooks/
            ├── demo_controller_rulebook.yml
            ├── cert_expiry_jira.yml
            └── cert_expiry_webhook_demo.yml
```

Do not add a legacy top-level `rulebooks/` directory if `extensions/eda/rulebooks/` exists — EDA only imports from the extensions path when both are present.

## Rulebooks

### `demo_controller_rulebook.yml`

Uses `ansible.eda.range` (test events) and launches job template **Demo Hello World** when `event.i == 1`.

### `cert_expiry_jira.yml`

Monitors TLS certificate expiration and opens a Jira issue when **7 or fewer days** remain.

| Source | Purpose |
|--------|---------|
| `cert_expiry_check` | Project plugin that polls `vars/cert_monitor.yml` endpoints (or activation extra vars) |
| `ansible.eda.webhook` | Optional inbound events from external monitoring (payload must include `event_type`, `days_left`, etc.) |

Rules (both require `days_left <= 7`):

- **Polled certificate expires within 7 days** — fired by `cert_expiry_check`
- **Webhook certificate expires within 7 days** — fired by external POSTs to the activation webhook port

Action: `run_job_template` → **Create Jira Certificate Ticket** (`playbooks/create_jira_cert_ticket.yml`).

### `cert_expiry_webhook_demo.yml` (no Jira)

Webhook-only demo for live presentations: uses **`de-minimal`** (no custom event-source plugin). Fires when `days_left <= 7` and runs job template **Certificate Expiry Demo** (`playbooks/cert_expiry_demo_action.yml`) — green job, debug output only.

For managed activations, use `run_job_template` (not `run_playbook`). See [ansible-rulebook actions](https://ansible.readthedocs.io/projects/rulebook/en/latest/actions.html).

## Demo without Jira (recommended walkthrough)

1. **Controller** — After syncing this project, create job template **Certificate Expiry Demo**:
   - Playbook: `playbooks/cert_expiry_demo_action.yml`
   - Inventory: localhost / same inventory you use for other demos
   - Organization: **Default**
   - No Jira extra variables required
2. **Automation Decisions** — Sync project → **Activation**:
   - Rulebook: `cert_expiry_webhook_demo.yml`
   - Inventory: `inventory.yml`
   - Decision environment: **`de-minimal`**
   - Controller credential attached → start activation
3. **Send a test event** — POST [`examples/cert_expiring_webhook.json`](examples/cert_expiring_webhook.json) to the webhook:
   - **Local `ansible-rulebook`:** `curl -H "Content-Type: application/json" -X POST http://127.0.0.1:5000/ -d @examples/cert_expiring_webhook.json`
   - **AAP:** use your activation **Event stream** URL (Automation Decisions → Event streams) and the same JSON body
4. **Confirm** — Activation logs show rule **Webhook certificate expires within 7 days**; Controller job **Certificate Expiry Demo** succeeds with certificate details in the output.

To use the full `cert_expiry_jira.yml` rulebook without Jira, point **Create Jira Certificate Ticket** at `playbooks/cert_expiry_demo_action.yml` temporarily, or leave Jira vars unset and accept a failed job after the rule fires.

## Certificate monitoring variables

Set on the EDA activation (extra variables) or merge from [`vars/cert_monitor.yml`](vars/cert_monitor.yml):

| Variable | Description |
|----------|-------------|
| `cert_monitor_endpoints` | List of hosts or `https://` URLs to check |
| `cert_monitor_delay` | Seconds between scans (default `86400`) |
| `cert_monitor_warn_days` | Emit events when expiry is within this many days (default `30`; Jira rule still requires `<= 7`) |
| `cert_webhook_port` | Webhook listen port (default `5000`) |

Example webhook payload (external monitor):

```json
{
  "event_type": "cert_expiring",
  "host": "app.example.com",
  "subject": "CN=app.example.com",
  "days_left": 5,
  "not_after": "Jun  1 12:00:00 2026 GMT",
  "url": "https://app.example.com"
}
```

## Automation Controller setup

1. **Projects** — Add `https://github.com/ckyle-collab/Demo` and sync.
2. **Job templates**
   - **Demo Hello World** → `playbooks/HelloWorld.yml`
   - **Create Jira Certificate Ticket** → `playbooks/create_jira_cert_ticket.yml`  
     Supply credentials via extra variables or a custom credential type:

     | Extra var | Description |
     |-----------|-------------|
     | `jira_uri` | e.g. `https://yourorg.atlassian.net` |
     | `jira_username` | Jira Cloud email |
     | `jira_api_token` | API token |
     | `jira_project_key` | Project key (default `OPS`) |
     | `jira_issue_type` | e.g. `Task` |
     | `jira_is_cloud` | `true` for Jira Cloud |

     Certificate fields (`cert_host`, `cert_days_left`, etc.) are passed automatically from the rulebook.

3. **Execution environment** — Include `community.general` (see [`requirements.yml`](requirements.yml)).

## Automation Decisions (EDA) setup

1. **Credentials** — Git (if private) and Controller credential for `run_job_template`.
2. **Projects** — Sync Demo; confirm `cert_expiry_jira` and `demo_controller_rulebook` are listed.
3. **Decision environment** — Platform `de-minimal` for your AAP version, **or** a custom decision environment built from this repo so the `cert_expiry_check` event source plugin is on `PYTHONPATH`. The default `de-minimal` image includes `ansible.eda` only; custom project plugins typically require a custom DE that copies the synced project (standard AAP pattern for third-party event sources).
4. **Activations** — Example for certificate monitoring:
   - Rulebook: `cert_expiry_jira.yml`
   - Inventory: `inventory.yml`
   - Extra variables: content from `vars/cert_monitor.yml` (or your production endpoints)
   - Controller credential attached

## Verify

- Polled path: after sync, activation logs should show scan cycles; when a monitored cert has `days_left <= 7`, Controller runs **Create Jira Certificate Ticket**.
- Webhook path: `curl -H "Content-Type: application/json" -X POST https://<eda-route>:5000/ -d @payload.json` with `days_left` ≤ 7.
- Jira: new issue with labels `cert-expiry` and `cert-expiry-<host>`; duplicate open issues are not recreated.

## Local test (optional)

```bash
ansible-galaxy collection install -r requirements.yml
ansible-rulebook -r extensions/eda/rulebooks/cert_expiry_jira.yml -i inventory.yml \
  --extra-vars @vars/cert_monitor.yml \
  --controller-url https://YOUR_CONTROLLER/ \
  --controller-token YOUR_TOKEN
```

Custom plugin (local):

```bash
ansible-rulebook -r extensions/eda/rulebooks/cert_expiry_jira.yml -i inventory.yml \
  -S extensions/eda/plugins/event_source \
  --extra-vars @vars/cert_monitor.yml
```
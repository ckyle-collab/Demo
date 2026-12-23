# Demo — AAP Event-Driven Ansible project

Git project layout for **Ansible Automation Platform** Automation Decisions (EDA). Rulebooks live under the collection-compatible path `extensions/eda/rulebooks/` at the repository root.

## Repository layout

```text
├── inventory.yml
├── requirements.yml
├── playbooks/
│   └── HelloWorld.yml
└── extensions/
    └── eda/
        └── rulebooks/
            └── demo_controller_rulebook.yml
```

Do not add a legacy top-level `rulebooks/` directory if `extensions/eda/rulebooks/` exists — EDA only imports from the extensions path when both are present.

## Rulebook

`demo_controller_rulebook.yml` uses the `ansible.eda.range` source (test events) and, when `event.i == 1`, launches Automation Controller job template **Demo Hello World** in organization **Default**.

For managed activations, use `run_job_template` (not `run_playbook`). See [ansible-rulebook actions](https://ansible.readthedocs.io/projects/rulebook/en/latest/actions.html).

## Automation Controller setup

1. **Projects** — Add this repository (`https://github.com/ckyle-collab/Demo`) and sync.
2. **Job templates** — Create **Demo Hello World**:
   - Playbook: `playbooks/HelloWorld.yml`
   - Inventory: as appropriate for your environment (localhost is fine for the sample debug playbook)
   - Organization: **Default**
3. Optional: enable **Prompt on launch** for **Variables** on the job template if you want the `ansible_eda` event payload available inside the job.

## Automation Decisions (EDA) setup

1. **Credentials** — Git credential if the repository is private; Controller / AAP credential (API token) for `run_job_template`.
2. **Projects** — Source URL `https://github.com/ckyle-collab/Demo`, sync, and confirm **demo_controller_rulebook** is listed.
3. **Decision environment** — Use the platform `de-minimal` image for your AAP version (for example `registry.redhat.io/ansible-automation-platform-25/de-minimal-rhel9:latest`). The `ansible.eda` collection is included in that image.
4. **Activations** — Create an activation using:
   - Rulebook: `demo_controller_rulebook.yml`
   - Inventory: `inventory.yml` from the project
   - Decision environment: `de-minimal`
   - Controller credential linked for API access

## Verify

After the activation is running, check activation logs for range events. When `event.i == 1`, Automation Controller should show a job for **Demo Hello World**.

## Local test (optional)

With `ansible-rulebook` and `ansible.eda` installed:

```bash
ansible-rulebook -r extensions/eda/rulebooks/demo_controller_rulebook.yml -i inventory.yml \
  --controller-url https://YOUR_CONTROLLER/ \
  --controller-token YOUR_TOKEN
```

Install dependencies:

```bash
ansible-galaxy collection install -r requirements.yml
```
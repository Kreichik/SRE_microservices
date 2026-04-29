## Public repo notes (secrets hygiene)

This repository is prepared for publishing to a public GitHub repo:

- Sensitive/local-only files are ignored via `.gitignore`:
  - `.env` (contains passwords / connection strings)
  - `infrastructure/terraform.tfvars` (per-user Terraform inputs)
  - Terraform local state/cache: `infrastructure/.terraform/`, `*.tfstate*`, `.terraform.lock.hcl`
  - SSH keys (`*.pem`, `*.key`, `sre-key.*`, etc.)

### Quick start after cloning

1) Create env file:

```bash
cp .env.example .env
```

2) (Optional) Terraform inputs:

```bash
cd infrastructure
cp terraform.tfvars.example terraform.tfvars
```

3) Run locally:

```bash
docker compose up -d --build
```


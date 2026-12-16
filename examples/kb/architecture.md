# System Architecture Overview

- **Cloud & IaC:** Infrastructure is defined using Terraform targeting AWS (defaulting to `us-east-2` in test/CI plan workflows) and validated via GitHub Actions workflows.
- **Policy Engine:** Compliance rules are written in Rego (`rego.v1`) and evaluated with Open Policy Agent (OPA) against normalized telemetry and Terraform plan outputs.
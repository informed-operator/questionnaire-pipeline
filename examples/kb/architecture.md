# System Architecture Overview

- **Cloud & IaC:** Infrastructure is defined using Terraform targeting AWS (defaulting to `us-east-2` in test/CI plan workflows) and validated via GitHub Actions workflows.
- **Policy Engine:** Compliance rules are written in Rego (`rego.v1`) and evaluated with Open Policy Agent (OPA) against normalized telemetry and Terraform plan outputs.
- **System & Environments:** Production workloads run in cloud infrastructure with logical separation between non-production environments (such as development or staging) and production.
- **Tenant Isolation & Network Controls:** Customer tenants are logically isolated across application and data layers, and network security controls (such as security groups, network ACLs, and ingress/egress rules) restrict traffic to approved paths.
- **Image Hardening:** Compute instances and container images are built from hardened base images and updated as patched baselines are published.
- **Data Classification & Mapping:** Customer data is classified by sensitivity tier and mapped across application services, databases, and object storage boundaries.
- **Data Handling & APIs:** Customer data flows through documented application and storage components with authenticated API access, authorization checks, and input validation.
- **Data Export & Portability:** Customers can export their data in standard structured formats (such as JSON or CSV) through documented export workflows or APIs.
- **Subprocessors & Shared Responsibility:** Core cloud, code/CI, and monitoring subprocessors are tracked in an internal inventory, and physical/infrastructure security follows a shared responsibility model with the cloud provider.
- **Asset & Data Classification:** Physical and logical assets, as well as customer data, are classified by type and sensitivity level based on organizational business risk and documented across data stores and external services.
- **API & Infrastructure Governance:** API security, interoperability, and infrastructure security policies and procedures are established, documented, approved, communicated, applied, evaluated, and maintained, with reviews conducted at least annually.
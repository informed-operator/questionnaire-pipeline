# Access Control Policy

- **Least Privilege & No Standing Admin:** Standing Administrator access is prohibited; privileged elevation requires explicit break-glass activation.
- **Break-Glass Guardrails:** Emergency break-glass requests require a valid incident ticket ID (`INC-XXXX`) and a maximum duration of 2 hours.
- **Change & Review Controls:** Code changes require peer review and protected-branch enforcement before merging.
- **Separation of Duties:** Authors cannot self-approve their own pull requests, and production deployments are restricted to approved automated CI/CD workflows rather than manual ad-hoc changes.
- **Authentication & MFA:** Multi-factor authentication (MFA) is enforced for administrative access, privileged accounts, and remote access.
- **RBAC & Least Privilege:** Access to production systems and application roles follows role-based access control (RBAC) and least-privilege principles.
- **Emergency Elevation:** Time-bound break-glass administrative access requires a ticket or approval, is time-limited, and is logged for audit review.
- **Access Reviews & Offboarding:** User access entitlements are reviewed on a quarterly schedule, and access is revoked or updated when personnel change roles or leave the organization.
- **Security Awareness & Endpoints:** Personnel complete annual security awareness training, and company-managed endpoints enforce full-disk encryption, automatic screen lock, and baseline endpoint security monitoring.
- **Policy Governance (IAM & Security Awareness):** Identity, access management, and security awareness policies and procedures are established, documented, approved by leadership, communicated to all personnel, applied, evaluated, and maintained, with reviews conducted at least annually or upon significant changes.
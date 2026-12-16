# Business Continuity & Disaster Recovery

## Risk Assessment and Business Impact Analysis for Wonka Industries 
This report covers the functions described both in the Environment document and the 
network diagram, from most to least critical.  Included are severity, recovery time 
objective, recovery point objective, business recovery requirements, and technical 
recovery requirements. 
Identity & Access Management 
Consists of on-premises Active Directory, Azure/Entra, Hybrid Sync, and VPN 
Authentication. 
Severity: Critical.  Without these features, Wonka Industries either has to make all their assets 
and systems available to everyone, or nobody. 
RTO: 4-8 hours.  Authentication to Microsoft 365, VPN, internal servers, and cloud 
becomes impossible. 
RPO: less than an hour.  Privileges will not be current if directory objects and credential 
stores are not current. 
Business Recovery: Staff authenticate to email, Teams, etc. Admins must be able to 
restore systems.  Remote employees must reconnect via VPN. 
Technical Recovery: Restore Active Directory DS from most recent backup.  Validate MFA, 
SSO. 
Core Network Infrastructure 
Consists of Next Generation Firewall, Core L3 Switch, VLAN Segmentation, ISP 
Connectivity. 
Severity: Critical.  This is how employees are able to access various devices, such as 
printers. 
RTO: 4 hours. 
RPO: n/a because the network does not depend on data. 
Business Recovery: Internal staff regain LAN access.  Restore VoIP, printers, and 
conference rooms.  Cloud services need to be accessible. 
Technical Recovery: Replace or reconfigure NGFW.  Restore VLAN segmentation.  Re
establish routing and ACLs. 
Hybrid Tunnel & Cloud Connectivity 
Included are VPN Gateway, Site-to-Site Tunnel, Cloud VPC, Azure/AWS Services. 
Severity: High to Critical. 
RTO: 8 hours. 
RPO: 4 hours. 
Business Recovery: Access to cloud, Microsoft 365, and virtual machines. Continuity of 
hybrid identity and backup workflows. 
Technical Recovery: Rebuild VPN tunnel. Reconnect cloud VPC routing. Validate firewall 
rules for cloud traffic. 
File Storage & NAS Systems 
Local NAS, Cloud Storage, Hybrid Backup. 
Severity: High. 
RTO: 24 hours. 
RPO: 4-12 hours.  This is dependent on backup frequency. 
Business Recovery: Access to shared documents, client files, and operational data. Ability 
to print, collaborate, and process client deliverables. 
Technical Recovery: Restore NAS.  Rebuild SMB.  Mitigate guest to NAS access, which is 
not mediated by a firewall. 
Communication Systems 
Includes VoIP Phones, Teams/Zoom, Email and 365. 
Severity: High. 
RTO: 4-12 hours.  Similar to storage and NAS, this depends on backup frequency. 
RPO: very little, as email continuity is very important. 
Business Recovery: Staff must communicate with clients and vendors. MSP coordinates 
recovery actions.  Leadership maintains operational oversight. 
Technical Recovery: Restore VoIP VLAN and SIP. Reconnect M365 services.  Ensure Teams 
and Zoom are accessible. 
Endpoints & Workplace Productivity. 
Consists of all 55 laptops, 15 mobile devices, printers, and conferences systems. 
Severity: Medium High. 
RTO: 24-48 hours 
RPO: n/a because the state (data) of the endpoints is not critical 
Business Recovery: Functional devices so employees can work.  Conference rooms should 
support client meetings. 
Technical Recovery: Reimage or reconfigure devices. Validate Wi-Fi and VLAN 
assignments. 
IoT & Facilities Systems 
Consists of cameras, sensors, smart building devices. 
Severity: Medium. 
RTO: 3-5 days. 
RPO: n/a. 
Business Recovery: Physical security and environmental monitoring. Ensure building 
access and safety. 
Technical Recovery: Restore IoT VLAN segmentation. Patch firmware and re-register 
devices. 
Guest Access & Temporary Accounts 
Consists of Guest VLAN, daily guest accounts, conference Wi-Fi. 
Severity: Low-Medium. 
RTO: 5-7 days. 
RPO: n/a 
Business Recovery: Visitors and clients can access Wi-Fi. Conference rooms function for 
external meetings. 
Technical Recovery: Rebuild guess VLAN isolation. Recreate guest account provisioning. 

- **Continuity & Policy Governance:** Information security, operational, and business continuity policies and procedures are established, documented, approved, communicated, applied, evaluated, and maintained, and are reviewed and updated at least annually or upon significant organizational changes.
- **Periodic Backups:** Automated backups of critical identity, directory, file storage, and cloud systems are performed periodically on a scheduled basis to support recovery targets.
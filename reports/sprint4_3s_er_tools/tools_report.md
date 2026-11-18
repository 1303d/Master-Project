# Tool layer reorganisation (presentation layer on the final run)

Rules: data/eval/LOG.md ("Tool layer reorganisation"). Clustering unchanged; tools = extraction type 'tool' in > 50% of mentions.

- Tools: 2885 of 10954 skills (898 were HDBSCAN noise). Topics that lost tools: 248; dissolved (< 5 left): 47, whose 88 concept members were routed with the tools.

| route | skills moved | of which tools | nodes |
|---|---|---|---|
| vendor family | 1487 | 1477 | 116 |
| Lightcast sub-category | 468 | 441 | 49 |
| ESCO group | 26 | 25 | 4 |
| O*NET category | 86 | 84 | 13 |
| other tools | 906 | 858 | 3 |

- Still in 'Other tools (<sector>)': AI/Data 313, IT 488, Legal 105 (total 906; of which tools 858)
- Tool nodes: 371 before the < 3 merge, 185 after (vendor families named by the vendor; reference categories LLM-named).
- Cost: product_of $0.384 + naming $0.168 = $0.552.

| | before | after |
|---|---|---|
| topics | 343 | 296 concept topics + 185 tool nodes = 481 |
| flagged, concept topics only | 84/296 = 28.4% (same topics, base names) | 82/296 = 27.7% |
| flagged, overall | 115/343 = 33.5% | 117/481 = 24.3% |

- Concept hierarchy (Ward, cut rule unchanged): Stability (AMI vs full tree, 5 skill resamples): L2 0.73, L3 0.70, L4 0.64
- Cross-sector flag: 231 skills (93 in the Tools branch).

## 10 example families (largest vendor families first, then reference categories)

- **Microsoft** [vendor family: microsoft; 218 skills; flag vendor]: Excel, Azure, Microsoft Office, Word, Power BI, Outlook, Active Directory, Windows, SQL Server, PowerShell, Office 365, Windows 10 …
- **AWS** [vendor family: aws; 132 skills; flag vendor]: AWS, Redshift, S3, EC2, Lambda, CloudFormation, DynamoDB, RDS, VPC, CloudWatch, Amazon Web Services, Glue …
- **Azure** [vendor family: azure; 130 skills; flag vendor]: Azure Data Factory, Azure DevOps, Azure Databricks, Azure ML, Azure Synapse Analytics, Azure Functions, Azure Data Lake, Synapse, Azure SQL Database, Azure Active Directory, Azure Cloud, ADF …
- **Cisco** [vendor family: cisco; 126 skills; flag vendor]: Cisco, Cisco ISE, Cisco switches, Cisco routers, Cisco Meraki, Cisco Nexus, NX-OS, CUCM, Cisco ASA, Meraki, Cisco firewalls, Cisco IOS …
- **Oracle** [vendor family: oracle; 60 skills; flag vendor]: Oracle, PL/SQL, Oracle Data Integrator, OCI, Solaris, Oracle RAC, Oracle SQL, Oracle Enterprise Manager, NetSuite, Peoplesoft, ODI, BI Publisher …
- **Security Scanning and Filtering Tools** [Lightcast sub-category: label hidden; 32 skills; flag ok]: endpoint detection and response, intrusion detection/prevention systems, vulnerability scanners, XDR, gateways, Rapid7, Burp Suite, Intrusion Prevention Systems, Metasploit, cryptographic devices, webhook, Kali Linux …
- **Firewalls and Network Security Tools** [Lightcast sub-category: label hidden; 31 skills; flag ok]: firewalls, VPN, Google Cloud, Proxy, intrusion detection systems, Web Application Firewall, tcpdump, Qualys, Cloud Access Security Broker, nmap, protocol analyzers, ACLs …
- **SQL and NoSQL Databases** [Lightcast sub-category: label hidden; 21 skills; flag ok]: NoSQL, MongoDB, MySQL, NoSQL databases, Talend, Presto, SQL databases, SQLite, legal research databases, database management systems, MariaDB, flat file …
- **DevOps Build and Automation Tools** [Lightcast sub-category: label hidden; 21 skills; flag mixed]: Jenkins, Power Automate, JAMF, Rancher, automation tools, Slurm, Salt, Slack, Jenkin, DevOps tools, CMake, build systems …
- **Systems Monitoring and Administration** [Lightcast sub-category: label hidden; 20 skills; flag mixed]: Prometheus, LDAP, Windows Server administration, directory services, Nagios, Istio, Endpoint Central, imaging software, monitoring and alerting tools, monitoring applications, Microsoft System Center Operations Manager, Linux admin …

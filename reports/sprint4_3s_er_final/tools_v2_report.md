# Tool layer v2: nested families + bucket cleanup

Rules: data/eval/LOG.md ("Tool layer v2"). Clustering and the v1 tool layer unchanged.

- **Nested families:** 17 sub-families: IBM → IBM MQ; Apache → Apache Spark; Cisco → Meraki; Google → Google Workspace; HPE → Aruba; Microsoft → Azure; Microsoft → SQL Server; Microsoft → Power BI; Microsoft → Excel; Microsoft → Microsoft Exchange; Microsoft → Power Query; Microsoft → Microsoft 365; Microsoft → Microsoft Dynamics; Microsoft → Microsoft Office; Microsoft → SharePoint; Oracle → Peoplesoft; Salesforce → Tableau.
- Platform skills moved into their own family: 17 (Azure from Microsoft, SQL Server from Microsoft, Peoplesoft from Oracle, Google Workspace from Google, Aruba from HPE, Power BI from Microsoft, Excel from Microsoft, Microsoft Exchange from Microsoft, Power Query from Microsoft, Meraki from Cisco).
- **Bucket check** (claude-sonnet-5-5, 906 skills, $0.125): named product yes 554, no 352 → concept topics 352, Other skills 0. Most common receiving topics: Security and ML Acronyms (22); Acronym Cluster: ROAS, RCA, PaaS (17); Miscellaneous Acronyms (17); SLAs and Compliance Acronyms (11); Telecom and Compliance Acronyms (9); NAT and Data Privacy Acronyms (9); VoIP and Telephony Systems (9); REST API Development (8).
- **Bucket sizes:** Other tools Other tools (IT) 262, Other tools (Legal) 72, Other tools (AI/Data) 220; Other skills AI/Data 0, IT 0, Legal 0.

| flagged | before (v1 tool layer) | after (v2) |
|---|---|---|
| concept topics only | 82/296 = 27.7% | 82/296 = 27.7% |
| overall (all nodes; buckets flagged, vendor not) | 117/481 = 24.3% | 117/481 = 24.3% |

- Concept hierarchy (Ward, cut rule unchanged): Stability (AMI vs full tree, 5 skill resamples): L2 0.76, L3 0.75, L4 0.65
- Nodes: 296 concept topics, 185 tool nodes, 0 Other-skills buckets. Cross-sector flag on 231 skills.

Examples of 'no' moves:

- online maps → Geospatial Analysis
- e-billing technology → Billing and Invoice Review
- CASB → Molecular Biology and Genomics
- GIS software → Geospatial Analysis
- DNS logs → Web and DNS Content Filtering
- electrical loads → Electrical and Energy Systems
- behavioral detection tools → Log Management and Analysis
- CI/CD tools → CI/CD Pipelines
- PDF scanning → Process and System Documentation
- Command and Control applications → Compliance Frameworks and SCCM

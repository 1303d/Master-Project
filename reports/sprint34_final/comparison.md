# Final Sprint 3–4 iteration: comparison

Rules: data/eval/LOG.md ("Final Sprint 3–4 iteration"). Flagged = topics flagged vague / mixed / not_a_skill by claude-sonnet-5-5 naming, plus 'Unsorted named tools' buckets. Hierarchy AMI = L2 / L3 / L4 (Ward, cut B rule, 5 skill resamples). A and B reuse the new base clustering (same noise and subsample AMI).

| run | skills | topics | noise | flagged | sub_ami | hier_ami | reassigned / bucketed | cost |
|---|---|---|---|---|---|---|---|---|
| old base (name + evidence, 378) | 11839 | 378 | 24.7% | 114/378 = 30.2% | 0.856 | 0.73 / 0.69 / 0.64 (mean 0.687) |  | $0.249 |
| new base (ER) | 10954 | 343 | 23.8% | 115/343 = 33.5% | 0.845 | 0.72 / 0.70 / 0.67 (mean 0.697) |  | $1.504 |
| A co-occurrence | 10954 | 342 | 23.8% | 97/342 = 28.4% | 0.845 | 0.72 / 0.68 / 0.61 (mean 0.670) | 152 / 518 | $0.072 |
| B definitions | 10954 | 342 | 23.8% | 108/342 = 31.6% | 0.845 | 0.71 / 0.67 / 0.64 (mean 0.673) | 547 / 123 (123 unknown) | $0.350 |
| C-0.3 | 10954 | 362 | 22.9% | 184/362 = 50.8% | 0.870 | 0.84 / 0.81 / 0.69 (mean 0.780) | n/a (all skills reclustered) | $0.254 |
| C-0.5 | 10954 | 418 | 18.9% | 231/418 = 55.3% | 0.890 | 0.84 / 0.81 / 0.77 (mean 0.807) | n/a (all skills reclustered) | $0.297 |

**Winner rule** (flagged ≥ 3 points below the new base and hierarchy AMI ≥ new base − 0.02): qualifying runs: none → **final run: new base (ER)**.

## Example changes: A

- looker: Miscellaneous Software Tool Names → Teamwork and Team Management (score 0.895, 17 shared postings)
- vpc: C-Ending Acronyms → Technical Troubleshooting (score 0.6, 9 shared postings)
- odi: Ambiguous Short Tool Names → ETL Development and Pipelines (score 1.0, 3 shared postings)
- nat: D-Prefixed and NAT Acronyms → Firewall Management and Configuration (score 0.667, 8 shared postings)
- spss: NIST Security Standards → Statistical Analysis and Regression Modeling (score 1.0, 10 shared postings)
- ssms: M-Suffix Management Acronyms → SQL Databases and Development (score 1.0, 3 shared postings)
- cuda: Similarly Spelled Tools and Frameworks → Deep Learning Neural Networks (score 1.0, 3 shared postings)
- bokeh: Miscellaneous Software Tool Names → Data Visualization Tools (score 1.0, 3 shared postings)
- clio: Short Software Product Names → Microsoft Office 365 Suite (score 1.0, 4 shared postings)
- ccpa: CPT-Prefixed Acronyms → Data Privacy and Compliance (score 0.875, 7 shared postings)

## Example changes: B

- falco: Three-Letter X Tech Acronyms → Cloud Infrastructure Architecture (cos 0.754; “Falco is an open-source cloud-native runtime security tool that detects abnormal behavior in containers and Kubernetes.”)
- ccpa/cpra: CPT-Prefixed Acronyms → Data Privacy and Protection (cos 0.687; “CCPA/CPRA refers to the California Consumer Privacy Act and its amendment, the California Privacy Rights Act, state privacy laws.”)
- nsx: Three-Letter X Tech Acronyms → VMware Virtualization Platforms (cos 0.787; “VMware NSX is a network virtualization and security platform for software-defined networking.”)
- cmc: Clinical Science and Outcomes Research → Healthcare Regulatory Requirements (cos 0.694; “Chemistry, Manufacturing and Controls (CMC), the pharmaceutical development area covering drug substance and product manufacturing, quality and regulatory documentation.”)
- oltp: P-Protocol and ABAP Acronyms → Data Warehouse Design (cos 0.804; “Online Transaction Processing, database systems designed to handle large numbers of short, real-time transactions, as distinct from data warehouse workloads.”)
- gpib: GPT and G-Acronym Tools → Power BI and BI Tools (cos 0.719; “General Purpose Interface Bus (GPIB), an IEEE-488 standard interface for connecting and controlling test and measurement instruments.”)
- far: Ambiguous Short Product Names → Banking and AML Regulations (cos 0.714; “FAR (Federal Acquisition Regulation) is the set of U.S. rules governing federal government procurement and contracting.”)
- intune: Ambiguous Short Product Names → Cloud Infrastructure Architecture (cos 0.703; “Microsoft Intune is a cloud-based service for managing and securing mobile devices, computers and applications.”)
- vtam: V-Prefixed Network Protocol Acronyms → Virtualization and Virtual Machines (cos 0.785; “Virtual Telecommunications Access Method (VTAM), IBM mainframe software providing network communication and SNA access control.”)
- gdal: GPT and G-Acronym Tools → GIS and Geospatial Analysis (cos 0.867; “Geospatial Data Abstraction Library, an open-source library for reading and transforming raster and vector geospatial data formats.”)

## Example changes: C-0.3

- livenx: Net-Suffixed Product Names → Database Administration and Maintenance
- dlp: P-Protocol and ABAP Acronyms → SOAR Playbook Development
- ppp: P-Protocol and ABAP Acronyms → Network Devices and Support Tools
- vtv: V-Prefixed Network Protocol Acronyms → Optical Transport Circuit Provisioning
- h2o: Molecular Biology and Genomics → Algorithms and Data Processing
- logi: Miscellaneous Acronyms and Tools → Analytics and Dashboard Tools
- ip: IP Addressing and Management → noise
- email: Gateways and Email Services → noise
- rubik: Mathematics and Numerical Computing → noise
- ccpa: CPT-Prefixed Acronyms → noise

## Example changes: C-0.5

- livenx: Net-Suffixed Product Names → SQL Server Database Technologies
- dlp: P-Protocol and ABAP Acronyms → Threat Detection and Intelligence
- ppp: P-Protocol and ABAP Acronyms → Network and Telecom Equipment
- vtv: V-Prefixed Network Protocol Acronyms → SONET Circuit Provisioning and Transport
- h2o: Molecular Biology and Genomics → Machine Learning Modeling Tools
- logi: Miscellaneous Acronyms and Tools → noise
- ip: IP Addressing and Management → noise
- email: Gateways and Email Services → Corporate Finance Document Drafting
- rubik: Mathematics and Numerical Computing → noise
- ccpa: CPT-Prefixed Acronyms → Privacy Program and Policy Drafting

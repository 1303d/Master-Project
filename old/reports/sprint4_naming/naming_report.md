# Sprint 4 topic naming report (gpt-oss-120b, AI-generated, unreviewed)

## Why the model changed

Naming started on `qwen/qwen3.8-27b` (Groq free tier) but stopped at 10 of 38 batches (100 topics): Qwen's daily Groq token quota was used up by the QwenBatch v3 extraction run. All 374 topics were re-named with `openai/gpt-oss-120b` (Groq free tier, its own daily limit) so that every name comes from one model. The 100 Qwen names are kept in the cache and used only as a comparison below.

## Model, prompt, settings, tokens

- Model `openai/gpt-oss-120b` (Groq); settings `{"temperature": 0.0, "response_format": "json_object", "reasoning_effort": "low", "include_reasoning": false, "batch": 10}`; JSON mode; reasoning not returned.
- Topics: prompt `prompts/topic_naming_batch_v1.txt` (sha bef3463c8a73, same prompt as the Qwen run), script `src/name_topics.py --model gpt-oss`, 10 topics per call, 38 batches. Calls 40 (incl. 2 invalid answers, retried), tokens in 88,001 / out 21,884 (total 109,885). Token check after the first 2 calls: 5,643 tokens -> projected ~107k for 38 calls (limit 180k).
- Groups: prompt `prompts/group_naming_batch_v1.txt` (sha 397faab50fec, same style, input = child topic names), script `src/sprint4_review.py`, cut B L4 in 1 call, L3 in 3 calls. Calls 4, tokens in 6,438 / out 2,545.
- Caches: `cache/groq/topic_naming/`, `cache/groq/group_naming/`; key = sha256(model | prompt sha | settings | payload).
- Data: the frozen Sprint 4 snapshot only. No gold or test postings are read.

## Flags

| flag        |   all 374 |   in hierarchy (335) |
|:------------|----------:|---------------------:|
| ok          |       327 |                  321 |
| vague       |         0 |                    0 |
| mixed       |        40 |                   13 |
| not_a_skill |         7 |                    1 |

## Agreement

exact = equal after lowercasing and dropping punctuation, "and", "&"; close = cosine of the two names' `BAAI/bge-small-en-v1.5` embeddings >= 0.80; different = otherwise.

| agreement   |   vs Lochan (374) |   vs Lochan, in hierarchy (335) |   vs Qwen (100) |
|:------------|------------------:|--------------------------------:|----------------:|
| exact       |                90 |                              90 |              27 |
| close       |               240 |                             219 |              58 |
| different   |                44 |                              26 |              15 |

Flag agreement with Qwen on the same 100 topics:

| gpt-oss flag   |   mixed |   ok |   vague |
|:---------------|--------:|-----:|--------:|
| mixed          |       3 |    1 |       0 |
| ok             |       1 |   93 |       2 |

## 30 biggest disagreements with Lochan's names (lowest name cosine)

`area` = reviewer area from the postings' LinkedIn job functions (see README); top 10 = members closest to the topic centre.

| topic_id   | new_name                               | lochan_name                               | flag        |   name_cosine | area     | top_10_members                                                                                                                                                                                                                          |
|:-----------|:---------------------------------------|:------------------------------------------|:------------|--------------:|:---------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| T0177      | Enterprise System Acronyms             | Bill of Materials Management              | mixed       |         0.529 | Priyanka | LTM; M2M; SEM; BOM; PLM; MAM; APM; SRM; ASM; BIM                                                                                                                                                                                        |
| T0295      | X‑Series Technologies                  | Remote Desktop Virtualization Tools       | not_a_skill |         0.556 | Priyanka | XenDesktop; xDSL; XDR; XSD; X; XBR; X-Midas; AnyDesk; XenApp; viDesktop                                                                                                                                                                 |
| T0198      | Enterprise Risk and Revenue Management | Electronic Medical Records Systems        | ok          |         0.585 | -        | EMR; EDR; EMR software; AP/AR; EMR systems; RUR; PIR; AR; APAR; EMR marketplaces                                                                                                                                                        |
| T0229      | Design‑Related Terms                   | Scaling and Growth Terms                  | mixed       |         0.59  | Priyanka | Zoom; scaling; scales; scale-up; Ramp; Apex; Axis; ZoomInfo; hardscape; Panorama                                                                                                                                                        |
| T0371      | Digital Signal Technologies            | DSP and Acronym Abbreviations             | ok          |         0.594 | -        | DSC; DSPs; DSSS; DSUR; DS; DSL; Semperis DSP; D2C; DHEC; DAC                                                                                                                                                                            |
| T0276      | Technical Acronym Mix                  | Shader and Scripting Languages            | mixed       |         0.611 | Priyanka | HLSL; GLSL; STL; DOL; BLS; Tcl; CAML; ACLS; DDL; FEL                                                                                                                                                                                    |
| T0104      | CATIA and Related Standards            | Mixed Technical Codes                     | mixed       |         0.629 | Lochan   | cat5; cat6; CATIA V5; CAT5e; 5S; HO5; CATIA V6; A3; HO6; P6                                                                                                                                                                             |
| T0301      | Software Development Lifecycle & SDN   | SD-Prefixed Acronyms                      | ok          |         0.639 | Priyanka | SDS; SDN; SDLC; SDS log; SDLC tools; CE-SDS; SDSF; SDN design; SDR reports; SD-WAN                                                                                                                                                      |
| T0161      | RPA and Jira Tools                     | Robotic Process Automation                | mixed       |         0.647 | Priyanka | RPA; RPA concepts; RCRA; RPA development; RPA methodologies; ZPA; Jira Software; CCPA; Jira Portfolio; Jira                                                                                                                             |
| T0209      | Acronym and Code Names                 | Branded Software and System Tools         | not_a_skill |         0.649 | Priyanka | NX; IDX; AMX; fax; NXP; REXX; NX CAD; Vertx; RMX; FRx                                                                                                                                                                                   |
| T0234      | Various Vendor Products                | Branded Software Platforms                | mixed       |         0.652 | Priyanka | Avya; AVS; Akka; Avimark; Avaya; EKS; Canva; Asta; Aktana; Astea                                                                                                                                                                        |
| T0253      | Qualification and Messaging Acronyms   | Message Queue Platforms                   | mixed       |         0.654 | Lochan   | MQ; PQ; OQ; ETQ; BAQs; DDQs; BullMQ; AMQP; Exacq; IBM MQ                                                                                                                                                                                |
| T0172      | Process Rework and Changeover          | Quantity Take-Offs and Restructuring      | ok          |         0.688 | -        | restructuring; quantity take-offs; consolidating adjustments; disassembly; take-offs; changeovers; consolidated eliminations; splitting; rework; redundancy                                                                             |
| T0088      | G‑Series Technical Acronyms            | Regulatory Compliance Acronyms            | mixed       |         0.688 | Lochan   | GCS; GPC; GC/MS/MS; GCP; GRC; G-code; GMP; GRC tools; ICH-GCP; GC operation                                                                                                                                                             |
| T0350      | Specialized Patient Care               | Perioperative and Postpartum Nursing Care | ok          |         0.688 | Lochan   | incontinent care; incontinence care; post-operative care; post-partum care; lactation care; perineal care; obstetrical care; pre-operative care; post-mortem care; end-of-life care                                                     |
| T0372      | U.S. CFR Regulations                   | Regulatory Code Citations                 | ok          |         0.692 | Lochan   | 40CFR; 40G; 21CFR820; 49CFR; 25G; 10G; 29CFR 1910; 29CFR 1926; ON24; 10-key                                                                                                                                                             |
| T0057      | Software Development Tools             | C++ and .NET Development                  | ok          |         0.704 | Priyanka | open source tools; .NET Core; core Java; ARC Core; GitHub; C#; C++11; C++; GNU tools; .NET                                                                                                                                              |
| T0266      | Switch and Switchgear Configuration    | Switching Equipment                       | ok          |         0.723 | Priyanka | switches; switching; switchgear; switch configuration management; Arista Switches; Dell switches; switcher cards; switched environment; relay settings; AMPS                                                                            |
| T0299      | Industrial Interface Standards         | HMI and EDI Systems                       | mixed       |         0.724 | Priyanka | EDI; HMI; NPI; SPI; ICI implementation; GRI; HMI development; HMI programming; KWI; OSI model                                                                                                                                           |
| T0268      | Cycle Time and Counting                | Business Cycle Management                 | ok          |         0.725 | -        | cycle counts; sales cycles; cycle time; cycle counting; Cycle Time Analysis; full-cycle sales; market cycles; full cycle accounting; revenue cycle; cycle time improvement                                                              |
| T0017      | Data and Systems Analysis              | General Analytical Methods                | ok          |         0.731 | -        | analysis; data analysis; systems analysis; design analysis; title analysis; quantitative analysis; structural analysis; content analysis; analysis models; structure analysis                                                           |
| T0342      | Learning and Development Strategies    | Rapid Learning Ability                    | mixed       |         0.732 | -        | learning; Rapid learning; Quick learning; fast learning; learning strategies; active learning; learning new systems; continuous learning; learning objectives; Scikit-Learn                                                             |
| T0026      | Regulatory Frameworks                  | Regulatory Compliance Knowledge           | ok          |         0.742 | -        | regulations; laws and regulations; government regulations; federal regulations; state regulations; federal, state and county regulations; state and federal regulations; financial regulations; applicable regulations; tax regulations |
| T0307      | Practice Acts and Regulations          | Nurse Practice Act Knowledge              | not_a_skill |         0.744 | Lochan   | Nurse Practice Act; Nursing Practice Act; State Nurse Practice Act; Texas Nurse Practice Act; Texas Nursing Practice Act; Ohio Nurse Practice Act; state practice acts; Dental Practice Act; nursing law; Indian Child Welfare Act      |
| T0054      | Accounting and Bookkeeping             | Accounting Principles                     | ok          |         0.747 | -        | accounting; financial accounting; fund accounting; accounting policies; bookkeeping; accounting controls; business accounting; accounting systems; accounting considerations; accounting practices                                      |
| T0374      | Virtual Desktop and Device Acronyms    | Acronym-Based Technical Codes             | mixed       |         0.752 | -        | CVAD; AVD; MVPD; VDI; EDD; eRAD; LVAD; EcoVadis; CVA; CV                                                                                                                                                                                |
| T0313      | Installation Techniques                | Product and Fixture Installation          | ok          |         0.755 | Priyanka | installation; installation techniques; installation service; window installation; hardware installation; product installation; installation best practices; software installation; manhole installation; tool installation requirements |
| T0090      | Reading and Literacy Skills            | Reading Comprehension                     | ok          |         0.761 | Lochan   | reading; print reading; trace reading; reading comprehension; reading English; dump reading; blueprint reading; reading prints; English literacy; ReadSoft                                                                              |
| T0070      | Construction and Safety Regulations    | Regulatory Compliance and Permitting      | ok          |         0.764 | Lochan   | construction regulations; safety regulations; building regulations; building and safety regulations; OSHA regulations; permitting; health and safety regulations; EPA permits; EPA Regulations; environmental permits                   |
| T0053      | Privacy and Data Protection            | Health Information Privacy                | ok          |         0.767 | -        | patient privacy regulations; privacy guidelines; privacy compliance; privacy regulations; patient privacy; privacy; data privacy; privacy standards compliance; health information privacy; confidentiality                             |

## Cut B group names (L4 = 8, L3 = 25)

| flag   |   groups |
|:-------|---------:|
| ok     |       30 |
| mixed  |        3 |

| level   | group_id   | new_name                                    | flag   |   n_topics | reason                                                                                                      |
|:--------|:-----------|:--------------------------------------------|:-------|-----------:|:------------------------------------------------------------------------------------------------------------|
| L4      | BL4_001    | Patient Care Management                     | ok     |         17 | All topics relate to delivering and coordinating clinical care for patients                                 |
| L4      | BL4_002    | Regulatory Compliance and Safety            | ok     |         25 | Topics focus on standards, regulations, and safety procedures across industries                             |
| L4      | BL4_003    | Financial Operations and Management         | ok     |         38 | Child topics cover accounting, budgeting, reporting, and other finance‑related processes                    |
| L4      | BL4_004    | Enterprise Operations Management            | ok     |         54 | Topics describe managing processes, projects, resources, and stakeholder relationships in an organization   |
| L4      | BL4_005    | Technical Engineering and Maintenance       | ok     |         43 | All items involve engineering design, equipment operation, and maintenance activities                       |
| L4      | BL4_006    | Enterprise IT Systems and Cloud Services    | ok     |         53 | Child topics are centered on IT infrastructure, cloud platforms, networking, and software development tools |
| L4      | BL4_007    | Creative Marketing and Communication        | ok     |         47 | Topics pertain to visual design, content creation, branding, and marketing communications                   |
| L4      | BL4_008    | Data and Analytical Sciences                | ok     |         58 | The list groups data handling, laboratory testing, and analytical modeling activities                       |
| L3      | BL3_001    | Patient Care and Clinical Nursing           | ok     |         17 | All topics relate to nursing practice, patient-centered care, and clinical procedures                       |
| L3      | BL3_002    | Workplace Safety and Sanitation             | ok     |          8 | Topics focus on cleaning, hygiene, safety systems, and environmental health standards                       |
| L3      | BL3_003    | Regulatory Standards and Compliance         | ok     |         17 | Child topics cover codes, regulations, standards, and compliance processes across industries                |
| L3      | BL3_004    | Financial Operations and Sales Management   | ok     |         13 | Topics involve financial transaction processing, banking products, and sales/closing activities             |
| L3      | BL3_005    | Financial Management and Reporting          | ok     |         25 | All items pertain to accounting, budgeting, reporting, and broader financial administration                 |
| L3      | BL3_006    | Contract and Procurement Management         | mixed  |         10 | Topics include contract/vendor management but also recruitment, which is unrelated                          |
| L3      | BL3_007    | Operations and Logistics Management         | ok     |         13 | Child topics cover inventory, fleet, warehouse, scheduling, and overall operations support                  |
| L3      | BL3_008    | Risk and Incident Management                | ok     |          9 | All topics involve managing risk, incidents, security threats, and related legal actions                    |
| L3      | BL3_009    | Human Resources and Stakeholder Management  | ok     |          9 | Topics center on HR functions, leadership, onboarding, and stakeholder engagement                           |
| L3      | BL3_010    | Project and Process Management              | ok     |         13 | All topics involve planning, coordination, and management of projects or processes                          |
| L3      | BL3_011    | Electrical Engineering and Automation       | mixed  |         16 | Most topics are electrical design and automation, but unrelated items like keyboard typing break cohesion   |
| L3      | BL3_012    | Mechanical and Facility Operations          | ok     |         27 | Child topics cover a wide range of hands‑on mechanical, equipment, and building systems work                |
| L3      | BL3_013    | Network and Communication Technologies      | mixed  |         12 | Topics mix core networking with marketing and service‑desk skills that do not fit a single area             |
| L3      | BL3_014    | IT Systems Installation and Support         | ok     |          8 | All items relate to setting up, configuring, and troubleshooting computer hardware and software             |
| L3      | BL3_015    | Enterprise Cloud and Software Architecture  | ok     |         33 | Topics share focus on cloud platforms, enterprise systems, and software/architecture design                 |
| L3      | BL3_016    | Creative Design and Content Production      | ok     |         17 | All topics involve visual, media, or written content creation and related tools                             |
| L3      | BL3_017    | Learning and Development Design             | ok     |          7 | Child topics center on psychology, instructional design, and training development                           |
| L3      | BL3_018    | Verbal Communication Skills                 | ok     |          7 | All child topics involve spoken or linguistic interaction and presentation                                  |
| L3      | BL3_019    | Digital Media and Communications            | ok     |          8 | Topics cover creation, distribution, and management of digital content and media channels                   |
| L3      | BL3_020    | Marketing Strategy and Research             | ok     |          8 | All items relate to planning, analyzing, and executing marketing initiatives                                |
| L3      | BL3_021    | Laboratory Testing & Quality Assurance      | ok     |         18 | Child topics focus on diagnostic, analytical, and quality inspection procedures in labs                     |
| L3      | BL3_022    | Data‑Driven Business Analytics              | ok     |         14 | Topics share emphasis on analytical modeling, forecasting, and optimization for business decisions          |
| L3      | BL3_023    | Enterprise Data Management                  | ok     |          8 | All topics involve storing, organizing, and optimizing large‑scale data assets                              |
| L3      | BL3_024    | Performance Measurement & Monitoring        | ok     |          7 | Child topics center on assessing, tracking, and monitoring system or business performance                   |
| L3      | BL3_025    | Enterprise Documentation and Tracking Tools | ok     |         11 | All items are software tools for managing documents, records, and project/issue tracking                    |

## Misfit skills (335 hierarchy topics, assigned members)

Cosine of each skill to its own topic centroid and to the nearest other hierarchy topic centroid (normalised vectors, Lochan's centroids). Skills: 7,808. Closer to another topic: 590. Lowest 5% own-topic cosine (<= 0.7667): 391. Both: 188. Listed (union): 793 (`misfits.csv`). The 30 with the most negative margin (own minus nearest) are in the review sheets.

## Review sheets

`review_dhanush.xlsx`, `review_priyanka.xlsx`, `review_lochan.xlsx` (tabs topics / groups / misfits); how to decide: `README.md`. Items per sheet:

| reviewer   |   disagreement |   flagged |   group |   misfit |   random |   total |
|:-----------|---------------:|----------:|--------:|---------:|---------:|--------:|
| Dhanush    |              4 |        16 |      12 |       10 |       17 |      59 |
| Lochan     |             11 |         9 |      10 |       10 |       18 |      58 |
| Priyanka   |             15 |         8 |      11 |       10 |       15 |      59 |

Random sample: seed 20261105, 30 topics that are neither flagged nor in the top 30; the first 10 are in all three sheets (`shared = yes`) to measure agreement.

# Glossary

Terms used in the NODAA documentation. Clinical definitions follow common WHO and UNICEF usage; national protocols may define them differently.

| Term | Meaning |
|---|---|
| ADR | Architecture decision record. A short document recording one significant decision, its context and the options rejected. See [ADRs](adr/README.md). |
| Admission | Entry of a screened beneficiary into a treatment programme (an enrolment). |
| BDD | Behaviour-driven development. Requirements written as readable scenarios (Given, When, Then) that are also automated tests; here with pytest-bdd in `features/`. |
| Beneficiary | A person receiving assistance: a child aged 6 to 59 months or a PBW/G. |
| C4 model | A way of describing software architecture at four levels: context, containers, components and code. |
| CMAM | Community-based Management of Acute Malnutrition. An approach that treats most acutely malnourished children at community level (OTP, TSFP) rather than in hospital, with community screening and outreach. |
| CODA | Conditional On-Demand Assistance, WFP's platform for digitising nutrition treatment programmes (public sources). NODAA is not affiliated with it. |
| Cooperating partner | NGO or government body that runs nutrition sites on behalf of, or with, a programme. |
| Cure rate | Share of programme exits that were cured, with transfers excluded from the denominator. |
| Default rate | Share of exits that were defaulters. |
| Defaulter | A beneficiary who stops attending, defined here as missing a configured number of consecutive scheduled visits (default 3). |
| DHIS2 | District Health Information Software 2. Open-source health management information system used by many ministries of health. |
| dataValueSet | DHIS2 format for submitting aggregate values: data element, period, organisation unit and value. |
| DPIA | Data protection impact assessment. |
| DRF | Django REST Framework. |
| Enrolment | One treatment episode of one beneficiary in OTP or TSFP, from admission to discharge. |
| Enumerator | Field staff who register, screen and record visits. |
| Event (sync) | One action recorded on a device while offline, sent to the server with a unique `event_id`. |
| FHIR | Fast Healthcare Interoperability Resources, an HL7 standard for exchanging health data. Optional for NODAA. |
| HMAC | Hash-based message authentication code. Used here as a keyed one-way function to pseudonymise identifiers. |
| Idempotent | Having the same effect whether performed once or many times. |
| MAM | Moderate acute malnutrition. In children 6 to 59 months, commonly MUAC 115 to 124 mm (or weight-for-height z-score between -3 and -2) without oedema. Treated in TSFP. |
| MADR | Markdown Any Decision Records, the ADR template used here. |
| M&E | Monitoring and evaluation. |
| MUAC | Mid-upper arm circumference, measured with a coloured tape in millimetres. A quick screening and admission criterion. |
| Non-response | Failure to reach discharge criteria within a set time in treatment (default 16 weeks here). |
| Oedema | Bilateral pitting oedema (nutritional oedema, kwashiorkor). Any grade classifies a child as SAM. |
| OIDC | OpenID Connect, an identity layer on OAuth 2.0 used for single sign-on. |
| OTP | Outpatient Therapeutic Programme. Treats SAM without medical complications at community level with RUTF and routine medicines, usually with weekly or fortnightly visits. |
| P-code | Place code. Unique identifier for an administrative area, maintained in the common operational datasets coordinated by OCHA. |
| PBW/G | Pregnant and breastfeeding women and girls. Screened by MUAC; commonly treated in TSFP below a cut-off such as 230 mm. |
| Pseudonymisation | Replacing an identifier with a value that cannot be linked back to the person without additional information kept separately (here, a secret key). |
| RPO / RTO | Recovery point objective (maximum data loss) and recovery time objective (maximum downtime). |
| RUSF | Ready-to-use supplementary food. Lipid-based paste used to treat MAM in TSFP. |
| RUTF | Ready-to-use therapeutic food. Energy-dense lipid-based paste (about 500 kcal per 92 g sachet) used to treat SAM in OTP. |
| SAM | Severe acute malnutrition. In children 6 to 59 months, commonly MUAC below 115 mm, weight-for-height z-score below -3, or bilateral pitting oedema. |
| Site | Nutrition site or health facility where OTP and TSFP services are delivered. |
| Smartcard | Contactless card held by the caregiver, tapped to identify the beneficiary and confirm a distribution. |
| Sphere | The Sphere Handbook: humanitarian charter and minimum standards. For treatment of acute malnutrition it sets targets such as cure above 75%, deaths below 10% (SAM) or 3% (MAM), defaulters below 15%. |
| Stabilisation centre | Inpatient facility for SAM with medical complications or failed appetite test. |
| TSFP | Targeted Supplementary Feeding Programme. Treats MAM in children and acute malnutrition in PBW/G with supplementary food, usually with fortnightly visits. |
| Twelve-factor | A set of practices for building portable services; here mainly configuration through environment variables. |
| UID (card) | Serial number of a contactless card. Not a secret. |
| WAF | Web application firewall. |

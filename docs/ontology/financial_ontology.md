
# Financial Knowledge Graph Ontology

## 1. Purpose

Represent financial, operational, product, risk, and organizational
information disclosed in SEC 10-K filings as a source-grounded graph.

Initial corpus:
- Microsoft (MSFT)
- NVIDIA (NVDA)
- Amazon (AMZN)

## 2. Core node labels

### Company
Properties:
- company_id
- name
- ticker
- cik

### Filing
Properties:
- filing_id
- accession
- filing_date
- report_date
- form

### Section
Properties:
- section_id
- item_number
- title

### Chunk
Properties:
- chunk_id
- text
- chunk_type
- token_count
- start_char
- end_char
- start_line
- end_line

### BusinessSegment
Properties:
- segment_id
- name
- description

### Product
Properties:
- product_id
- name
- category

### Risk
Properties:
- risk_id
- title
- description
- risk_category

### FinancialMetric
Properties:
- metric_id
- name
- value
- unit
- currency
- period
- metric_context

### Organization
Properties:
- organization_id
- name
- organization_type

## 3. Relationships

- Company -[:FILED]-> Filing
- Filing -[:HAS_SECTION]-> Section
- Section -[:CONTAINS_CHUNK]-> Chunk
- Company -[:HAS_SEGMENT]-> BusinessSegment
- Company -[:OFFERS_PRODUCT]-> Product
- Company -[:HAS_RISK]-> Risk
- Company -[:REPORTED_METRIC]-> FinancialMetric
- Organization -[:SUPPLIES_TO]-> Company
- Organization -[:CUSTOMER_OF]-> Company
- Product -[:BELONGS_TO]-> BusinessSegment
- DomainEntity -[:EVIDENCED_BY]-> Chunk

## 4. Evidence requirements

Every extracted entity and relationship must retain:
- Source chunk ID
- Evidence text
- Confidence score
- Assertion status
- Extraction model/version

Assertion status:
- EXPLICIT: directly disclosed by the filing
- INFERRED: derived from disclosed information

Inferred facts must never be presented as explicitly disclosed facts.

## 5. Identity and deduplication

Use stable identifiers:
- Company: ticker + CIK
- Filing: accession number
- Section: filing ID + item number
- Chunk: filing ID + section ID + chunk sequence
- Other entities: normalized name + entity type + company context

Entity resolution must preserve distinct entities that happen to
share similar names.

## 6. Financial metric rules

Financial metrics must preserve:
- Original reported value
- Currency
- Unit or scale
- Reporting period
- Metric name
- Source evidence

Do not assume all values are USD or that all financial periods
are calendar years.

## 7. Extraction constraints

- Extract only information supported by the source chunk.
- Do not invent suppliers, customers, products, or financial values.
- Preserve uncertainty and conditional language.
- Do not merge distinct entities without supporting evidence.
- Preserve source provenance for every extracted fact.
- Treat table rows and narrative disclosures as evidence.

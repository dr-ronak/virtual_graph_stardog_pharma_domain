# Pharma GraphRAG architecture

**Stardog Virtual Graphs · Streamlit · RDFLib · Ollama**

Which drugs are in Phase 3 diabetes trials, and what adverse events have been reported for those drugs? This guide follows that question from the Streamlit search box to the graph records behind the answer.

| Scope | Capabilities |
| --- | --- |
| Working local demo | Streamlit, fictional RDF data, fixed SPARQL patterns, evidence tables, relationship map and template summaries |
| Optional integrations | Stardog for live graph queries and Ollama for local language generation. Both connectors are included. Live testing is pending. |
| Proposed extension | Permission-aware document search, vector retrieval, evidence ranking, citation validation and abstention |

## 1. End-to-end GraphRAG architecture

The application reads one graph source per request. RDFLib runs the demo locally. In Stardog mode, a Virtual Graph makes PostgreSQL records available through the same RDF vocabulary. The proposed document branch adds passages from authorized sources when graph records alone cannot answer a question.

```mermaid
flowchart TD
    subgraph Graph["Structured evidence"]
        SQL[(PostgreSQL)] -->|JDBC and SMS2 mappings| VG[Stardog Virtual Graph]
        TTL[Mock Turtle file] --> RDF[RDFLib]
        VG -->|Remote mode| G[SPARQL retrieval]
        RDF -->|Local mode| G
    end
    subgraph Docs["Proposed document retrieval"]
        PDF[Approved protocols and reports] --> IDX[Extract passages and link entity IDs]
        IDX -->|Embeddings and permissions| V[(Vector index)]
        V --> P[Authorized passages]
    end
    G --> E[Graph evidence]
    E --> T[Template summary]
    E --> UI[Streamlit evidence view]
    T --> UI
    T --> L[Optional Ollama draft]
    L --> UI
    E -.-> F[Proposed evidence ranking]
    P -.-> F
    F -.-> C[Generate and verify cited claims]
    C -.-> UI
    classDef source fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    classDef result fill:#d1fae5,stroke:#047857,color:#064e3b
    classDef planned fill:#f3e8ff,stroke:#7e22ce,color:#581c87
    class SQL,VG,TTL,RDF source
    class E,UI,T result
    class PDF,IDX,V,P,F,C planned
```

**Why virtualize the graph?** Stardog translates SPARQL into source queries using SMS2 mappings. This avoids a full RDF copy, allows committed updates to appear without a scheduled reload and gives analysts a consistent vocabulary. Query latency and availability depend on the underlying database and network.

**When would document retrieval help?** A trial record can identify its phase. A question about eligibility criteria may require a specific protocol version. Preserve the trial ID, document ID, version, page and access permissions on each indexed passage.

## 2. GraphRAG query execution pipeline

This flow shows the **current demo**. The application matches known terms and fills a fixed query pattern. Ollama receives the question and summarized evidence only after retrieval.

```mermaid
flowchart TD
    A[Question in Streamlit] --> B[Read selected graph catalog]
    B --> C[Match entities and filter terms]
    C --> D{Supported lookup?}
    D -->|No| H[Suggest a supported search]
    D -->|Yes| Q[Build SPARQL with literal filters]
    Q --> R[Query selected graph]
    R --> M{Matching rows?}
    M -->|No| N[Show filters and empty result]
    M -->|Yes| E[Group distinct trials and reports]
    E --> S[Create template summary]
    S --> O{Ollama enabled?}
    O -->|Yes| L[Request a local draft]
    O -->|No| U[Display summary and evidence]
    L -->|Success| W[Display draft alongside summary]
    L -->|Unavailable| U
    W --> V[Inspect graph, records and SPARQL]
    U --> V
    classDef decision fill:#fef3c7,stroke:#b45309,color:#78350f
    classDef evidence fill:#d1fae5,stroke:#047857,color:#064e3b
    class D,M,O decision
    class E,S,V evidence
```

### Worked example

**Question:** Which drugs are being studied for diabetes in Phase 3, and what events have been reported for them?

The search combines disease and phase with AND. The optional report pattern keeps drugs that have no matching reports. This equivalent SPARQL query runs against the Stardog graph. For local RDFLib, remove the `GRAPH` wrapper and its matching brace.

```sparql
PREFIX ph: <http://example.org/pharma/>
SELECT DISTINCT ?name ?trial ?report ?event ?severity
WHERE {
  GRAPH <virtual://pharma_vg> {
    ?drug ph:drugName ?name ;
          ph:investigatedIn ?trial .
    ?trial ph:hasPhase "Phase 3" ;
           ph:studiesDisease/ph:diseaseName "Diabetes" .
    OPTIONAL {
      ?drug ph:hasReportedEvent ?report .
      ?report ph:eventName ?event ;
              ph:hasSeverity ?severity .
    }
  }
}
ORDER BY ?name ?report
```

**Expected evidence from the local Streamlit fixture**

| Drug | Trial | Drug-level report | Event | Severity |
| --- | --- | --- | --- | --- |
| Drug Alpha | CT001 | AE001 | Nausea | Mild |
| Drug Alpha | CT001 | AE004 | Fatigue | Moderate |
| Drug Delta | CT005 | — | — | — |

Three result rows represent **two drugs, two trials and two reports**. Drug Delta remains visible because its report is optional. The separate PostgreSQL tutorial uses a smaller dataset with different trial IDs.

**Proposed hybrid execution.** Authenticate the user before retrieval. Apply source permissions in both search branches. Join graph evidence and passages using stable entity IDs, rank the matches, and retain document versions and page references. Withhold claims that lack supporting evidence. If sources conflict, show the conflict for review.

## 3. Pharma knowledge graph model

The solid edges show relationships used by the demo. Dashed edges show the proposed document model. Linking a protocol to its trial keeps passages from different trials of the same drug separate.

```mermaid
flowchart TD
    D[Drug] -->|investigatedIn| T[Clinical trial]
    D -->|hasReportedEvent| R[Adverse event report]
    D -->|drugName| N[Drug name]
    T -->|studiesDisease| C[Disease]
    C -->|diseaseName| DN[Disease name]
    T -->|hasPhase| PH[Trial phase]
    R -->|eventName| EN[Event name]
    R -->|hasSeverity| SE[Severity]
    T -.->|hasProtocol| P[Protocol version]
    P -.->|hasPassage| X[Document passage]
    X -.->|sourcePage| PG[Page reference]
    classDef entity fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a
    classDef proposed fill:#f3e8ff,stroke:#7e22ce,color:#581c87
    class D,T,C,R entity
    class P,X,PG proposed
```

### Mapping and interpretation rules

| PostgreSQL source | Resource identifier | Relationship rule |
| --- | --- | --- |
| drug_master | drug_id | Use one drug IRI template across all mappings. |
| clinical_trial | trial_id | Link the trial to the drug through drug_id. Store phase on the trial. |
| clinical_trial | disease_id | Reuse a disease IRI across trials that share a disease. |
| adverse_event | event_id | Link the report to the drug through drug_id. |

The prototype uses the namespace `http://example.org/pharma/`. Where source systems use different drug identifiers, resolve them through a reviewed crosswalk. Count distinct trial and report IDs to prevent overcounting when joins multiply rows.

> [!IMPORTANT]
> The sample graph cannot identify which trial recorded an event or establish causality. That first question requires a verified report-to-trial relationship. A missing report provides no evidence of safety. All examples are fictional.

### Review before deployment

- Verify applied filters. The demo can ignore unrecognized words and does not reliably interpret complex comparisons.
- Replace the full catalog scan and 500-row demo limit with indexed entity search and pagination.
- Test denied access, model outages, missing evidence and conflicting document versions before using sensitive data.

### Further reading

[Stardog Virtual Graphs](https://docs.stardog.com/virtual-graphs/) · [SMS2 mapping tutorial](https://docs.stardog.com/tutorials/virtual-graph-mappings) · [Query optimization](https://docs.stardog.com/virtual-graphs/optimization)

# Trial Atlas | Pharma GraphRAG with Stardog and Streamlit

**Project goal** — Give research analysts a way to explore drug, trial and safety records, then verify each answer against its source evidence.

The first question this project tackles is **“Which drugs are being studied for diabetes in Phase 3, and what events have been reported for those drugs?”** The prototype answers it with fictional graph data. The proposed next phase adds evidence from authorized documents.

> [!IMPORTANT]
> Use synthetic data only. A report linked to a drug does not establish which trial recorded the event or whether the drug caused it. A missing report cannot establish safety.

## Project scope

| Capability | Status | How it works |
| --- | --- | --- |
| Streamlit interface and RDF search | Implemented and locally tested | RDFLib queries the bundled Turtle fixture. |
| Evidence exploration | Implemented | View the graph, inspect SPARQL and download matching rows as CSV. |
| Default answers | Implemented | Templates summarize distinct trials and reports for each drug. |
| Stardog Virtual Graph | Connector included, live validation pending | A fixed SPARQL query reads an existing graph over HTTP. |
| Local LLM | Optional, live validation pending | Ollama receives the question and deduplicated graph evidence. |
| Hybrid document retrieval | Proposed | Link passages to graph entities and retrieve supporting text alongside graph records. |
| Enterprise controls | Proposed | Apply authorization, audit logging, evidence checks and review before any production use. |

## 1. Current application architecture

```mermaid
flowchart TD
    U[Analyst in Streamlit] --> C[Read selected source catalog]
    C --> P[Match known terms and IDs]
    P --> Q[Add filters to fixed SPARQL]
    Q --> S{Selected source}
    S -->|Mock RDF| L[RDFLib and mock.ttl]
    S -->|Stardog| V[Virtual Graph pharma_vg]
    V -->|SMS2 mappings and JDBC| DB[(PostgreSQL)]
    DB -->|Source rows| V
    L --> E[Matching graph records]
    V --> E
    E --> T[Distinct trials and reports]
    T --> A[Template summary]
    T -->|Optional| O[Local Ollama draft]
    E --> R[Relationship map and CSV]
    R --> UI[Streamlit results]
    A --> UI
    O --> UI
```

The app selects one graph source per search. It matches known terms without regard to case. Values in one field use OR, while filters across fields use AND. Unknown words can be ignored. Check **Applied filters** before interpreting the results. The model only summarizes evidence and cannot change the query.

### Why use a Virtual Graph?

Stardog translates a graph query into source queries using declarative mappings. The source tables can remain in PostgreSQL. This reduces duplicate storage, lets committed changes become visible without a full graph reload and gives analysts a shared vocabulary. Source availability, database load and network latency still affect query performance. Use versioned snapshots when a report must be reproducible.

## 2. Graph model

```mermaid
flowchart LR
    D[Drug] -->|investigatedIn| T[Clinical trial]
    T -->|studiesDisease| C[Disease]
    T -->|hasPhase| P[Phase]
    D -->|hasReportedEvent| E[Adverse event report]
    E -->|hasSeverity| S[Severity]
```

Use the namespace `http://example.org/pharma/`. The application expects the following paths.

| Source table | Resource key | Properties and links |
| --- | --- | --- |
| drug_master | drug_id | drugName |
| clinical_trial | trial_id | Drug → investigatedIn → trial, hasPhase, studiesDisease |
| clinical_trial | disease_id | diseaseName |
| adverse_event | event_id | Drug → hasReportedEvent → report, eventName, hasSeverity |

Reuse the same drug IRI template in all three mappings, for example `http://example.org/pharma/drug/{drug_id}`. For different source identifiers, maintain a reviewed crosswalk. Use stable IDs for aggregation in production. The prototype groups summaries by drug name and expects unique names.

**Counting rule.** Drug Alpha has two trials and two drug-level reports in the local fixture. A join returns four rows. The correct totals are two trials and two reports. Use distinct resource identifiers and keep trial and report evidence separate.

## 3. Run the prototype

Use Python 3.12. From the extracted application directory containing `app.py`, create a virtual environment.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python test_demo.py
python -m streamlit run app.py
```

In Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` instead of the `source` command. Open [localhost:8501](http://localhost:8501) and select **Mock RDF**. The default mode works without database credentials or an LLM.

| Project file | Responsibility |
| --- | --- |
| `app.py` | Streamlit interface, filters, graph display and export |
| `engine.py` | Term matching, retrieval, summaries and Ollama requests |
| `mock.ttl` | Five drugs, six trials, three diseases and five reports |
| `test_demo.py` | Local retrieval and Streamlit smoke tests |
| `requirements.txt` | Python dependencies |
| `.streamlit/config.toml` | Streamlit theme and settings |

### Optional local generation

Install [Ollama](https://ollama.com/) on the Streamlit host, start its service and run `ollama pull llama3.2`. Enable **Generate with local Ollama**. The app posts the question and summarized evidence to `http://127.0.0.1:11434/api/generate`. Review the draft against the matching records. If generation fails, the template summary remains available.

### Optional Stardog integration

Use the companion Stardog tutorial for the PostgreSQL schema, sample inserts, JDBC properties and complete SMS2 mappings. These are separate from the local Turtle fixture.

1. Load the fictional tables into PostgreSQL and configure a read-only login. Install the appropriate JDBC driver for the Stardog deployment.
2. Prepare `pharma.properties` and `pharma.sms`. Keep credentials outside Git.
3. Run the following commands with an authorized Stardog CLI connection. Skip database creation if `pharma` already exists. Register the graph only once.

```bash
stardog-admin db create -n pharma
stardog-admin virtual add -d pharma -n pharma_vg pharma.properties pharma.sms
stardog-admin virtual list
```

4. Set the application credentials in Bash before starting Streamlit. Replace the example hostname and username. The password prompt hides input.

```bash
export STARDOG_QUERY_URL="https://your-stardog-host/pharma/query"
export STARDOG_USER="demo_reader"
read -rsp "Stardog password: " STARDOG_PASSWORD
echo
export STARDOG_PASSWORD
python -m streamlit run app.py
```

5. Select **Stardog · pharma_vg**. Confirm the endpoint supports HTTP Basic authentication and the account can read the graph. A connection error should remain visible to the user.

## 4. Verify retrieval

Run this query in Stardog Studio against the `pharma` database. For RDFLib's default graph, remove the `GRAPH` wrapper and its matching closing brace.

```sparql
PREFIX ph: <http://example.org/pharma/>
SELECT DISTINCT ?name ?trial ?report ?event ?severity
WHERE {
  GRAPH <virtual://pharma_vg> {
    ?drug ph:drugName ?name ;
          ph:investigatedIn ?trial .
    ?trial ph:studiesDisease/ph:diseaseName "Diabetes" ;
           ph:hasPhase "Phase 3" .
    OPTIONAL {
      ?drug ph:hasReportedEvent ?report .
      ?report ph:eventName ?event ;
              ph:hasSeverity ?severity .
    }
  }
}
ORDER BY ?name ?report
```

### Expected results by fixture

The tutorial and app use separate mock datasets. Their trial identifiers differ. Never combine the rows below into one answer.

| Source | Drug | Phase 3 diabetes trial | Drug-level evidence |
| --- | --- | --- | --- |
| Local mock.ttl | Drug Alpha | CT001 | AE001 nausea, AE004 fatigue |
| Local mock.ttl | Drug Delta | CT005 | No matching report |
| PostgreSQL tutorial | Drug Alpha | CT001 | AE001 nausea |
| PostgreSQL tutorial | Drug Delta | CT004 | No matching report |

The optional pattern preserves Drug Delta. For a freshness check in the tutorial database, change CT004 to Phase 4 and commit. Rerun the query and verify that Delta disappears. Restore Phase 3 and verify that it returns. This test requires an active Stardog connection.

## 5. Proposed hybrid GraphRAG architecture

The next phase adds document evidence for questions that structured records alone cannot answer. For example, an analyst could ask which protocol passages describe the eligibility criteria for a particular trial.

```mermaid
flowchart TD
    D[Approved documents] --> I[Extract passages and source metadata]
    I --> L[Link trial and drug IDs]
    L --> V[(Vector index)]
    Q[Authenticated question] --> P[Authorize and resolve entities]
    P --> G[Read-only Stardog retrieval]
    P --> R[Permission-filtered passage search]
    V --> R
    R --> F[Merge and rank evidence by entity ID]
    G --> F
    F --> C{Sufficient evidence?}
    C -->|No| A[Clarify or abstain]
    C -->|Yes| M[Draft answer with references]
    M --> H[Check claims and citations]
    H -->|Supported| U[Show answer and sources]
    H -->|Unsupported| A
```

### Implementation plan

| Milestone | Deliverable | Acceptance check |
| --- | --- | --- |
| 1. Validate live retrieval | Test PostgreSQL, Stardog and the Streamlit connector together | Results match the tutorial fixture before and after the freshness test. |
| 2. Index documents | Chunk approved synthetic protocols. Store document ID, version, section, page, entity IDs and permissions. | A passage links back to its exact source location and the correct trial. |
| 3. Combine evidence | Add a vector store such as Qdrant and merge results by entity ID. | Two trials of the same drug retain separate protocol evidence. |
| 4. Verify generation | Require a record ID or passage reference for each factual claim. | Unsupported answers are withheld and conflicting evidence is flagged. |
| 5. Prepare for review | Add role-based access, audit logging, query limits and failure monitoring. | Unauthorized records never reach the prompt, response, logs or export. |

### Evaluation and operating limits

- **Local regression tests** — Run `python test_demo.py`. Check that “Phase 4 cancer” returns no records and “List all trials” shows five drugs, six trials and five reports.
- **Scale** — The prototype reads the catalog on each run, rejects more than 500 joined rows and draws the first 40 rows. Replace catalog scans with indexed entity lookup before scaling.
- **Answer quality** — Maintain reviewed questions with expected entity IDs and passages. Measure evidence recall, citation correctness, unsupported claims and appropriate abstention.
- **Operational readiness** — Measure query latency and source load. Test denied access, stale documents, timeouts and model outages. Restrict query operations and treat retrieved documents as untrusted input.

## References

- [Stardog Virtual Graphs](https://docs.stardog.com/virtual-graphs/)
- [SMS2 mapping tutorial](https://docs.stardog.com/tutorials/virtual-graph-mappings)
- [Virtual Graph registration](https://docs.stardog.com/stardog-admin-cli-reference/virtual/virtual-add)
- [Stardog query optimization](https://docs.stardog.com/virtual-graphs/optimization)

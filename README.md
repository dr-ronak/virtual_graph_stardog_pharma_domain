# Trial Atlas | Pharma GraphRAG demo

![Alt text](https://github.com/dr-ronak/virtual_graph_stardog_pharma_domain/blob/main/Screenshot%202026-12-20%20234321.png)

Use Python 3.12. Extract the archive and open a terminal in the pharma folder.

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python test_demo.py
    python -m streamlit run app.py

On Windows PowerShell activate with .venv\Scripts\Activate.ps1 instead. Open http://localhost:8501. The local RDF demo needs no database, model or API key after installation.

## Walkthrough

1. The default Phase 3 diabetes search finds CT001 and CT005. Drug Delta has no report in this dataset.
2. Select Drug Alpha. Two trials and two drug reports form four joined rows. The counters and summary count each distinct resource once. No report is assigned to a specific trial.
3. Try "Phase 4 cancer" for an empty result. Try "List all trials" to reset.
4. Inspect the map, download the source rows or copy the executed SPARQL.

## How it works

The app reads the small catalog from mock.ttl with RDFLib. A controlled vocabulary matcher turns known words and IDs into literal filters on a fixed SPARQL path. Within a field matches use OR, across fields AND. Unrecognized words can be ignored. Check the displayed filters. Negation, complex comparisons and medical questions are outside scope. Only drugs linked to trials with phase and disease are included. Event filters restrict which reports appear.

Default generation uses deterministic templates over the retrieved subgraph. For local LLM GraphRAG, install Ollama separately on the Streamlit host, start its service and run `ollama pull llama3.2`. Enable Ollama in the sidebar. The app sends the question and deduplicated evidence to localhost port 11434. You can enter another installed model. Verify generated claims using the source rows. Generation failures leave the deterministic summary available.

## Optional Stardog source

Use an existing pharma database and virtual://pharma_vg registered with the earlier pharma mappings. See https://docs.stardog.com/virtual-graphs/ . The SPARQL tab shows the exact required predicates under http://example.org/pharma/ . The mock Turtle file is a standalone fixture, not a virtual graph registration. Supply these environment variables to the app process, then select Stardog.

    export STARDOG_QUERY_URL='https://your-stardog-host/pharma/query'
    export STARDOG_USER='demo_reader'
    read -rs STARDOG_PASSWORD
    export STARDOG_PASSWORD
    python -m streamlit run app.py

Use a read-only test account supporting HTTP Basic authentication. No automatic fallback to mock results on source errors. The demo scans the catalog each run and rejects more than 500 joined rows. Use unique drug names and unambiguous ID suffixes. For larger deployments replace the catalog scan with indexed entity search and implement authorization, pagination and audit controls. Only use synthetic data. No patient information, medical advice or production validation.
# virtual_graph_stardog_pharma_domain

# Building a Stardog Virtual Graph for pharmaceutical data

**Which drugs are being studied for diabetes, in which trial phases, and what adverse events have been reported for those drugs?**

This tutorial answers that question by mapping three PostgreSQL tables to a Stardog Virtual Graph. You'll use fictional records, register a graph called `pharma_vg`, and query it from Stardog Studio. All SQL, mappings and queries are included below.

## What is a Virtual Graph?

A Virtual Graph presents external data as RDF triples. A mapping defines how columns become resource identifiers, properties and relationships. When you submit a SPARQL query, Stardog uses those mappings to generate source queries and assemble the results. The source rows stay in PostgreSQL without a full RDF import.

```mermaid
flowchart TD
    Q[Analyst in Stardog Studio] -->|SPARQL| S[Stardog database · pharma]
    S --> V[Virtual Graph · pharma_vg]
    M[SMS2 mappings] --> V
    V -->|SQL via JDBC| P[(PostgreSQL · pharma_demo)]
    P -->|Matching rows| V
    V -->|Graph results| S
```

## Benefits for pharma teams

| Benefit | Practical example |
| --- | --- |
| Fewer duplicate datasets | Query trial records without maintaining a full second copy in Stardog. |
| More current results | A committed phase update can appear on the next query without a scheduled RDF reload. |
| Shared terminology | Give analysts one relationship, such as `investigatedIn`, even when source systems use different column names. |
| Cross-system analysis | Connect trial and safety records through a governed drug identifier. Separate sources can use separate Virtual Graphs. |
| Reusable queries | If a source column is renamed, updating the mapping can preserve existing SPARQL queries. |
| Incremental adoption | Start with three tables and add more mappings as new questions arise. |

**Trade-offs.** Query speed and availability depend on the database, network and execution plan. Large joins can add load to operational systems. Consider materializing stable reference data or historical snapshots when you need predictable performance or reproducible reporting. Virtualization alone does not provide regulatory compliance.

## Prerequisites

- A running Stardog deployment with Virtual Graph support, the Stardog CLI and access to Stardog Studio.
- Permission to create or use a Stardog database and register a Virtual Graph.
- An empty PostgreSQL database named `pharma_demo` with a writable `public` schema for setup and a separate read-only login named `pharma_reader` for queries.
- A compatible [PostgreSQL JDBC driver](https://jdbc.postgresql.org/) available to Stardog. Follow the [data source configuration guide](https://docs.stardog.com/virtual-graphs/data-sources/data-source-configuration) for your deployment.

The examples assume a configured CLI connection. PostgreSQL `pharma_demo` and Stardog `pharma` are separate databases.

## 1. Create the sample data

Run this SQL once in PostgreSQL as the setup user. The data is fictional. The simplified schema represents one investigated drug and one disease per trial.

```sql
CREATE TABLE public.drug_master (
    drug_id TEXT PRIMARY KEY,
    drug_name TEXT NOT NULL
);

CREATE TABLE public.clinical_trial (
    trial_id TEXT PRIMARY KEY,
    drug_id TEXT NOT NULL REFERENCES public.drug_master(drug_id),
    disease_id TEXT NOT NULL,
    disease TEXT NOT NULL,
    phase TEXT NOT NULL
);

CREATE TABLE public.adverse_event (
    event_id TEXT PRIMARY KEY,
    drug_id TEXT NOT NULL REFERENCES public.drug_master(drug_id),
    event_name TEXT NOT NULL,
    severity TEXT NOT NULL
);

INSERT INTO public.drug_master VALUES
    ('D001', 'Drug Alpha'),
    ('D002', 'Drug Beta'),
    ('D003', 'Drug Gamma'),
    ('D004', 'Drug Delta');

INSERT INTO public.clinical_trial VALUES
    ('CT001', 'D001', 'DM', 'Diabetes', 'Phase 3'),
    ('CT002', 'D002', 'CA', 'Cancer',   'Phase 2'),
    ('CT003', 'D003', 'DM', 'Diabetes', 'Phase 4'),
    ('CT004', 'D004', 'DM', 'Diabetes', 'Phase 3');

INSERT INTO public.adverse_event VALUES
    ('AE001', 'D001', 'Nausea',    'Mild'),
    ('AE002', 'D002', 'Headache',  'Moderate'),
    ('AE003', 'D003', 'Dizziness', 'Mild');

GRANT USAGE ON SCHEMA public TO pharma_reader;
GRANT SELECT ON public.drug_master, public.clinical_trial,
    public.adverse_event TO pharma_reader;
```

## 2. Define the graph model

```mermaid
flowchart LR
    D[Drug] -->|investigatedIn| T[ClinicalTrial]
    T -->|studiesDisease| C[Disease]
    T -->|hasPhase| P[Phase 3]
    D -->|hasReportedEvent| E[AdverseEvent]
    E -->|hasSeverity| S[Mild]
```

Every mapping uses the same drug IRI template. For example, `D001` always becomes `http://example.org/pharma/drug/D001`. This is how the three tables connect. If two systems use different IDs for the same drug, resolve them through a curated crosswalk before constructing IRIs.

> [!IMPORTANT]
> An event is linked to a drug. The data cannot establish which trial reported the event or whether the drug caused it. Trial-specific analysis requires an explicit link from the report to the trial.

## 3. Configure the PostgreSQL connection

Create `pharma.properties` locally. Replace the host and password placeholders. The database host must be reachable from the Stardog server.

```properties
jdbc.url=jdbc:postgresql://db-host:5432/pharma_demo
jdbc.driver=org.postgresql.Driver
jdbc.username=pharma_reader
jdbc.password=REPLACE_LOCALLY
```

Keep credentials out of Git. Add `pharma.properties` to `.gitignore` before creating a credentialed version. Use approved secret management and encrypted connections in a shared environment.

## 4. Map the tables with SMS2

Save the entire block as `pharma.sms`. Each `FROM SQL` selects columns, `TO` defines triples, and `WHERE` constructs identifiers. The mappings supply the class assertions directly, so the example does not require a separate ontology file or reasoning.

```sparql
PREFIX ph: <http://example.org/pharma/>

MAPPING ph:DrugMapping
FROM SQL {
    SELECT drug_id, drug_name FROM public.drug_master
}
TO {
    ?drug a ph:Drug ;
          ph:drugName ?drug_name .
}
WHERE {
    BIND(template("http://example.org/pharma/drug/{drug_id}") AS ?drug)
};

MAPPING ph:TrialMapping
FROM SQL {
    SELECT trial_id, drug_id, disease_id, disease, phase
    FROM public.clinical_trial
}
TO {
    ?drug ph:investigatedIn ?trial .
    ?trial a ph:ClinicalTrial ;
           ph:studiesDisease ?condition ;
           ph:hasPhase ?phase .
    ?condition a ph:Disease ;
               ph:diseaseName ?disease .
}
WHERE {
    BIND(template("http://example.org/pharma/drug/{drug_id}") AS ?drug)
    BIND(template("http://example.org/pharma/trial/{trial_id}") AS ?trial)
    BIND(template("http://example.org/pharma/disease/{disease_id}") AS ?condition)
};

MAPPING ph:EventMapping
FROM SQL {
    SELECT event_id, drug_id, event_name, severity
    FROM public.adverse_event
}
TO {
    ?drug ph:hasReportedEvent ?report .
    ?report a ph:AdverseEvent ;
            ph:eventName ?event_name ;
            ph:hasSeverity ?severity .
}
WHERE {
    BIND(template("http://example.org/pharma/drug/{drug_id}") AS ?drug)
    BIND(template("http://example.org/pharma/event/{event_id}") AS ?report)
}
```

## 5. Register the Virtual Graph

Create the Stardog database if it does not already exist.

```bash
stardog-admin db create -n pharma
```

From the directory containing both configuration files, register the graph and check its status.

```bash
stardog-admin virtual add -d pharma -n pharma_vg pharma.properties pharma.sms
stardog-admin virtual list
```

Look for `pharma_vg` in the list. Open Stardog Studio and select the `pharma` database.

## 6. Verify the mappings with SPARQL

First, check that the graph exposes four distinct drugs.

```sparql
PREFIX ph: <http://example.org/pharma/>
SELECT (COUNT(DISTINCT ?drug) AS ?drugCount)
WHERE {
    GRAPH <virtual://pharma_vg> {
        ?drug a ph:Drug .
    }
}
```

Next, retrieve diabetes trials and any drug-level reports. The `OPTIONAL` block preserves drugs with no matching reports.

```sparql
PREFIX ph: <http://example.org/pharma/>
SELECT ?drugName ?trial ?phase ?eventName ?severity
WHERE {
    GRAPH <virtual://pharma_vg> {
        ?drug ph:drugName ?drugName ;
              ph:investigatedIn ?trial .
        ?trial ph:studiesDisease ?condition ;
               ph:hasPhase ?phase .
        ?condition ph:diseaseName "Diabetes" .
        OPTIONAL {
            ?drug ph:hasReportedEvent ?report .
            ?report ph:eventName ?eventName ;
                    ph:hasSeverity ?severity .
        }
    }
}
ORDER BY ?trial
```

### Expected results

Trial IRIs are shortened for readability. A dash represents an unbound value.

| Drug | Trial | Phase | Reported event | Severity |
| --- | --- | --- | --- | --- |
| Drug Alpha | CT001 | Phase 3 | Nausea | Mild |
| Drug Gamma | CT003 | Phase 4 | Dizziness | Mild |
| Drug Delta | CT004 | Phase 3 | — | — |

Drug Delta has no report in this dataset. That absence tells us nothing about safety. If one drug has several trials and reports, the join can repeat reports across trials. Use `COUNT(DISTINCT ?report)` when counting reports.

## 7. Check data freshness

In the fictional PostgreSQL database, run and commit the following update as the setup user.

```sql
UPDATE public.clinical_trial SET phase = 'Phase 4' WHERE trial_id = 'CT004';
```

Rerun the diabetes query. With a live connection and no stale cache, Drug Delta should now show Phase 4 without re-registering the graph. Restore the original fixture afterward.

```sql
UPDATE public.clinical_trial SET phase = 'Phase 3' WHERE trial_id = 'CT004';
```

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Registration fails | Verify driver availability, JDBC host, credentials and table permissions. |
| Drug count is zero | Check the selected Stardog database, graph name, namespace and PostgreSQL rows. |
| Drug names appear but trials do not | Compare the drug IRI template across mappings and verify the shared IDs. |
| Queries slow down as data grows | Inspect the query plan and source indexes, especially on foreign keys. |

## Official documentation

- [Stardog Virtual Graphs](https://docs.stardog.com/virtual-graphs/)
- [SMS2 mapping tutorial](https://docs.stardog.com/tutorials/virtual-graph-mappings)
- [Registering a Virtual Graph](https://docs.stardog.com/stardog-admin-cli-reference/virtual/virtual-add)
- [Virtual Graph optimization](https://docs.stardog.com/virtual-graphs/optimization)


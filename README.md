# Trial Atlas | Pharma GraphRAG demo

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

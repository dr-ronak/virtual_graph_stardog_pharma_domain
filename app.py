import streamlit as st
import graphviz
import pandas as pd
from engine import retrieve, short, parse, summary, generate

st.set_page_config(page_title="Trial Atlas",layout="wide")
examples=["Which Phase 3 trials study diabetes?", "What events were reported for Drug Alpha?",
          "Which cancer drugs have severe reports?", "List all trials"]
with st.sidebar:
    st.title("Trial Atlas")
    st.caption("PHARMA  /  GRAPH EXPLORER")
    remote=st.radio("Knowledge graph",["Mock RDF","Stardog · pharma_vg"])!="Mock RDF"
    ai=st.toggle("Generate with local Ollama")
    if ai:
        model=st.text_input("Installed model","llama3.2")
    st.divider()
    st.subheader("Try a question")
    for e in examples:
        if st.button(e,width="stretch"):
            st.session_state.question=e
    st.caption("Fictional data only. For software demonstrations, never clinical decisions.")
st.caption("RESEARCH WORKSPACE    /    GRAPH RETRIEVAL")
st.title("Explore drugs, trials and reports")
try:
    catalog,_=retrieve(remote)
except Exception as exc:
    st.error(f"Could not load graph ({type(exc).__name__}). Check the endpoint, credentials, graph name and 500-row demo limit in README.")
    st.stop()
with st.form("ask"):
    q=st.text_input("Ask about a drug, disease, trial ID, phase, event or severity",key="question",value=examples[0] if "question" not in st.session_state else None)
    st.form_submit_button("Search graph",type="primary")
with st.expander("Available terms and search rules"):
    st.write("Matches known terms exactly, ignoring case. Terms within a field use OR. Different fields use AND. Other words may be ignored. Review applied filters before interpreting results.")
    for k in ["name","disease","phase","event","severity"]:
        st.write(k.title()+" · "+", ".join(sorted({r[k] for r in catalog if k in r})))
filters=parse(q or "",catalog)
if filters is None:
    st.info("Try a listed term or select an example. This search supports record lookup only.")
    st.stop()
st.caption("Applied filters   /   "+("   ·   ".join(k+" = "+", ".join(map(short,v)) for k,v in filters.items()) or "All records"))
try:
    rows,query=retrieve(remote,filters)
except Exception:
    st.error("Retrieval failed. Check source connectivity and mappings.")
    st.stop()
if not rows:
    st.info("No records match this combination of filters.")
    st.code(query,language="sparql")
    st.stop()
for col,key,label in zip(st.columns(3),["drug","trial","report"],["Drugs","Trials","Drug-level reports"]):
    col.metric(label,len({r[key] for r in rows if key in r}),border=True)
with st.container(border=True):
    st.subheader("Matching evidence")
    if ai:
        try:
            with st.spinner("Generating local summary…"):
                st.text(generate(q,rows,model))
            st.caption("Model-generated draft. Verify against the records below.")
        except Exception:
            st.warning("Ollama unavailable. Showing the record summary.")
    for line in summary(rows):
        st.write(line)
    st.caption("Reports are linked to drugs. The graph does not establish which trial reported an event or whether the drug caused it.")
graph,table,sql=st.tabs(["Relationship map","Source records","SPARQL"])
with graph:
    g=graphviz.Digraph(strict=True,graph_attr={"rankdir":"LR","bgcolor":"transparent","nodesep":"0.25"},
        node_attr={"shape":"box","style":"rounded,filled","fontname":"Helvetica","color":"transparent","margin":"0.18,0.12"},
        edge_attr={"color":"#8da4b0","fontcolor":"#526876","fontsize":"10","arrowsize":"0.65"})
    for r in rows[:40]:
        g.node(r["drug"].replace(":","_"),r["name"],fillcolor="#076c63",fontcolor="white")
        g.node(r["trial"].replace(":","_"),short(r["trial"])+" · "+r["phase"],fillcolor="#dcecff")
        g.node("condition_"+r["disease"],r["disease"],fillcolor="#e9e3fc")
        # Use opaque keys because DOT interprets colons in IRIs as port names.
        def link(a,b,label):
            g.edge(a.replace(":","_"),b.replace(":","_"),label=label)
        link(r["drug"],r["trial"]," studied in ")
        link(r["trial"],"condition_"+r["disease"]," studies ")
        if "report" in r:
            g.node(r["report"].replace(":","_"),short(r["report"])+" · "+r["event"]+" ("+r["severity"]+")",fillcolor="#ffebcd")
            link(r["drug"],r["report"]," reported event ")
    if len(rows)>40:
        st.caption("Map limited to the first 40 rows.")
    st.graphviz_chart(g.source,width="stretch")
with table:
    df=pd.DataFrame(rows)
    st.dataframe(df,hide_index=True)
    st.download_button("Download evidence CSV",df.to_csv(index=False),"evidence.csv","text/csv")
with sql:
    st.code(query,language="sparql")

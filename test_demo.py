from engine import *
def check():
    cat,_=retrieve(False)
    def search(q):
        return retrieve(False,parse(q,cat))[0]
    assert len(cat)==8
    rows=search("Which Phase 3 trials study diabetes?")
    assert {r['name'] for r in rows}=={'Drug Alpha','Drug Delta'}
    assert len(summary(rows))==2
    assert not search("Phase 4 cancer")
    assert len(search("Drug Alpha"))==4
    assert len(search("Severe cancer"))==1
    assert parse("unknown",cat) is None
    assert parse("best diabetes drug",cat) is None
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file("app.py").run()
    assert not app.exception and [m.value for m in app.metric]==['2','2','2']
    next(b for b in app.button if b.label=="List all trials").click().run()
    assert not app.exception and [m.value for m in app.metric]==['5','6','5']
    print("Demo checks passed")
if __name__=="__main__":
    check()

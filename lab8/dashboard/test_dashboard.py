import tempfile, os, json
from pathlib import Path
from streamlit.testing.v1 import AppTest
from model import FILES, load


def test():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["REPORT_DIR"] = tmp
        root = Path(tmp)
        exp = root / "experiments"
        exp.mkdir()
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=15)
        app.run()
        assert not app.exception and app.info
        for i, (name, label) in enumerate(FILES):
            data = {"run_id":"sample","by_source":{"terms":34,"news":120,"wiki":3,"video":11},
                    "tasks":[{"stage":"collect","rows_in":168+(i==2),"seconds":3.4411},
                             {"stage":"clean","duplicates":0,"rejected":int(i==2),"seconds":0.0182},
                             {"stage":"enrich","seconds":2.1024},
                             {"stage":"load","db_total":168,"seconds":0.0263}],
                    "top_terms":[["завод",5]],"seconds":0.0274,"rows_out":168}
            if i in (3,4):
                data = {"alert":"сбой"}
            (exp/(name+".json")).write_text(json.dumps(data))
        (root/"daily_report.json").write_text(json.dumps(data))
        app.run()
        assert not app.exception and len(app.error)==2
        assert app.metric[-1].value=="5.6154"
        app.selectbox[0].select("Карантин").run()
        assert [m.value for m in app.metric[:3]]==["169","168","1"]
        (root/"daily_report.json").write_text("{")
        assert load(root)[3]
        print("OK")


if __name__ == "__main__":
    test()

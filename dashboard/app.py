"""Tableau de bord P02 : detection de fraude PaySim (Hadoop + Kafka, architecture Lambda).

LECTURE SEULE : ce programme ne modifie ni les bases SQLite, ni les modeles, ni les
resultats. Il ne relance ni le test, ni le batch, ni le rejeu.

<<<<<<< HEAD
Lancer depuis le dossier fraud-detection-lambda :
=======
Lancer depuis le dossier p02 :
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e
    .venv\\Scripts\\python.exe -m streamlit run dashboard\\app.py

Couleurs : bleu nuit et cyan, comme la presentation. Pour les ajuster, change les
valeurs dans PALETTE juste en dessous (et celles de .streamlit\\config.toml).
"""
import json
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
SERVING = ROOT / "serving"
LOGS = ROOT / "logs"

PALETTE = {
    "bg": "#0B1D38",        # fond de la page
    "panel": "#112A4E",     # cartes et tableaux
    "sidebar": "#081529",   # barre laterale
    "line": "#1F4170",      # filets
    "cyan": "#2FC8DB",      # couleur d'accent de la presentation
    "cyan_text": "#6FE3F0", # texte en cyan
    "text": "#FFFFFF",
    "muted": "#9FB3CC",
    "alert": "#FF6B81",     # fraudes et fausses alertes
    "alert_text": "#FF9AA8",
    "light": "#7FA6D6",     # 2e serie des graphiques
}
CYAN = PALETTE["cyan"]
ALERT = PALETTE["alert"]
LIGHT = PALETTE["light"]

MODEL_LABELS = {
    "random_forest (alerte du service)": "Forêt aléatoire",
    "logreg": "Régression logistique",
    "rule": "Règle",
}

<<<<<<< HEAD
st.set_page_config(page_title="Détection de fraude", layout="wide")
=======
st.set_page_config(page_title="P02 - Détection de fraude", layout="wide")
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Public+Sans:wght@400;500;600&display=swap');

.stApp { background: __bg__; }
.stApp, .stApp p, .stApp li, .stApp label { font-family: 'Public Sans', system-ui, sans-serif; }
.stApp h1, .stApp h2, .stApp h3 {
  font-family: 'Montserrat', 'Public Sans', sans-serif;
  color: __text__; letter-spacing: -0.005em;
}
.block-container { padding-top: 2.2rem; max-width: 1200px; }
header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }

[data-testid="stSidebar"] { background: __sidebar__; border-right: 1px solid __line__; }
[data-testid="stSidebar"] * { color: __text__; }
.brand {
  font-family: 'Montserrat', sans-serif; font-size: 1.35rem; font-weight: 800;
  line-height: 1.15; margin-bottom: 1.2rem; text-transform: uppercase; letter-spacing: .02em;
}
.brand small {
  display: block; margin-top: .5rem; font-family: 'Public Sans', sans-serif;
  font-size: .78rem; font-weight: 400; text-transform: none; letter-spacing: 0;
  color: __cyan_text__; opacity: .9;
}

.hero { border-bottom: 2px solid __cyan__; padding-bottom: .9rem; margin-bottom: 1.6rem; }
.hero h1 { margin: 0; padding: 0; font-size: 2rem; line-height: 1.15;
           text-transform: uppercase; font-weight: 800; letter-spacing: .01em; }
.hero p { margin: .5rem 0 0 0; color: __muted__; max-width: 72ch; }

[data-testid="stMetric"] {
  background: __panel__; border: 1px solid __line__; border-left: 4px solid __cyan__;
  border-radius: 4px; padding: .85rem 1rem;
}
[data-testid="stMetricLabel"] p { color: __muted__; font-size: .85rem; }
[data-testid="stMetricValue"] { color: __text__; font-family: 'Montserrat', sans-serif; font-weight: 700; }

.pill { display: inline-block; padding: .25rem .85rem; border-radius: 99px;
        font-size: .85rem; font-weight: 600; margin-bottom: .4rem; }
.pill.ok { background: rgba(47,200,219,.16); color: __cyan_text__; }
.pill.bad { background: rgba(255,107,129,.16); color: __alert_text__; }

.cm { display: grid; grid-template-columns: 130px 1fr 1fr; gap: 6px;
      max-width: 640px; margin: .4rem 0 1rem 0; }
.cm-h { font-size: .8rem; color: __muted__; display: flex; align-items: center; font-weight: 600; }
.cm-c { padding: .85rem 1rem; border-radius: 4px; font-family: 'Montserrat', sans-serif;
        font-size: 1.6rem; font-weight: 700; }
.cm-c span { display: block; font-family: 'Public Sans', sans-serif;
             font-size: .78rem; font-weight: 500; }
.cm-c.ok { background: rgba(47,200,219,.12); color: __cyan_text__; }
.cm-c.hit { background: __cyan__; color: __bg__; }
.cm-c.bad { background: rgba(255,107,129,.14); color: __alert_text__; }
</style>
"""
for _k, _v in PALETTE.items():
    CSS = CSS.replace(f"__{_k}__", _v)
st.markdown(CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Acces aux donnees (toujours en lecture seule)
# ----------------------------------------------------------------------------
def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except Exception:
        return None


def connect_ro(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


@st.cache_data(show_spinner=False)
def sql(db, query):
    con = connect_ro(db)
    try:
        return pd.read_sql_query(query, con)
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def load_csv(path):
    return pd.read_csv(path)


# ----------------------------------------------------------------------------
# Petits composants d'affichage
# ----------------------------------------------------------------------------
def fmt(n):
    try:
        return f"{int(n):,}".replace(",", " ")
    except Exception:
        return str(n)


def hero(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def pill(text, ok=True):
    cls = "pill ok" if ok else "pill bad"
    st.markdown(f'<span class="{cls}">{text}</span>', unsafe_allow_html=True)


def confusion_html(tn, fp, fn, tp):
    return f"""
<div class="cm">
  <div class="cm-h"></div><div class="cm-h">Prédit normale</div><div class="cm-h">Prédit alerte</div>
  <div class="cm-h">Réel normale</div>
  <div class="cm-c ok">{fmt(tn)}<span>vraies normales</span></div>
  <div class="cm-c bad">{fmt(fp)}<span>fausses alertes</span></div>
  <div class="cm-h">Réel fraude</div>
  <div class="cm-c bad">{fmt(fn)}<span>fraudes manquées</span></div>
  <div class="cm-c hit">{fmt(tp)}<span>fraudes détectées</span></div>
</div>
"""


def missing(path):
    st.warning(f"Fichier introuvable : {path}. Lance d'abord l'étape qui le produit.")


def models_table(report):
    rows = []
    for key, m in report.get("metrics_stream", {}).items():
        rows.append({
            "Modèle": MODEL_LABELS.get(key, key),
            "Précision": m.get("precision"),
            "Rappel": m.get("recall"),
            "F1": m.get("f1"),
            "PR-AUC": m.get("pr_auc"),
            "Alertes": m.get("alerts"),
            "TP": m.get("tp"),
            "FP": m.get("fp"),
            "FN": m.get("fn"),
            "TN": m.get("tn"),
        })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
def page_test():
    hero(
        "Résultats sur le test",
        "Steps 601 à 743, 103 573 événements dont 1 600 fraudes. "
        "Modèle figé, test évalué une seule fois, seuils choisis sur la validation.",
    )
    rep = read_json(RESULTS / "stream_report_full.json")
    if not rep:
        missing(RESULTS / "stream_report_full.json")
        return

    df = models_table(rep)
    rf = rep.get("metrics_stream", {}).get("random_forest (alerte du service)", {})
    if rf:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Précision (forêt aléatoire)", rf.get("precision"))
        c2.metric("Rappel", rf.get("recall"))
        c3.metric("F1", rf.get("f1"))
        c4.metric("Alertes", fmt(rf.get("alerts")))
        st.write(
            f"La forêt aléatoire déclenche {fmt(rf.get('alerts'))} alertes : {fmt(rf.get('tp'))} sont de vraies "
            f"fraudes et {fmt(rf.get('fp'))} sont de fausses alertes. {fmt(rf.get('fn'))} fraudes ne sont pas détectées."
        )

    st.subheader("Les trois détecteurs")
<<<<<<< HEAD
    st.dataframe(df, hide_index=True, width='stretch')
=======
    st.dataframe(df, hide_index=True, use_container_width=True)
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e

    left, right = st.columns(2)
    with left:
        st.subheader("F1 par modèle")
        st.bar_chart(df.set_index("Modèle")[["F1"]], color=CYAN)
    with right:
        st.subheader("Précision et rappel")
        st.bar_chart(df.set_index("Modèle")[["Précision", "Rappel"]], color=[CYAN, LIGHT])

    st.subheader("Matrice de confusion")
    choice = st.selectbox("Modèle", df["Modèle"].tolist())
    row = df[df["Modèle"] == choice].iloc[0]
    st.markdown(confusion_html(row["TN"], row["FP"], row["FN"], row["TP"]), unsafe_allow_html=True)

    md = read_text(RESULTS / "test_metrics_v1.md")
    if md:
        st.subheader("Rapport d'évaluation du test")
        st.markdown(md)

    pr = RESULTS / "pr_curve_test_v1.png"
    if pr.exists():
        st.subheader("Courbe précision-rappel")
        st.image(str(pr))

    with st.expander("Métriques sur la validation (où les seuils sont choisis)"):
        val = read_json(RESULTS / "val_metrics_v1.json")
        if val is None:
            missing(RESULTS / "val_metrics_v1.json")
        else:
            st.json(val)


def page_stream():
    hero(
        "Rejeu Kafka",
        "Le test est rejoué événement par événement dans Kafka, puis noté par le modèle figé.",
    )
    run = st.radio("Run", ["full", "demo"], horizontal=True,
                   format_func=lambda r: "Complet (103 573 événements)" if r == "full" else "Démo (3 000 événements)")
    rep = read_json(RESULTS / f"stream_report_{run}.json")
    if not rep:
        missing(RESULTS / f"stream_report_{run}.json")
        return

    meta = rep.get("run_meta", {})
    cons = rep.get("consistency_vs_offline", {})
    lat = rep.get("latency_ms", {})
    cov = rep.get("coverage", {})

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Événements notés", fmt(rep.get("events_scored")))
    c2.metric("Identifiants distincts", fmt(rep.get("distinct_event_ids")))
    c3.metric("Alertes (flux)", fmt(cons.get("alerts_stream")))
    c4.metric("Alertes (hors ligne)", fmt(cons.get("alerts_offline")))

    st.subheader("Cohérence entre le flux et l'évaluation hors ligne")
    ok = bool(cons.get("same_alert_decision"))
    pill("Mêmes décisions d'alerte" if ok else "Décisions d'alerte différentes", ok)
    st.write(f"Écart maximal sur le score : {cons.get('max_abs_diff_rf_score')}.")

    st.subheader("Latence du rejeu")
    l1, l2, l3 = st.columns(3)
    l1.metric("Médiane (ms)", lat.get("median"))
    l2.metric("p95 (ms)", lat.get("p95"))
    l3.metric("Maximum (ms)", lat.get("max"))
    if lat.get("note"):
        st.caption(lat["note"])

    st.subheader("Dernier passage du consommateur")
<<<<<<< HEAD
    st.dataframe(pd.DataFrame([meta]).T.rename(columns={0: "valeur"}), width='stretch')
=======
    st.dataframe(pd.DataFrame([meta]).T.rename(columns={0: "valeur"}), use_container_width=True)
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e
    if run == "demo":
        st.info(
            "Le test des doublons (T06) a relancé le consommateur sur le même topic : "
            "'duplicates' vaut le nombre de messages republiés et 'scored' vaut 0. "
            "Le nombre d'identifiants distincts reste à 3 000, donc aucun doublon n'a été écrit."
        )

    st.subheader("Couverture")
    st.write(
        f"Événements sans profil de compte : {cov.get('share_without_account_profile', 0) * 100:.2f} %. "
        f"Steps notés : {cov.get('min_step_scored')} à {cov.get('max_step_scored')}. "
        f"Version de la vue batch : {', '.join(map(str, cov.get('view_versions', [])))}."
    )

    producer = read_json(SERVING / f"replay_{run}.json")
    if producer:
        with st.expander("Côté producteur"):
            st.json(producer)


def page_alerts():
    hero("Alertes", "Les transactions signalées par la forêt aléatoire, avec des filtres.")
    run = st.radio("Run", ["full", "demo"], horizontal=True,
                   format_func=lambda r: "Complet" if r == "full" else "Démo")
    path = RESULTS / f"alerts_{run}.csv"
    if not path.exists():
        missing(path)
        return

    df = load_csv(str(path))
    st.write(f"{fmt(len(df))} alertes dans ce fichier.")

    cols = {c.lower(): c for c in df.columns}
    mask = pd.Series(True, index=df.index)

    f1, f2, f3 = st.columns(3)
    if "type" in cols:
        types = sorted(df[cols["type"]].dropna().unique().tolist())
        chosen = f1.multiselect("Type de transaction", types, default=types)
        mask &= df[cols["type"]].isin(chosen)
    if "step" in cols:
        lo, hi = int(df[cols["step"]].min()), int(df[cols["step"]].max())
        if lo < hi:
            rng = f2.slider("Step", lo, hi, (lo, hi))
            mask &= df[cols["step"]].between(rng[0], rng[1])
    score_col = cols.get("rf_score") or next((cols[k] for k in cols if "score" in k), None)
    if score_col is not None:
        smin, smax = float(df[score_col].min()), float(df[score_col].max())
        if smin < smax:
            thr = f3.slider("Score minimum", smin, smax, smin)
            mask &= df[score_col] >= thr

    out = df[mask]
    if score_col is not None:
        out = out.sort_values(score_col, ascending=False)
    if "isfraud" in cols:
        n_true = int(out[cols["isfraud"]].sum())
        st.write(f"Sélection : {fmt(len(out))} alertes, dont {fmt(n_true)} vraies fraudes.")
    else:
        st.write(f"Sélection : {fmt(len(out))} alertes.")
<<<<<<< HEAD
    st.dataframe(out.head(1000), hide_index=True, width='stretch')
=======
    st.dataframe(out.head(1000), hide_index=True, use_container_width=True)
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e
    st.caption("Les 1 000 premières lignes sont affichées, triées par score décroissant.")


def page_scores():
    hero("Scores du service", "Ce que le consommateur a écrit dans sa base SQLite pendant le rejeu.")
    run = st.radio("Run", ["full", "demo"], horizontal=True,
                   format_func=lambda r: "Complet" if r == "full" else "Démo")
    db = SERVING / f"service_{run}.sqlite"
    if not db.exists():
        missing(db)
        return

    tables = sql(str(db), "select name from sqlite_master where type='table'")["name"].tolist()
    st.write("Tables : " + ", ".join(tables))

    if "scored" in tables:
        scored = sql(str(db), "select * from scored")
        st.write(f"{fmt(len(scored))} événements notés.")
        if {"rf_score", "isFraud"}.issubset(scored.columns):
            thr = read_json(ROOT / "models" / "thresholds_v1.json") or {}
            seuil = thr.get("random_forest")
            if seuil is not None:
                st.write(f"Seuil d'alerte de la forêt aléatoire (choisi sur la validation) : {seuil:.4f}")
            labels = [f"{i / 20:.2f}" for i in range(20)]
            bins = pd.cut(scored["rf_score"], bins=[i / 20 for i in range(21)],
                          labels=labels, include_lowest=True)
            a, b = st.columns(2)
            with a:
                st.subheader("Score des fraudes")
                h = bins[scored["isFraud"] == 1].value_counts().reindex(labels, fill_value=0)
                st.bar_chart(h, color=ALERT)
            with b:
                st.subheader("Score des transactions normales")
                h = bins[scored["isFraud"] == 0].value_counts().reindex(labels, fill_value=0)
                st.bar_chart(h, color=CYAN)
            st.caption("L'axe horizontal donne la borne basse de chaque tranche de score (0 à 1).")
        st.subheader("Aperçu")
<<<<<<< HEAD
        st.dataframe(scored.head(200), hide_index=True, width='stretch')
=======
        st.dataframe(scored.head(200), hide_index=True, use_container_width=True)
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e

    if "dead_letter" in tables:
        st.subheader("Messages rejetés (dead_letter)")
        dl = sql(str(db), "select * from dead_letter limit 200")
        if dl.empty:
            pill("Aucun message rejeté", True)
        else:
<<<<<<< HEAD
            st.dataframe(dl, hide_index=True, width='stretch')
=======
            st.dataframe(dl, hide_index=True, use_container_width=True)
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e


def page_batch():
    hero("Couche batch", "Deux jobs Hadoop MapReduce calculent les profils à partir du train (steps 1 à 500).")
    timings = LOGS / "timings.csv"
    if timings.exists():
        t = pd.read_csv(timings, header=None, names=["Job", "Secondes"])
        st.subheader("Durée des jobs")
        st.bar_chart(t.set_index("Job"), color=CYAN)
        st.write(f"Durée totale : {t['Secondes'].sum():.1f} s.")
        st.dataframe(t, hide_index=True)
    else:
        missing(timings)

    db = SERVING / "batch_view_v1.sqlite"
    st.subheader("Vue batch SQLite (v1, as_of = 500)")
    if not db.exists():
        missing(db)
        return
    tables = sql(str(db), "select name from sqlite_master where type='table'")["name"].tolist()
    for name in tables:
        n = int(sql(str(db), f'select count(*) as n from "{name}"')["n"][0])
        with st.expander(f"{name} ({fmt(n)} lignes)", expanded=(n <= 50)):
            st.dataframe(sql(str(db), f'select * from "{name}" limit 50'),
<<<<<<< HEAD
                         hide_index=True, width='stretch')
=======
                         hide_index=True, use_container_width=True)
>>>>>>> 5e527294aab9fb37b2103b8747b9e2001754a45e


PAGES = {
    "Résultats du test": page_test,
    "Rejeu Kafka": page_stream,
    "Alertes": page_alerts,
    "Scores du service": page_scores,
    "Couche batch": page_batch,
}

st.sidebar.markdown(
    '<div class="brand">Fraude PaySim<small>Hadoop, Kafka et modèle figé</small></div>',
    unsafe_allow_html=True,
)
choice = st.sidebar.radio("Navigation", list(PAGES), label_visibility="collapsed")
st.sidebar.caption("Lecture seule : aucune donnée n'est modifiée.")
PAGES[choice]()
"""Interface des agents du service client : connexion, classification, import CSV, modèle.

streamlit run ui/app.py        (API_URL indique l'adresse de l'API, http://localhost:8000 par défaut)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from ui.api_client import ApiClient, ApiError, is_valid_text  # noqa: E402
from ui.batch import classify_frame, read_csv, text_columns  # noqa: E402

PAGES = ("Classer une réclamation", "Import CSV", "Modèle")
MAX_CSV_ROWS = 5000


def client() -> ApiClient:
    return ApiClient()


def show_error(error: ApiError) -> None:
    """Affiche l'erreur ; un 401 ferme la session pour forcer une nouvelle connexion."""
    if error.status == 401 and st.session_state.get("token"):
        logout(message=error.message)
        st.rerun()
    st.error(error.message)


def logout(message: str | None = None) -> None:
    for key in ("token", "username", "role", "classes", "last_prediction"):
        st.session_state.pop(key, None)
    if message:
        st.session_state["flash"] = message


def login_page() -> None:
    st.title("Classification des réclamations clients")
    st.write("Connectez-vous pour classer des réclamations.")
    if flash := st.session_state.pop("flash", None):
        st.warning(flash)
    with st.form("login"):
        username = st.text_input("Identifiant")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter")
    if submitted:
        if not username or not password:
            st.error("Saisissez votre identifiant et votre mot de passe.")
            return
        try:
            result = client().login(username, password)
        except ApiError as error:
            st.error(error.message)
            return
        st.session_state.update(token=result["access_token"], username=username, role=result["role"])
        st.rerun()


def class_options() -> dict[str, str]:
    """Classes connues du modèle servi (libellé français -> identifiant), mises en cache dans la session."""
    if "classes" not in st.session_state:
        info = client().model_info(st.session_state["token"])
        st.session_state["classes"] = {c["label_fr"]: c["label"] for c in info["classes"]}
    return st.session_state["classes"]


def render_prediction(result: dict) -> None:
    st.success(f"Classe prédite : **{result['label_fr']}**")
    col1, col2 = st.columns(2)
    col1.metric("Confiance", f"{result['confidence']:.0%}")
    col2.metric("Version du modèle", result.get("model_version", "-"))
    chart = pd.DataFrame(
        {"Probabilité": [c["probability"] for c in result["top3"]]},
        index=[c["label_fr"] for c in result["top3"]],
    )
    st.caption("Les 3 classes les plus probables")
    st.bar_chart(chart, horizontal=True)


def classify_page() -> None:
    st.header("Classer une réclamation")
    text = st.text_area("Texte de la réclamation (en anglais)", height=200, max_chars=5000, key="complaint_text")
    if st.button("Classer", type="primary"):
        if not is_valid_text(text):
            st.error("Le texte doit contenir entre 10 et 5 000 caractères.")
        else:
            try:
                with st.spinner("Classification en cours..."):
                    result = client().predict(st.session_state["token"], text)
                st.session_state["last_prediction"] = {**result, "text": text}
            except ApiError as error:
                show_error(error)
    result = st.session_state.get("last_prediction")
    if result:
        render_prediction(result)
        feedback_form(result)


def feedback_form(result: dict) -> None:
    with st.expander("La classe proposée est incorrecte ?"):
        try:
            options = class_options()
        except ApiError as error:
            show_error(error)
            return
        choices = [label for label, value in options.items() if value != result["label"]]
        correct = st.selectbox("Bonne classe", choices, key="correct_label")
        if st.button("Signaler une mauvaise classe"):
            try:
                client().feedback(
                    st.session_state["token"],
                    result["text"],
                    result["label"],
                    options[correct],
                    result.get("model_version"),
                )
                st.success("Merci : la correction est enregistrée pour le prochain entraînement.")
            except ApiError as error:
                show_error(error)


def csv_page() -> None:
    st.header("Import CSV")
    st.write(f"Classez un fichier de réclamations (au plus {MAX_CSV_ROWS} lignes), puis exportez le résultat.")
    uploaded = st.file_uploader("Fichier CSV", type=["csv"])
    if uploaded is None:
        return
    try:
        df = read_csv(uploaded.getvalue())
    except (ValueError, pd.errors.ParserError) as exc:
        st.error(f"Fichier illisible : {exc}")
        return
    if df.empty:
        st.warning("Le fichier ne contient aucune ligne.")
        return
    if len(df) > MAX_CSV_ROWS:
        st.warning(f"Seules les {MAX_CSV_ROWS} premières lignes seront classées.")
        df = df.head(MAX_CSV_ROWS)
    column = st.selectbox("Colonne contenant le texte", text_columns(df))
    st.dataframe(df.head(5), width="stretch")
    if st.button("Classer le fichier", type="primary"):
        progress = st.progress(0.0)
        try:
            st.session_state["csv_result"] = classify_frame(
                df, column, st.session_state["token"], client(), on_progress=progress.progress
            )
        except ApiError as error:
            show_error(error)
            return
    result = st.session_state.get("csv_result")
    if result is not None:
        st.subheader("Résultats")
        st.dataframe(result, width="stretch")
        st.bar_chart(result["classe_fr"].value_counts())
        st.download_button(
            "Exporter en CSV",
            result.to_csv(index=False).encode("utf-8"),
            file_name="reclamations_classees.csv",
            mime="text/csv",
        )


def model_page() -> None:
    st.header("Modèle servi")
    try:
        info = client().model_info(st.session_state["token"])
    except ApiError as error:
        show_error(error)
        return
    col1, col2, col3 = st.columns(3)
    col1.metric("Version", info["version"])
    col2.metric("Source", info["source"])
    col3.metric("Entraîné le", (info.get("trained_at") or "-")[:10])
    metrics = info.get("metrics") or {}
    if metrics:
        st.subheader("Métriques")
        st.dataframe(pd.DataFrame({"valeur": metrics}).round(4), width="stretch")
    st.subheader("Classes")
    st.dataframe(
        pd.DataFrame(info["classes"]).rename(columns={"label": "identifiant", "label_fr": "libellé"}), hide_index=True
    )


def main() -> None:
    st.set_page_config(page_title="Réclamations clients", page_icon="📨", layout="wide")
    if not st.session_state.get("token"):
        login_page()
        return
    with st.sidebar:
        st.write(f"Connecté : **{st.session_state['username']}** ({st.session_state['role']})")
        page = st.radio("Navigation", PAGES, key="page")
        if st.button("Se déconnecter"):
            logout()
            st.rerun()
    {"Classer une réclamation": classify_page, "Import CSV": csv_page, "Modèle": model_page}[page]()


main()

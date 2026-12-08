import streamlit as st
import requests

BACKEND = "http://backend:8000"

st.sidebar.title("Nawigacja")
widok = st.sidebar.radio("Wybierz widok:", ["Quiz", "Baza pytań"])

# ==================== EKRAN 1: QUIZ ====================
if widok == "Quiz":
    st.title("Quiz")

    if "kategoria" not in st.session_state:
        st.subheader("Wybierz kategorię:")
        categories = requests.get(f"{BACKEND}/categories").json()
        for cat in categories:
            if st.button(cat["name"], key=f"cat_{cat['id']}"):
                st.session_state.kategoria = cat["id"]
                st.session_state.pytania = requests.get(f"{BACKEND}/questions/{cat['id']}").json()
                st.session_state.indeks = 0
                st.rerun()
        st.stop()

    if "pytania" not in st.session_state or "indeks" not in st.session_state:
        st.session_state.pytania = requests.get(f"{BACKEND}/questions/{st.session_state.kategoria}").json()
        st.session_state.indeks = 0

    if not st.session_state.pytania or st.session_state.indeks >= len(st.session_state.pytania):
        st.success("Odpowiedziałeś na wszystkie pytania z tej kategorii!")
        if st.button("Wybierz inną kategorię"):
            del st.session_state["kategoria"]
            if "pytania" in st.session_state:
                del st.session_state["pytania"]
            if "indeks" in st.session_state:
                del st.session_state["indeks"]
            st.rerun()
        st.stop()

    data = st.session_state.pytania[st.session_state.indeks]
    wybor = st.radio(data["question"], data["options"], key=f"q_{data['id']}")

    if st.button("Sprawdź"):
        res = requests.get(f"{BACKEND}/check/{data['id']}/{wybor}").json()
        if res.get("correct"):
            st.success("Dobrze!")
        else:
            st.error("Źle!")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Następne pytanie"):
            st.session_state.indeks += 1
            st.rerun()
    with col2:
        if st.button("Zmień kategorię"):
            del st.session_state["kategoria"]
            if "pytania" in st.session_state:
                del st.session_state["pytania"]
            if "indeks" in st.session_state:
                del st.session_state["indeks"]
            st.rerun()

# ==================== EKRAN 2: BAZA PYTAŃ ====================
elif widok == "Baza pytań":
    st.title("Baza pytań")
    
    kategorie = requests.get(f"{BACKEND}/categories").json()
    
    nazwy = []
    for k in kategorie:
        nazwy.append(k["name"])
        
    wybrana = st.selectbox("Wybierz kategorię:", nazwy)
    
    kat_id = 1
    for k in kategorie:
        if k["name"] == wybrana:
            kat_id = k["id"]
            
    pytania = requests.get(f"{BACKEND}/questions/{kat_id}").json()
    
    st.write(f"Liczba pytań w kategorii {wybrana}: {len(pytania)}")
    
    def pokaz_historie(question_id):
        historia = requests.get(f"{BACKEND}/questions/{question_id}/history").json()
        if not historia:
            st.write("Brak historii zmian")
        else:
            for h in historia:
                st.write(f"{h['changed_at']} | {h['action']} | {h['changed_by']}")

    nr = 1
    for p in pytania:
        st.write(f"{nr}. {p['question']}")
        st.write(f"Odpowiedzi: {', '.join(p['options'])}")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Historia zmian", key=f"hist_{p['id']}"):
                pokaz_historie(p["id"])
        with col2:
            if st.button("Usuń (archiwum)", key=f"del_{p['id']}"):
                requests.delete(f"{BACKEND}/questions/{p['id']}")
                st.rerun()
        nr += 1

    st.subheader("Archiwum")
    archiwum = requests.get(f"{BACKEND}/archive").json()
    if not archiwum:
        st.write("Brak zarchiwizowanych pytań")
    else:
        for a in archiwum:
            st.write(f"- {a['question']}")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Historia zmian", key=f"hist_arch_{a['id']}"):
                    pokaz_historie(a["id"])
            with col2:
                if st.button("Przywróć", key=f"restore_{a['id']}"):
                    requests.post(f"{BACKEND}/questions/{a['id']}/restore")
                    st.rerun()

    st.subheader("Alerty")
    resp_alerts = requests.get(f"{BACKEND}/alerts")
    alerts = resp_alerts.json() if resp_alerts.status_code == 200 else []
    if not alerts:
        st.write("Brak alertów")
    else:
        for al in alerts:
            st.warning(f"{al['created_at']} — {al['message']}")


# wykorzystano si do wygenerowania części kodu

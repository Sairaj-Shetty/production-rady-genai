import os
import requests
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
st.set_page_config(page_title="Rady Support", page_icon="🛠️", layout="wide")
st.title("Technical Support")
if "token" not in st.session_state:
    st.session_state.token = ""
if not st.session_state.token:
    tab1, tab2 = st.tabs(["Sign in", "Create account"])
    with tab1:
        with st.form("login"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            go = st.form_submit_button("Sign in")
        if go:
            r = requests.post(
                API + "/auth/login",
                json={"email": email, "password": password},
                timeout=10,
            )
            if r.ok:
                st.session_state.token = r.json()["access_token"]
                st.session_state.user = r.json()["user"]
                st.rerun()
            st.error(r.text)
    with tab2:
        with st.form("register"):
            name = st.text_input("Name")
            email = st.text_input("Email", key="reg_email")
            password = st.text_input(
                "Password (10+ characters)", type="password", key="reg_pw"
            )
            go = st.form_submit_button("Create account")
        if go:
            r = requests.post(
                API + "/auth/register",
                json={"name": name, "email": email, "password": password},
                timeout=10,
            )
            st.success("Account created. Sign in to continue.") if r.ok else st.error(
                r.text
            )
    st.stop()
headers = {"Authorization": "Bearer " + st.session_state.token}
with st.sidebar:
    st.write(
        f"Signed in: {st.session_state.user['name']} ({st.session_state.user['role']})"
    )
    page = st.radio(
        "Navigate",
        ["Dashboard", "Create ticket", "My tickets", "AI assistant", "Knowledge base"]
        + (["Admin tickets"] if st.session_state.user["role"] == "admin" else []),
    )
    if st.button("Sign out"):
        st.session_state.token = ""
        st.rerun()


def api(method, path, **kwargs):
    r = requests.request(method, API + path, headers=headers, timeout=30, **kwargs)
    if not r.ok:
        st.error(r.text)
        return None
    return r.json() if r.content else {}


if page in ["Dashboard", "My tickets", "Admin tickets"]:
    st.header(page)
    q = st.text_input("Search tickets")
    result = api("GET", "/tickets", params={"search": q} if q else {})
    if result:
        st.caption(f"{result['total']} ticket(s)")
        for t in result["items"]:
            with st.expander(
                f"{t['public_id']} · {t['title']} · {t['status']} · {t['priority']}"
            ):
                st.write(t["description"])
                st.write(f"Category: {t['category']} | Owner ID: {t['owner_id']}")
                if page == "Admin tickets":
                    status = st.selectbox(
                        "Status",
                        ["open", "in_progress", "waiting", "resolved", "closed"],
                        index=[
                            "open",
                            "in_progress",
                            "waiting",
                            "resolved",
                            "closed",
                        ].index(t["status"]),
                        key=f"status{t['id']}",
                    )
                    if st.button("Update", key=f"update{t['id']}"):
                        api("PATCH", f"/tickets/{t['id']}", json={"status": status})
                        st.rerun()
elif page == "Create ticket":
    st.header("Create a support ticket")
    with st.form("ticket"):
        title = st.text_input("Title")
        description = st.text_area("Describe the problem")
        category = st.selectbox(
            "Category",
            [
                "other",
                "software",
                "infrastructure",
                "database",
                "network",
                "security",
                "devops",
            ],
        )
        priority = st.selectbox("Priority", ["low", "medium", "high", "critical"])
        go = st.form_submit_button("Submit ticket")
    if go:
        r = api(
            "POST",
            "/tickets",
            json={
                "title": title,
                "description": description,
                "category": category,
                "priority": priority,
            },
        )
        if r:
            st.success(f"Ticket {r['public_id']} created")
elif page == "AI assistant":
    st.header("AI support assistant")
    st.caption(
        "Suggestions are informational; they do not change ticket status. Add OPENAI_API_KEY to enable generated answers."
    )
    with st.form("ask"):
        question = st.text_area("What are you troubleshooting?")
        go = st.form_submit_button("Get guidance")
    if go and question:
        result = api("POST", "/assistant", json={"question": question})
        if result:
            st.write(result["answer"])
            st.caption("Mode: " + result["mode"])
            for d in result["sources"]:
                st.markdown(f"- [{d['title']}]({d['url']}) — {d['source']}")
elif page == "Knowledge base":
    st.header("Official documentation search")
    q = st.text_input("Search docs")
    if q:
        result = api("GET", "/knowledge/search", params={"q": q})
        if result:
            for d in result["results"]:
                st.markdown(
                    f"### [{d['title']}]({d['url']})\n{d['content']}\n\n*{d['source']}*"
                )

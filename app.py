from typing import List

import streamlit as st
from openai import OpenAI

st.set_page_config(page_title="LiteLLM Proxy Chat", page_icon="💬", layout="wide")

# ---- Sidebar: connection + settings ----
st.sidebar.header("Connection")
base_url = st.sidebar.text_input(
    "LiteLLM Proxy Base URL",
    value="http://localhost:4000",
    help="Your litellm proxy URL, e.g., http://0.0.0.0:4000",
)
api_key = st.sidebar.text_input(
    "API Key (any string for LiteLLM)",
    value="anything",
    type="password",
)


# Initialize OpenAI client for LiteLLM proxy
def get_client() -> OpenAI:
    return OpenAI(api_key=api_key, base_url=base_url)


client = get_client()

# ---- Model discovery / selection ----
st.sidebar.header("Model")
if "models" not in st.session_state:
    st.session_state.models = []


def refresh_models():
    try:
        models = client.models.list()
        # models.data is a list of objects with .id
        st.session_state.models = sorted([m.id for m in models.data])
        st.toast(f"Found {len(st.session_state.models)} models from proxy.", icon="✅")
    except Exception as e:
        st.session_state.models = []
        st.sidebar.error(f"Failed to fetch models: {e}")


col1, col2 = st.sidebar.columns([1, 1])
with col1:
    if st.button("🔄 Refresh models"):
        refresh_models()
with col2:
    if st.button("🧹 Clear selection"):
        # Reset checkbox state
        for m in st.session_state.get("models", []):
            st.session_state.pop(f"cb_{m}", None)

if not st.session_state.models:
    # Fallback list if discovery fails or before refresh
    st.info(
        "No models loaded yet. Click **Refresh models** or use fallback list below."
    )
    fallback = ["gpt-3.5-turbo", "gpt-4o-mini", "claude-3-5-sonnet-latest"]
    st.session_state.models = fallback

# Render checkboxes and ensure exactly one selection
st.sidebar.caption("Select exactly **one** model to chat with:")
selected_models: List[str] = []
for m in st.session_state.models:
    if st.sidebar.checkbox(m, key=f"cb_{m}"):
        selected_models.append(m)

# ---- Chat parameters ----
st.sidebar.header("Parameters")
temperature = st.sidebar.slider("Temperature", 0.0, 2.0, 0.7, 0.1)
system_prompt = st.sidebar.text_area(
    "System Prompt (optional)",
    value="You are a helpful assistant.",
    help="Sent as the system message at the start of each request.",
)

# ---- Chat UI ----
st.title("💬 LiteLLM Proxy Chat (Streamlit)")
st.caption("Connects with `openai` Python client via LiteLLM proxy.")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Chat input
user_input = st.chat_input("Type your message…")


def run_chat(model_id: str, user_text: str):
    # Build message list for this single request (stateless per request).
    # If you want true multi-turn per model, you can include the history here.
    messages = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(
        [
            # You can uncomment to include whole history:
            # *[{"role": m["role"], "content": m["content"]} for m in st.session_state.messages],
            {"role": "user", "content": user_text},
        ]
    )

    try:
        resp = client.chat.completions.create(
            model=model_id,
            messages=messages,
            temperature=temperature,
        )
        return resp.choices[0].message.content
    except Exception as e:
        return f"⚠️ Error: {e}"


# Handle a new user message
if user_input is not None:
    if len(selected_models) == 0:
        st.error("Please select **one** model with the checkboxes.")
    elif len(selected_models) > 1:
        st.error("Please select **only one** model.")
    else:
        model_id = selected_models[0]

        # Show user message
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # Get assistant reply
        with st.chat_message("assistant"):
            with st.spinner(f"Asking **{model_id}**…"):
                reply = run_chat(model_id, user_input)
                st.markdown(reply)

        st.session_state.messages.append({"role": "assistant", "content": reply})

# ---- Footer tips ----
st.divider()
st.caption(
    "Tip: This uses `openai` Python SDK pointed to your LiteLLM proxy. "
    "Click **Refresh models** to pull `/v1/models` from the proxy."
)

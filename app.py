import streamlit as st
from datetime import datetime
import requests
import os
import json
from dotenv import load_dotenv

# --- LOAD ENVIRONMENT VARIABLES ---
# This line loads the HUGGINGFACE_API_TOKEN from your .env file
load_dotenv()

# --- CONFIGURATION ---
ALL_BADGES = {
    "Getting Started 🚀": "Make your first deposit.",
    "Halfway There! 🏃‍♂️": "Reach 50% of your savings goal.",
    "Goal Achieved! 🏆": "Complete your savings goal."
}

# --- HELPER FUNCTIONS ---

def get_hf_ai_response(api_token, model_id, messages):
    """Function to call the Hugging Face Inference API with robust error handling."""
    api_url = f"https://api-inference.huggingface.co/models/{model_id}"
    headers = {"Authorization": f"Bearer {api_token}"}
    
    # Build chat-like input
    prompt_inputs = ""
    for msg in messages:
        if msg["role"] == "user":
            prompt_inputs += f"<|user|>\n{msg['content']}\n"
        else:
            prompt_inputs += f"<|assistant|>\n{msg['content']}\n"
    prompt_inputs += "<|assistant|>\n"

    payload = {
        "inputs": prompt_inputs,
        "parameters": {"max_new_tokens": 150, "return_full_text": False}
    }

    try:
        response = requests.post(api_url, headers=headers, json=payload)

        try:
            result = response.json()
        except json.JSONDecodeError:
            return "⚡ The AI model is still warming up. Please wait 20–30 seconds and try again."

        if response.status_code == 200:
            return result[0].get("generated_text", "Sorry, I had trouble thinking of a response.").strip()
        else:
            if "estimated_time" in result.get("error", ""):
                return "⚡ The AI model is still warming up. Please wait 20–30 seconds and try again."
            else:
                return f"Error: {result.get('error', 'An unknown API error occurred.')}"
    except Exception as e:
        return f"An unexpected error occurred: {e}"

def check_for_badges(goal):
    """Check if the current progress has earned a new badge."""
    progress_percent = (goal["current"] / goal["target"]) * 100
    
    if "Getting Started 🚀" not in goal["badges"] and goal["current"] > 0:
        goal["badges"].append("Getting Started 🚀")
    
    if "Halfway There! 🏃‍♂️" not in goal["badges"] and progress_percent >= 50:
        goal["badges"].append("Halfway There! 🏃‍♂️")

    if "Goal Achieved! 🏆" not in goal["badges"] and progress_percent >= 100:
        goal["badges"].append("Goal Achieved! 🏆")

def calculate_weekly_savings(goal):
    """Calculate the amount needed to save per week."""
    today = datetime.now().date()
    target_date = goal["target_date"]
    weeks_remaining = (target_date - today).days / 7
    if weeks_remaining <= 0: return 0
    amount_to_save = goal["target"] - goal["current"]
    if amount_to_save <= 0: return 0
    return amount_to_save / weeks_remaining

# --- INITIALIZE APP STATE ---

if 'goal_set' not in st.session_state:
    st.session_state.goal_set = False
    st.session_state.goal_details = {}
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- STREAMLIT UI ---

st.set_page_config(page_title="Savings Buddy", page_icon="💰", layout="wide")
st.title("💰 Your Gamified Savings Buddy")

# --- AI CHATBOT IN THE SIDEBAR ---
with st.sidebar:
    st.header("🤖 AI Savings Buddy")
    st.markdown("Your personal AI assistant for savings tips and motivation, powered by IBM Granite.")

    # Load HF API token
    hf_api_token = os.getenv("HUGGINGFACE_API_TOKEN")
    
    if not hf_api_token:
        st.error("❌ Hugging Face API Token not found! Please create a .env file with your token.")
    
    # Display previous chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Chat input
    if prompt := st.chat_input("Ask for a savings tip!"):
        if not hf_api_token:
            st.warning("⚠️ Cannot chat without an API token. Please check your .env file.")
        else:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    # ✅ Updated to Granite 3.3 2B Instruct
                    model_id = "ibm-granite/granite-3.3-2b-instruct"
                    response = get_hf_ai_response(hf_api_token, model_id, st.session_state.messages)
                    st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})

# --- MAIN PAGE CONTENT ---
main_container = st.container()

with main_container:
    if not st.session_state.goal_set:
        st.header("First, let's set your savings goal!")
        with st.form("goal_form"):
            goal_name = st.text_input("What are you saving for?")
            goal_target = st.number_input("How much do you want to save?", min_value=1.0, step=100.0)
            goal_date = st.date_input("When do you want to achieve this by?", min_value=datetime.now().date())
            submitted = st.form_submit_button("Set My Goal!")
            if submitted:
                st.session_state.goal_details = {
                    "name": goal_name, "target": goal_target, "target_date": goal_date,
                    "current": 0.0, "badges": []
                }
                st.session_state.goal_set = True
                st.rerun()
    else:
        goal = st.session_state.goal_details
        st.header(f"Goal: {goal['name']}")

        # Display metrics and progress
        weekly_savings_needed = calculate_weekly_savings(goal)
        cols = st.columns(3)
        cols[0].metric(label="Target Amount", value=f"₹{goal['target']:,.2f}")
        cols[1].metric(label="Currently Saved", value=f"₹{goal['current']:,.2f}")
        cols[2].metric(label="Save Per Week", value=f"₹{weekly_savings_needed:,.2f}")
        
        progress_percent = min(100, int((goal['current'] / goal['target']) * 100))
        st.progress(progress_percent, text=f"{progress_percent}% Complete")
        
        st.markdown("---")
        st.subheader("Your Badges")
        badge_cols = st.columns(len(ALL_BADGES))
        for i, (badge_name, badge_desc) in enumerate(ALL_BADGES.items()):
            with badge_cols[i]:
                if badge_name in goal["badges"]:
                    st.markdown(f"<div style='text-align: center; border: 2px solid green; padding: 10px; border-radius: 10px;'><b>{badge_name}</b><br><small>{badge_desc}</small></div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div style='text-align: center; opacity: 0.5; border: 2px solid gray; padding: 10px; border-radius: 10px;'><b>🔒 Locked</b><br><small>{badge_desc}</small></div>", unsafe_allow_html=True)
        
        st.markdown("---")
        with st.form("savings_form", clear_on_submit=True):
            st.subheader("Add to Your Savings")
            amount_to_add = st.number_input("Amount to add", min_value=0.01, step=50.0)
            add_button = st.form_submit_button("Add Savings!")
            if add_button:
                goal['current'] += amount_to_add
                check_for_badges(goal)
                st.success(f"₹{amount_to_add:,.2f} added to your savings!")
                st.balloons()
                st.rerun()
        
        if st.button("Start a New Goal"):
            st.session_state.goal_set = False
            st.session_state.goal_details = {}
            st.session_state.messages = []
            st.rerun()

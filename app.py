"""Kibble Heist: a maze-chase game wrapped in a Streamlit app.

The real-time game runs in the browser (game.html, a canvas + JavaScript
engine). Streamlit is the app around it: sidebar settings, pages, the
shared leaderboard and the "How it's made" explainer.

Run locally:  streamlit run app.py
"""
import base64
import functools
import io
import json
import re
from pathlib import Path

import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

GAME_NAME = "Kibble Heist"
OWNER_NAME = "Pranamita"
CATS = ["Motu", "Kittu"]
ROOT = Path(__file__).parent
GAME_HEIGHT = 760          # pixels; the game letterboxes itself to fit


@functools.lru_cache(maxsize=1)
def _page_icon():
    """Favicon for set_page_config, which must run before any other Streamlit call."""
    match = re.search(r'"motu_head":"data:image/png;base64,([^"]+)"', (ROOT / "game.html").read_text(encoding="utf-8"))
    return Image.open(io.BytesIO(base64.b64decode(match.group(1)))) if match else "🐾"


st.set_page_config(page_title=GAME_NAME, page_icon=_page_icon(), layout="wide")


# ---------------------------------------------------------------- loading
@st.cache_data(show_spinner=False)
def load_game_html() -> str:
    """Read game.html once; Streamlit reruns the script on every click."""
    return (ROOT / "game.html").read_text(encoding="utf-8")


@st.cache_data(show_spinner=False)
def load_sprite(key: str) -> bytes:
    """Pull one embedded sprite back out of game.html (it keeps all images as base64)."""
    match = re.search(r'"%s":"data:image/[a-z]+;base64,([^"]+)"' % re.escape(key), load_game_html())
    return base64.b64decode(match.group(1)) if match else b""


def sprite_image(key: str):
    data = load_sprite(key)
    return Image.open(io.BytesIO(data)) if data else None


def secret(name: str) -> str:
    """Read a secret, or return "" if there is no secrets file (the app still runs)."""
    try:
        return str(st.secrets.get(name, "") or "")
    except Exception:
        return ""


SUPABASE_URL = secret("SUPABASE_URL").rstrip("/")
SUPABASE_KEY = secret("SUPABASE_ANON_KEY")
DB_READY = bool(SUPABASE_URL and SUPABASE_KEY)




# ---------------------------------------------------------------- sidebar
def sidebar_settings() -> dict:
    with st.sidebar:
        st.header("Settings")
        st.caption("Changing anything here restarts the game.")
        c1, c2 = st.columns(2)
        for col, cat in zip((c1, c2), CATS):
            img = sprite_image(f"{cat.lower()}_head")
            if img:
                col.image(img, caption=cat, width=96)
        cat = st.radio("Play as", CATS, horizontal=True, key="cat")
        difficulty = st.select_slider("Difficulty", ["Easy", "Normal", "Hard"], value="Normal", key="difficulty")
        sound = st.toggle("Sound", value=True, key="sound")
        lives = st.number_input("Starting lives", min_value=1, max_value=5, value=3, step=1, key="lives")
    return {"cat": cat, "difficulty": difficulty, "sound": sound, "lives": int(lives)}


def game_html(settings: dict) -> str:
    """Inject the settings (and the public database keys) into the game."""
    payload = dict(settings, gameName=GAME_NAME, owner=OWNER_NAME,
                   supabaseUrl=SUPABASE_URL, supabaseKey=SUPABASE_KEY)
    blob = json.dumps(payload).replace("</", "<\\/")      # never let a value close the <script> tag
    return load_game_html().replace("/*__SETTINGS__*/null", blob, 1)


# ---------------------------------------------------------------- pages
def page_play():
    st.title(GAME_NAME)
    st.caption("Click the game once so it can hear your keyboard. On a phone, swipe or use the pad.")
    components.html(game_html(SETTINGS), height=GAME_HEIGHT, scrolling=False)
    if not DB_READY:
        st.caption("Scores are kept on this device until the leaderboard database is connected.")


def page_how():
    st.title("How to play")
    left, right = st.columns(2)
    with left:
        st.subheader("Controls")
        st.markdown(
            "| Action | Keyboard | Phone |\n|---|---|---|\n"
            "| Move | Arrow keys or **W A S D** | Swipe on the board, or the pad |\n"
            "| Pause | **P** or **Esc** | Pause button |\n"
            "| Mute | **M** | Sound button |\n"
            "| Start / resume | **Enter** or **Space** | Play button |"
        )
        st.markdown("Press a direction a little before a corner and the cat turns as soon as it can.")
    with right:
        st.subheader("Rules")
        st.markdown(
            f"- You are **{SETTINGS['cat']}**, sneaking round the house for kibble (10 points each).\n"
            f"- **{OWNER_NAME}**, the robot vacuum, the bath bucket and the cat carrier are after you.\n"
            "- **Fish** (50) start **Zoomies**: the chasers turn pale and run. Tag them for 200, 400, 800, 1600.\n"
            "- A yarn ball or milk appears twice a level for 9 seconds.\n"
            "- Clear every kibble to go up a level: chasers get faster, Zoomies get shorter.\n"
            "- Extra life at 10,000 points. Lose every life and it's game over."
        )


@st.cache_data(ttl=20, show_spinner="Loading scores…")
def fetch_scores(url: str, key: str):
    """Top 1000 games plus the total count, read with Supabase's REST API."""
    res = requests.get(
        f"{url}/rest/v1/scores",
        params={"select": "name,score,level,cat,created_at", "order": "score.desc", "limit": "1000"},
        headers={"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "count=exact"},
        timeout=8,
    )
    res.raise_for_status()
    rows = res.json()
    total_part = res.headers.get("content-range", "").split("/")[-1]
    total = int(total_part) if total_part.isdigit() else len(rows)
    return rows, total


def page_leaderboard():
    st.title("Leaderboard")
    if not DB_READY:
        st.info(
            "The shared leaderboard isn't connected yet, so each player's scores stay on their own device.\n\n"
            "To connect it: create a free Supabase project, run the SQL from the README in its SQL Editor, "
            "then add `SUPABASE_URL` and `SUPABASE_ANON_KEY` to `.streamlit/secrets.toml` "
            "(or to **Advanced settings → Secrets** on Streamlit Community Cloud)."
        )
        return
    if st.button("Refresh", icon=":material/refresh:"):
        fetch_scores.clear()
        st.rerun()
    try:
        rows, total = fetch_scores(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        st.warning("Couldn't reach the leaderboard right now. Try Refresh in a minute.")
        return
    if not rows:
        st.write("No games yet. Be the first.")
        return

    df = pd.DataFrame(rows)
    df.insert(0, "Rank", range(1, len(df) + 1))
    df["Date"] = pd.to_datetime(df["created_at"], errors="coerce").dt.strftime("%d %b %Y")
    best = df.iloc[0]
    m1, m2, m3 = st.columns(3)
    m1.metric("Games played", f"{total:,}")
    m2.metric("Best score", f"{int(best['score']):,}")
    m3.metric("Best player", str(best["name"]))

    st.subheader("Top 50")
    top = df.head(50).rename(columns={"name": "Name", "score": "Score", "level": "Level", "cat": "Cat"})
    st.dataframe(top[["Rank", "Name", "Score", "Level", "Cat", "Date"]], hide_index=True)

    st.subheader("Best per cat")
    per_cat = df.groupby("cat")["score"].max().reindex(CATS, fill_value=0)
    st.bar_chart(pd.DataFrame({"Cat": per_cat.index, "Best score": per_cat.values}), x="Cat", y="Best score")


def page_made():
    st.title("How it's made")
    st.markdown(
        "**Two layers.** Streamlit reruns the whole Python script every time someone clicks, which is "
        "far too slow for a game that redraws 60 times a second. So the game itself is one HTML file "
        "(`game.html`, a `<canvas>` plus plain JavaScript) running in the browser inside a Streamlit "
        "component. Python handles everything around it: the sidebar settings (injected into the game "
        "as JSON), the pages, and reading the leaderboard."
    )
    st.graphviz_chart(
        """
        digraph {
          rankdir=LR; bgcolor="transparent";
          node [shape=box style="rounded,filled" fillcolor="#61362d" fontcolor="#fbe9d0" color="#de935b" fontname="Helvetica"];
          edge [color="#de935b" fontcolor="#fbe9d0" fontname="Helvetica" fontsize=10];
          sheets [label="Character and\\nscene sheets"]; pillow [label="Python + Pillow\\ncrop, cut out, palette"];
          html [label="game.html\\ncanvas game engine"]; app [label="app.py\\nStreamlit app"];
          player [label="Player's browser"]; db [label="Supabase\\nscores table"];
          sheets -> pillow -> html [label=" base64 images"];
          app -> html [label=" settings JSON"]; html -> player [label=" components.html"];
          player -> db [label=" save score"]; db -> app [label=" leaderboard"];
        }
        """
    )
    st.subheader("The chasers' brains")
    st.markdown(
        "Every chaser uses **target-tile pathing**: at each junction it looks at the open directions "
        "(never straight back) and picks the one whose next tile is closest to its target. They take turns "
        "between **scatter** (7 s, each heads to its own corner) and **chase** (20 s); from level 3 they only chase.\n\n"
        f"- **{OWNER_NAME}** aims straight at the cat's tile: the direct hunter.\n"
        "- **The vacuum** aims 4 tiles ahead of the cat: the ambusher.\n"
        f"- **The bucket** takes the point 2 tiles ahead of the cat and mirrors it around {OWNER_NAME}: the flanker.\n"
        "- **The carrier** chases from far away but backs off to its corner within 8 tiles: the shy one.\n\n"
        "During Zoomies they turn at random, and a tagged chaser runs home and comes back out."
    )
    st.subheader("Smooth movement")
    st.markdown(
        "- **Fixed timestep:** the game updates in steps of 1/120 s no matter how fast the screen refreshes, "
        "so it runs at the same speed on 60 Hz and 120 Hz screens.\n"
        "- **Turn buffering:** the last direction you pressed is remembered and used at the next opening.\n"
        "- **Collisions** compare the distance between centres every step, so nothing can pass through anything."
    )
    st.subheader("From pictures to sprites")
    st.markdown(
        "The four character and scene sheets were made with an image generator. A Python script (Pillow) cut every "
        "walk-cycle frame out of them, removed the background, cropped each face into a round token, "
        "and ran **k-means clustering** on the scene to find its six main colours. The whole "
        "game, including the Streamlit theme, is coloured from that palette."
    )
    sw = st.columns(6)
    for col, hexcol in zip(sw, ["#f7b774", "#61362d", "#381a1c", "#8d4525", "#de935b", "#ae6f40"]):
        col.markdown(f"<div style='height:44px;border-radius:10px;background:{hexcol}'></div><small>{hexcol}</small>",
                     unsafe_allow_html=True)


# ---------------------------------------------------------------- app
SETTINGS = sidebar_settings()
pages = [
    st.Page(page_play, title="Play", icon=":material/sports_esports:", default=True),
    st.Page(page_how, title="How to play", icon=":material/help:", url_path="how-to-play"),
    st.Page(page_leaderboard, title="Leaderboard", icon=":material/leaderboard:", url_path="leaderboard"),
    st.Page(page_made, title="How it's made", icon=":material/construction:", url_path="how-its-made"),
]
st.navigation(pages).run()

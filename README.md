# Kibble Heist

A maze-chase game starring Motu and Kittu, built as a Streamlit app.
You play a cat sneaking round the house for kibble while Pranamita, the robot
vacuum, the bath bucket and the cat carrier try to catch you.

- `game.html`: the game itself (canvas + JavaScript, all images embedded). Also works opened on its own.
- `app.py`: the Streamlit app around it (settings sidebar, Play / How to play / Leaderboard / How it's made pages).

## Controls

| Action | Keyboard | Phone |
|---|---|---|
| Move | Arrow keys or W A S D | Swipe on the board, or the on-screen pad |
| Pause | P or Esc | Pause button |
| Mute | M | Sound button |
| Start / resume | Enter or Space | Play button |

Inside Streamlit, click the game once so it can hear the keyboard.

## Change the difficulty

Open `game.html` in a text editor and find `const CONFIG = {` near the top of the script.
Every number has a comment. The useful ones:

- `playerSpeed`, `chaserSpeed`: tiles per second
- `difficulty`: the Easy / Normal / Hard multipliers used by the sidebar
- `zoomies`, `zoomiesPerLevel`: how long fish power-ups last
- `scatter`, `chase`, `permanentChaseLevel`: the chasers' mode timings
- `release`: seconds before each chaser leaves home
- `points`, `extraLifeAt`: scoring

The maze is the `MAZE` list of strings just below CONFIG (`#` wall, `.` kibble, `o` fish).

---

## Run it on your laptop first

1. Install Python 3.11+ from python.org (tick "Add to PATH" on Windows).
2. Open a terminal in the `cat-chase-game` folder and run:
   `pip install -r requirements.txt` then `streamlit run app.py`
3. It opens at `http://localhost:8501`. Play it once before deploying.

**On an iPad:** upload the zip to a GitHub repo, open it in a Codespace (green **Code** button →
Codespaces), then in the terminal run `unzip cat-chase-game.zip && mv cat-chase-game/* cat-chase-game/.[!.]* . ; rm -r cat-chase-game cat-chase-game.zip`,
then `pip install -r requirements.txt` and `streamlit run app.py`, and tap **Open in Browser**.
Commit with `git add . && git commit -m "Add Kibble Heist" && git push`.

## Set up the leaderboard database (once, about 5 minutes)

1. Go to **supabase.com** → sign up free → **New project** (any name, e.g. `cat-game`; save the
   database password somewhere; pick the region closest to India, e.g. Mumbai).
2. When it's ready: left menu → **SQL Editor** → New query → paste this → **Run**:

   ```sql
   create table scores (
     id bigint generated always as identity primary key,
     name text not null check (char_length(name) between 2 and 16),
     score int not null check (score between 0 and 500000),
     level int not null check (level between 1 and 99),
     cat text not null check (cat in ('Motu','Kittu','Owner')),
     created_at timestamptz not null default now()
   );
   alter table scores enable row level security;
   create policy "anyone can read" on scores for select using (true);
   create policy "anyone can add" on scores for insert with check (true);
   -- no update or delete policy: nobody can change or wipe scores from the game
   ```

3. Left menu → **Project Settings → API** (or "API Keys"): copy the **Project URL** and the
   **anon / publishable** key. Do NOT copy the service_role / secret key.
4. For running on your laptop: copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in
   `SUPABASE_URL = "https://xxxx.supabase.co"` and `SUPABASE_ANON_KEY = "your-anon-key"`.
5. Note: Supabase pauses free projects after about a week with no activity. If the leaderboard
   stops working, log in and click **Restore project**. Play one game a few days before the
   professor checks.

Without the database everything still works: scores are kept on each device, and the
Leaderboard page explains how to connect it.

## Deploy on Streamlit Community Cloud (the link for your professor)

1. Create a free **GitHub** account → New repository → name it `cat-chase-game` → **Public** → Create.
2. "Upload files" → drag in everything from the folder. The `.streamlit` folder is hidden on
   Mac/Windows: show hidden files first (Mac: Cmd+Shift+. ; Windows: View → Hidden items), or
   create the file on GitHub with "Add file → Create new file" and type the name
   `.streamlit/config.toml`. Never upload `secrets.toml`.
3. Go to **share.streamlit.io** → sign in with GitHub → **Create app** → pick the repo, branch
   `main`, main file `app.py` → choose a custom subdomain like `mycatgame` → open
   **Advanced settings → Secrets** and paste the same two lines from `secrets.toml` → **Deploy**.
4. Wait for it to build, then share `https://mycatgame.streamlit.app`.
5. To update: edit or re-upload the files on GitHub; the app redeploys on its own.
6. Note: free apps sleep after some days with no visitors. Open the link yourself shortly before
   the professor checks it, so it's awake.

## Optional backup link on Netlify

Copy `game.html` into a new folder and rename it `index.html` (add `keyart.jpg` from this zip
next to it for a nice link preview), go to **app.netlify.com/drop** (log in free), and drag the
folder in. This version has no sidebar or leaderboard page; the game saves scores on each device
only, unless you put the Supabase details into the `DEFAULTS` object near the top of the script
(`supabaseUrl` and `supabaseKey`).

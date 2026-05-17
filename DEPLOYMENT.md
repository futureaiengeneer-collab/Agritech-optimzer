# Deploying AgriTech Optimizer AI

This application is built with Streamlit and is ready to be deployed to **Streamlit Community Cloud**, **Render**, or **Railway**.

## Local Development

1. Ensure you have Python 3.9+ installed.
2. Install the requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your variables (MongoDB, JWT Secret, API keys).
4. Run the Streamlit app:
   ```bash
   python -m streamlit run app/main.py
   ```

## Option 1: Streamlit Community Cloud (Recommended)

Streamlit Community Cloud is the easiest way to deploy Streamlit apps for free.

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and log in with your GitHub account.
3. Click **New app**.
4. Select your repository, branch, and set the **Main file path** to `app/main.py`.
5. **CRITICAL:** Click on **Advanced Settings** before deploying.
6. Copy the contents of your `.env` file into the **Secrets** text box in Streamlit Cloud.
   * Format should be exactly like your `.env` file (e.g., `MONGODB_URI="..."`).
7. Click **Deploy**.

## Option 2: Render / Railway

If you want more control or want to use a custom Docker container, you can deploy to Render.

1. Create a `render.yaml` or connect your repo via the Render Dashboard (Web Service).
2. **Build Command:** `pip install -r requirements.txt`
3. **Start Command:** `streamlit run app/main.py --server.port $PORT --server.address 0.0.0.0`
4. Add all your environment variables from `.env` into the Render Environment Variables tab.

## Database Note
Make sure you whitelist your deployment server's IP address in **MongoDB Atlas** (Network Access -> Add IP Address -> `0.0.0.0/0` for universal access if server IPs change).

import re
import urllib.parse

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

EXCLUDE_USERNAMES = {
    "p", "reel", "reels", "tv", "stories", "explore", "direct",
    "accounts", "api", "graphql", "static", "web", "developer",
    "about", "help", "blog", "press", "jobs", "legal", "terms",
    "privacy", "directory", "emails", "advertising", "business",
    "creator", "shopping",
}


def extract_username(url: str) -> str | None:
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip()
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.strip("/")
    if not path:
        return None
    username = path.split("/")[0]
    username = re.sub(r"[^A-Za-z0-9_.]", "", username)
    if not username or username in EXCLUDE_USERNAMES:
        return None
    return username


def get_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 14_6 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 "
            "Mobile/15E148 Safari/604.1"
        ),
        "Accept": "application/json",
        "X-IG-App-ID": "936619743392459",
        "Referer": "https://www.instagram.com/",
    })
    return session


def get_profile_info(username: str, session: requests.Session) -> dict:
    url = "https://i.instagram.com/api/v1/users/web_profile_info/"
    try:
        resp = session.get(url, params={"username": username}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        user = data.get("data", {}).get("user", {})
        if user is None:
            return {
                "username": username,
                "full_name": "Error",
                "followers": "Error",
                "error": "Profile not found or private",
            }
        return {
            "username": username,
            "full_name": user.get("full_name", ""),
            "followers": user.get("edge_followed_by", {}).get("count", "Error"),
            "error": None,
        }
    except Exception as e:
        return {
            "username": username,
            "full_name": "Error",
            "followers": "Error",
            "error": str(e),
        }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/profile")
def api_profile():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400

    username = extract_username(url)
    if username is None:
        return jsonify({
            "username": "Error",
            "full_name": "Error",
            "followers": "Error",
            "error": "Could not extract username from URL",
        })

    session = get_session()
    info = get_profile_info(username, session)
    return jsonify(info)


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

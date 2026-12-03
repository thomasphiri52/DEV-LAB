from __future__ import annotations
import requests


def github_repository(owner_repo: str, token: str = "") -> dict:
    parts = owner_repo.strip().strip("/").split("/")
    if len(parts) != 2 or not all(parts):
        raise ValueError("Enter a repository in owner/repository format.")
    owner, repo = parts
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = requests.get(f"https://api.github.com/repos/{owner}/{repo}", headers=headers, timeout=15)
    if response.status_code == 404:
        raise ValueError("Repository not found, or it is private and a valid GitHub token was not supplied.")
    response.raise_for_status()
    data = response.json()
    return {"name": data.get("full_name", owner_repo), "description": data.get("description") or "No description provided.", "url": data.get("html_url", ""), "stars": data.get("stargazers_count", 0), "forks": data.get("forks_count", 0), "open_issues": data.get("open_issues_count", 0), "default_branch": data.get("default_branch", "main"), "visibility": "Private" if data.get("private") else "Public", "updated_at": data.get("updated_at", "")}


def ask_ai(prompt: str, api_key: str, model: str = "gpt-4o-mini") -> str:
    if not api_key:
        raise ValueError("AI is not configured. Add OPENAI_API_KEY to Streamlit Secrets.")
    from openai import OpenAI
    client = OpenAI(api_key=api_key)
    result = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are Thomas Dev Lab's software engineering assistant. Give accurate, secure, practical guidance. Never claim to have accessed or changed systems unless a connected tool actually did so. Do not request passwords, API keys, or secrets."},
            {"role": "user", "content": prompt[:12000]},
        ],
        temperature=0.2,
    )
    return result.choices[0].message.content or "No response was returned."

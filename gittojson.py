import os
import json
import zipfile
import requests
from requests.auth import HTTPBasicAuth
import io
import chardet
import re

MAX_FILE_SIZE = 100_000 # 100 KB per file
MAX_JSON_SIZE = 600_000 # 600 KB total JSON

MAX_GITHUB_REPO_SIZE=102_400_000 # 100 MB
MAX_GITHUB_FILE_SIZE_LIMIT=102_400_000 # 100 MB

def is_binary(content_bytes):
    if b'\0' in content_bytes:
        return True
    result = chardet.detect(content_bytes[:512])
    return result["encoding"] is None

def get_default_branch(owner, repo, token=None, auth=None):
    url = f"https://api.github.com/repos/{owner}/{repo}"
    headers = {"Authorization": f"token {token}"} if token else {}
    r = requests.get(url, headers=headers, auth=auth)
    r.raise_for_status()
    return r.json().get("default_branch", "main")

def make_download_url(owner, repo, branch, path):
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"

def parse_username_token(github_url):  
    """
    Parse GitHub URL to extract username and token if present.
    Example: https://username:token@github.com/owner/repo/...
    """
    m = re.match(r"https://([^:/]+):([^@]+)@github\.com/.*", github_url)
    if m:
        username, token = m.groups()
        return username, token
    return None, None

def parse_repo_branch(github_url):
    """
    Parse GitHub URL to extract owner, repo, and branch (if specified).
    Supports URLs in the following formats:
    - https://github.com/owner/repo
    - https://github.com/owner/repo/tree/branch
    - https://github.com/owner/repo.git@branch
    """
    url = github_url.rstrip("/")

    # Case 1: .../tree/<branch>
    m = re.match(r".*github\.com/([^/]+)/([^/]+)/tree/([^/]+)", url)
    if m:
        owner, repo, branch = m.groups()
        return owner, repo, branch

    # Case 2: ...git@branch
    m = re.match(r".*github\.com/([^/]+)/([^/]+)\.git@(.+)", url)
    if m:
        owner, repo, branch = m.groups()
        return owner, repo, branch

    # Case 3: .../owner/repo or .../owner/repo.git
    parts = url.split("/")
    owner, repo = parts[-2], parts[-1].removesuffix(".git")
    return owner, repo, None


def repo_to_json(github_url, output_json=None, token=None):
    auth = None
    # Parse token from URL if not provided
    if token is None:
        # username, token (or password)
        username, password = parse_username_token(github_url)
        auth = HTTPBasicAuth(username, password)
    # Parse owner/repo/branch from URL
    owner, repo, branch = parse_repo_branch(github_url)
    if branch is None:
        branch = get_default_branch(owner, repo, token, auth)

    # download and process ZIP
    zip_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{branch}"
    headers = {"Authorization": f"token {token}"} if token else {}
    r = requests.get(zip_url, headers=headers, auth=auth)
    r.raise_for_status()

    json_size_estimate = 0 # estimate total JSON size
    repo_data = [] # list of file entries
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for fname in z.namelist():
            if fname.endswith("/"):  # folder
                continue
            try:
                content_bytes = z.read(fname)
                size = len(content_bytes)

                # GitHub ZIP will have a top-level folder named repo-branch/
                # We want to strip that part
                rel_path = "/".join(fname.split("/")[1:])

                raw_url = make_download_url(owner, repo, branch, rel_path)

                if size > MAX_FILE_SIZE:
                    entry = {
                        "path": rel_path,
                        "type": "skipped",
                        "content": f"[file skipped, size={size} bytes]",
                        "download_url": raw_url
                    }
                elif is_binary(content_bytes):
                    entry = {
                        "path": rel_path,
                        "type": "binary",
                        "content": f"[binary file, size={size} bytes]",
                        "download_url": raw_url
                    }
                else:
                    content = content_bytes.decode("utf-8", errors="replace")
                    entry = {
                        "path": rel_path,
                        "type": "text",
                        "content": content,
                        "download_url": raw_url
                    }

                # Check total JSON size
                entry_json = json.dumps(entry, ensure_ascii=False)
                if json_size_estimate + len(entry_json.encode("utf-8")) > MAX_JSON_SIZE:
                    repo_data.append({
                        "path": rel_path,
                        "type": "skipped",
                        "content": "[skipped due to JSON size limit]",
                        "download_url": raw_url
                    })
                    break  # Stop processing more files
                else:
                    repo_data.append(entry)
                    json_size_estimate += len(entry_json.encode("utf-8"))

            except Exception as e:
                repo_data.append({
                    "path": fname,
                    "type": "error",
                    "content": str(e)
                })

    if output_json:
        file_io = open(output_json, "wb+")
    else: # if output_json is None then return BytesIO
        file_io = io.BytesIO()
    json_str = json.dumps(repo_data, ensure_ascii=False, indent=2)
    file_io.write(json_str.encode("utf-8"))
    file_io.seek(0)
    return file_io


if __name__ == "__main__":
    import argparse
    import os

    parser = argparse.ArgumentParser(description="Convert GitHub repo to JSON")
    parser.add_argument("github_url", help="GitHub repository URL")
    parser.add_argument("--output", "-o", help="Output JSON file (default: stdout)", default=None)
    parser.add_argument("--token", "-t", help="GitHub token for private repos", default=None)
    parser.add_argument("--max-size", type=int, help="Max total JSON size in KB (default: unlimited)", default=MAX_GITHUB_REPO_SIZE)
    parser.add_argument("--max-file-size", type=int, help="Max individual file size in KB (default: unlimited)", default=MAX_GITHUB_FILE_SIZE_LIMIT)

    # If user runs without args, ask for inputs
    if len(os.sys.argv) == 1:
        github_url = input("Enter GitHub repository URL: ").strip()
        if not github_url:
            print("GitHub URL is required.")
            exit(1)
        output = input("Enter output JSON file (or leave blank for \"repo_name.json\"): ").strip() or None
        token = input("Enter GitHub token (or leave blank if not needed): ").strip() or None
        max_size = input("Enter max total JSON size in KB (default unlimited): ").strip() or MAX_GITHUB_REPO_SIZE
        max_file_size = input("Enter max individual file size in KB (default unlimited): ").strip() or MAX_GITHUB_FILE_SIZE_LIMIT

        # Create an argument list
        owner, name, _ = parse_repo_branch(github_url)
        args = [
            github_url,
            "--output", output if output else f"{owner}_{name}.json",
            "--token", token if token else "",
            "--max-size", str(max_size),
            "--max-file-size", str(max_file_size)
        ]

        # Parse the arguments
        args = parser.parse_args(args)
    else:
        # Parse command-line arguments
        args = parser.parse_args()

    MAX_JSON_SIZE = args.max_size * 1000
    MAX_FILE_SIZE = args.max_file_size * 1000

    output_io = repo_to_json(args.github_url, args.output, args.token)

    if args.output is None:
        print(output_io.getvalue().decode("utf-8"))
    else:
        print(f"JSON data written to {args.output}")
    output_io.close()
# GitHub Repository to JSON Converter

This utility converts a GitHub repository into a JSON format. It downloads the repository contents in a ZIP file and processes the files to create a JSON representation, including information about files (e.g., contents, types) while respecting size limits.

## Features

- Downloads files from a specified GitHub repository.
- Supports both public and private repositories (with authentication).
- Configurable limits for maximum total JSON size and individual file sizes.
- Identifies binary and text files and processes them accordingly.
- Skips files that exceed the defined size limit.

## Prerequisites

- Python 3.x
- `requests` library: Install via pip if not already available:
  ```bash
  pip install requests
  ```

## How to Use


1.  Clone the Repository:

    `git clone https://github.com/vincentng295/git-to-json.git && cd git-to-json`

2.  Run the Script: You can run the script directly by providing the necessary arguments. Use the following command template:

    - `python gittojson.py <GITHUB_REPO_URL>  [OPTIONS]`
    -   `<GITHUB_REPO_URL>`: The URL of the GitHub repository you want to convert. It should be in the format:
        -   `https://github.com/owner/repo`
        -   `https://github.com/owner/repo/tree/branch`
        -   `https://github.com/owner/repo.git@branch`
    -   `-o`, `--output`: (Optional) Specify the output JSON file name. If not provided, the output will be saved as `owner_repo.json`.
    -   `-t`, `--token`: (Optional) Provide a GitHub token for private repositories. It's ignored for public repositories.
    -   `--max-size`: (Optional) Specify the maximum total JSON size in KB (default: unlimited).
    -   `--max-file-size`: (Optional) Specify the maximum individual file size in KB (default: unlimited).
3.  Interactive Mode: If you run the script without any arguments, it will prompt you for the necessary inputs interactively:

    `python gittojson.py`

## Example

To convert a public GitHub repository:

`python gittojson.py https://github.com/owner/repo`

To convert a private repository:

`python gittojson.py https://username:token@github.com/owner/repo`

## Configuration Limits


-   Maximum File Size: Each individual file is limited to 100 KB (configurable via arguments).
-   Maximum JSON Size: The total size of the JSON output is capped at 600 KB (configurable via arguments).

## Acknowledgments

This project uses the [Requests](https://docs.python-requests.org/en/master/) library for HTTP requests and [Chardet](https://chardet.readthedocs.io/en/latest/) for encoding detection.
# Local setup

## Requirements

- Python 3.11 or newer
- A locally running Ollama service
- A model already downloaded in Ollama

The inference adapter and memory store use only the Python standard library. No pip dependencies are required.

## Run tests

    PYTHONPATH=src python3 -m unittest discover -s tests -v

## Connect to Ollama

The adapter defaults to http://127.0.0.1:11434.

If Ollama is bound to a private local interface rather than loopback, set OLLAMA_HOST for the command. On the inspected Kali machine, the Ollama API was reachable at:

    OLLAMA_HOST=http://172.17.0.1:11434 ollama list

Use the same setting when launching the lab:

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab --prompt "Explain what a hypothesis is in machine learning." --model qwen2.5:0.5b --max-tokens 96

The adapter accepts only HTTP localhost or RFC1918 private IPv4 addresses. It rejects public hosts and HTTPS endpoints, disables environment-configured HTTP proxies, and never uses a cloud fallback.

To include only memories you deliberately select, pass one or more IDs to the inference command:

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab --prompt "What tools does my research project use?" --memory-id 1 --model qwen2.5:0.5b --max-tokens 96

Repeat `--memory-id` to select more than one entry. The CLI reports which IDs were included. Missing IDs and prompts that exceed the size limit are rejected. No memory is loaded unless you explicitly provide an ID. Selected memory text is framed as reference data rather than instructions, but model output is still untrusted and must be reviewed.

## Local memory

The memory store uses SQLite and defaults to:

    ~/.local/share/hyperspace-agi-lab/memory.sqlite3

The application data directory is private to the current user; the database file is created with owner-only permissions where supported. The database is outside the Git repository.

Examples:

    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli save "Research goal: local-first cognitive AI." --tags research,goal
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli list
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli search "local-first"
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli explain "local-first research"
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli show 1
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli export --output ./memory-export.json
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli delete 1

Use the global --db option before the subcommand to select a separate database, for example:

    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli --db /tmp/lab-demo.sqlite3 save "Temporary demo memory"

Exports create a new owner-only file (mode 600 on POSIX) and refuse to overwrite an existing one. The database and JSON export are not encrypted; do not save credentials or highly sensitive information. Use --output - to write JSON to standard output. Deletion asks for confirmation unless --yes is supplied.

Memory operations are explicit. The system does not automatically collect conversations, read unrelated files, inject stored text into model prompts, or execute memory contents. Store only information you intentionally choose to save.


## Read-only planning

Create a plan for a goal with the local model:

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab.plan_cli --goal "Build a local research dashboard" --model qwen2.5:0.5b --max-tokens 128

Add `--memory-id 1` (repeatable) only for memories you explicitly want included. Add `--json` to print the validated plan as JSON. The planner asks the local model for two compact task blocks with a title, description, observable success criterion, and predetermined requirement-ID mapping. The parser accepts 2–4 structured tasks and converts valid responses into a plan. It applies CPU-friendly context/batch/thread limits. Incomplete output, unknown or missing requirement IDs, and duplicate task titles are rejected; the planner no longer silently supplies defaults. It never executes shell commands, writes files, or performs network actions. Model output remains untrusted and requires human review.

## Resource limits

- Prompt: 12,000 characters maximum
- Generated output: 512 tokens maximum
- Request timeout: 1 to 120 seconds
- JSON response: 2 MiB maximum
- Memory text: 12,000 characters maximum
- Memory tags: up to 20 tags per entry, 48 characters each

Start with qwen2.5:0.5b on low-memory machines. Avoid running multiple generations concurrently.

## Important

This project does not start, stop, enable, or reconfigure Ollama. It does not install a background service, access the Hyperspace P2P network, or execute model-generated code.


### Edit and inspect memory revisions (Stage 11A)

Edit a memory from the CLI; the previous content and tags are automatically retained:

    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli edit 1 "Updated research note" --tags research,local

Inspect previous versions:

    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli history 1

The HTTP dashboard API also exposes `GET /api/memories/{id}/history` and `PUT /api/memories/{id}`. Updates use the `updated_at` value as an optimistic concurrency token. All revisions remain in the private SQLite database outside Git.


## Explainable memory retrieval (Stage 11D)

Use the CLI explain command or search in the local dashboard to inspect ranked matches. The diagnostic rank is a transparent lexical heuristic: +100 for an exact case-folded phrase in content, up to +50 for content token coverage, and up to +30 for tag token coverage. Matched terms and score components are shown. These points are not probabilities, embeddings, or semantic similarity. The diagnostic search is read-only and never injects memory into a prompt; planner context still requires explicit memory ID selection.

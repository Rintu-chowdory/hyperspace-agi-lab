# Local setup

## Requirements

- Python 3.11 or newer
- A locally running Ollama service
- A model already downloaded in Ollama

The inference adapter uses only the Python standard library. No pip dependencies are required.

## Run tests

From the repository root:

    PYTHONPATH=src python3 -m unittest discover -s tests -v

## Connect to Ollama

The adapter defaults to http://127.0.0.1:11434.

If Ollama is bound to a private local interface rather than loopback, set OLLAMA_HOST for the command. On the inspected Kali machine, the Ollama API was reachable at:

    OLLAMA_HOST=http://172.17.0.1:11434 ollama list

Use the same setting when launching the lab:

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab --prompt "Explain what a hypothesis is in machine learning." --model qwen2.5:0.5b --max-tokens 96

The adapter accepts only HTTP localhost or RFC1918 private IPv4 addresses. It rejects public hosts and HTTPS endpoints, disables environment-configured HTTP proxies, and never uses a cloud fallback.

## Resource limits

- Prompt: 12,000 characters maximum
- Generated output: 512 tokens maximum
- Request timeout: 1 to 120 seconds
- JSON response: 2 MiB maximum

Start with qwen2.5:0.5b on low-memory machines. Avoid running multiple generations concurrently.

## Important

This project does not start, stop, enable, or reconfigure Ollama. It does not install a background service, access the Hyperspace P2P network, or execute model-generated code.
